"""Video Understanding Skill - GLM 客户端（视觉 + 文本）。

智谱开放平台 Chat Completions 协议；视觉模型（glm-4.6v-flash，免费但限流）
通过 image_url(base64 data URI) 传帧，同一请求里带上抽帧间隔让模型估算时间戳，
保证方案第 72 节的 Evidence 机制可回溯到 [mm:ss]。

实测限制（2026-08）：
- glm-4.6v-flash：免费模型，429 限流频繁（重试可过），max_tokens 可到 32K
- glm-4.5-flash：推理模型，JSON 任务必须 thinking=disabled
"""
from __future__ import annotations

import asyncio
import base64
import json
import re
from pathlib import Path
from typing import Any

import httpx

# 429 限流重试：最多 6 次，指数退避（免费模型限流频繁）
_MAX_RETRIES = 6
_RETRY_BASE_DELAY = 10.0

# ---- 视频结构化分析 Prompt（方案第 68 节，强制 JSON 输出） ----
VIDEO_ANALYSIS_PROMPT = """你是竞品视频拆解专家。以下是同一个抖音视频按时间顺序等间隔抽取的帧
（第 N 张帧对应时间约 = N × {interval:.1f} 秒，视频总时长 {duration:.1f} 秒）。

视频标题：{title}
互动：赞 {likes} / 评 {comments} / 分享 {shares}

严格输出紧凑 JSON（不要其他文字、不要代码块）：
{{
"hook": {{"type": "问题|冲突|结果展示|悬念|利益|反常识|身份|案例", "content": "前3-5秒实际出现了什么", "why_effective": "为什么有效"}},
"structure": [{{"seg": "hook|problem|solution|demo|proof|cta", "s": 0, "e": 0, "note": "该段作用"}}],
"scenes": [{{"s": 0, "e": 0, "scene": "office|home|studio|street|store|screen_recording|other"}}],
"people": {{"count": 1, "role": "presenter|demo_user|无人出镜", "actions": ["动作描述"]}},
"screen_text": [{{"t": 0, "text": "画面中的屏幕文字/字幕/大字报", "role": "卖点|数据证明|CTA|氛围"}}],
"visual_language": {{"shots": ["镜头语言描述"], "pace": "快|中|慢"}},
"cta": {{"type": "评论区|私信|主页|链接|其他", "content": ""}},
"selling_points": ["核心卖点1", "核心卖点2"],
"insights": ["内容策略关键观察"]
}}"""

Comment = Any  # 避免循环导入，仅用于类型提示


class GLMClient:
    """智谱 GLM API 客户端。"""

    def __init__(self, api_key: str, base_url: str, timeout: float = 300.0):
        if not api_key:
            raise ValueError("缺少 ZHIPU_API_KEY（请配置 .env）")
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    async def close(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> "GLMClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()

    async def chat(
        self,
        messages: list[dict],
        model: str,
        temperature: float = 0.3,
        max_tokens: int = 4096,
        thinking: bool | None = None,
    ) -> str:
        """thinking=None 不发送该参数；False 关闭思维链（推理模型如 glm-4.5-flash
        在 JSON 输出任务上必须关闭，否则 token 全耗在 reasoning_content 上）。

        免费模型（4.6v-flash）限流返回 429，指数退避重试。
        """
        payload: dict = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if thinking is not None:
            payload["thinking"] = {"type": "enabled" if thinking else "disabled"}

        last_error = ""
        for attempt in range(_MAX_RETRIES):
            resp = await self._http.post("/chat/completions", json=payload)
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"]
            if resp.status_code == 429:
                last_error = "429 限流"
                await asyncio.sleep(_RETRY_BASE_DELAY * (2 ** attempt))
                continue
            resp.raise_for_status()
        raise RuntimeError(f"GLM 请求重试耗尽（{last_error}）: model={model}")

    async def chat_json(
        self, messages: list[dict], model: str, temperature: float = 0.2,
        max_tokens: int = 4096, thinking: bool | None = None,
    ) -> Any:
        """chat 并解析 JSON，容忍 ```json 包裹。"""
        content = await self.chat(
            messages, model=model, temperature=temperature,
            max_tokens=max_tokens, thinking=thinking,
        )
        return parse_json_content(content)


def parse_json_content(content: str) -> Any:
    text = content.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # 尽力截取第一个 { 到最后一个 }
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            return json.loads(text[start : end + 1])
        raise


def frame_image_content(frame_path: Path) -> dict:
    """帧图片 → GLM 视觉消息的 content 块。"""
    b64 = base64.b64encode(frame_path.read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}


async def analyze_video_frames(
    glm: GLMClient,
    model: str,
    frames: list[Path],
    interval: float,
    duration: float,
    detail: dict,
) -> dict:
    """多帧 → 视频结构化分析（紧凑 JSON schema，适配视觉模型 1024 token 输出上限）。"""
    prompt = VIDEO_ANALYSIS_PROMPT.format(
        interval=interval,
        duration=duration,
        title=detail.get("title", ""),
        likes=detail.get("stats", {}).get("likes", 0),
        comments=detail.get("stats", {}).get("comments", 0),
        shares=detail.get("stats", {}).get("shares", 0),
    )
    content: list[dict] = [frame_image_content(f) for f in frames]
    content.append({"type": "text", "text": prompt})
    result = await glm.chat_json(
        [{"role": "user", "content": content}], model=model,
        max_tokens=4096,
    )
    return result if isinstance(result, dict) else {"raw": result}
