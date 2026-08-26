"""Video Understanding Skill - GLM 客户端（视觉 + 文本）。

智谱开放平台 Chat Completions 协议；视觉模型（GLM-4.6V-Flash）通过
image_url(base64 data URI) 传帧，同一请求里带上抽帧间隔让模型估算时间戳，
保证方案第 72 节的 Evidence 机制可回溯到 [mm:ss]。
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import httpx

# ---- 视频结构化分析 Prompt（方案第 68 节，强制 JSON 输出） ----
VIDEO_ANALYSIS_PROMPT = """你是竞品视频拆解专家。以下是同一个抖音竞品视频按时间顺序等间隔抽取的帧
（第 N 张帧对应时间约 = N × {interval:.1f} 秒，视频总时长 {duration:.1f} 秒）。

视频标题：{title}
作者：{author}
互动数据：点赞 {likes} / 评论 {comments} / 分享 {shares} / 收藏 {favorites}

请严格输出以下 JSON（不要输出任何其他文字，不要 Markdown 代码块）：
{{
  "hook": {{"start": 0, "end": 0, "type": "问题|冲突|结果展示|悬念|利益|反常识|身份|案例", "content": "前3-5秒实际出现了什么"}},
  "content_structure": [{{"segment_type": "hook|problem|solution|demonstration|proof|cta", "start": 0, "end": 0, "summary": ""}}],
  "scenes": [{{"start": 0, "end": 0, "scene": "office|home|studio|street|store|screen_recording|other", "change_summary": ""}}],
  "people": [{{"person_id": "person_01", "role": "presenter|demo_user|other", "appearance": "", "actions": [""]}}],
  "screen_text": [{{"timestamp": 0, "text": "画面中出现的屏幕文字/字幕/大字报", "significance": "该文字的作用，如产品卖点/数据证明/CTA"}}],
  "visual_language": {{"shots": ["镜头语言描述"], "editing_pace": "快|中|慢", "text_overlay_style": ""}},
  "cta": {{"start": 0, "end": 0, "type": "评论区|私信|主页|链接|其他", "content": ""}},
  "selling_points": ["核心卖点 1", "核心卖点 2"],
  "insights": ["这个视频内容策略的关键观察"]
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
    ) -> str:
        resp = await self._http.post(
            "/chat/completions",
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        return payload["choices"][0]["message"]["content"]

    async def chat_json(
        self, messages: list[dict], model: str, temperature: float = 0.2
    ) -> Any:
        """chat 并解析 JSON，容忍 ```json 包裹。"""
        content = await self.chat(messages, model=model, temperature=temperature)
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
    """多帧 → 视频结构化分析（方案第 68 节 JSON schema）。"""
    prompt = VIDEO_ANALYSIS_PROMPT.format(
        interval=interval,
        duration=duration,
        title=detail.get("title", ""),
        author=detail.get("author_name", ""),
        likes=detail.get("stats", {}).get("likes", 0),
        comments=detail.get("stats", {}).get("comments", 0),
        shares=detail.get("stats", {}).get("shares", 0),
        favorites=detail.get("stats", {}).get("favorites", 0),
    )
    content: list[dict] = [frame_image_content(f) for f in frames]
    content.append({"type": "text", "text": prompt})
    result = await glm.chat_json(
        [{"role": "user", "content": content}], model=model
    )
    return result if isinstance(result, dict) else {"raw": result}
