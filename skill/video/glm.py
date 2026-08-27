"""Video Understanding Skill - GLM 客户端（视觉 + 文本）。

统一 OpenAI 兼容协议封装，支持多 provider：
- 岚风网关（lanfengai.cn，主通道，ox-alpha 等聚合模型）
- 智谱直连（open.bigmodel.cn，fallback）

视觉分析通过 image_url(base64 data URI) 传帧，同一请求里带上抽帧间隔让
模型估算时间戳，保证方案第 72 节的 Evidence 机制可回溯到 [mm:ss]。

实测限制（2026-08）：
- 岚风 ox-alpha：推理模型（JSON 任务需 thinking=disabled），16 图 OK
- glm-4.6v-flash：免费模型，429 限流频繁（重试可过），max_tokens 可到 32K
- glm-4.5-flash：推理模型，JSON 任务必须 thinking=disabled
"""
from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
from pathlib import Path
from typing import Any

import httpx

logger = logging.getLogger("llm")

# 429 限流重试：最多 6 次，指数退避（免费模型限流频繁）
_MAX_RETRIES = 6
_RETRY_BASE_DELAY = 10.0


def _has_image(messages: list[dict]) -> bool:
    for m in messages:
        c = m.get("content")
        if isinstance(c, list) and any(
            isinstance(b, dict) and b.get("type") == "image_url" for b in c
        ):
            return True
    return False


def _build_channels(settings) -> list[_Channel]:
    """按配置构建通道链（顺序即优先级）。

    视觉：岚风 ox-alpha → 智谱 glm-4.6v-flash（腾讯网关无视觉）
    文本：腾讯 hy3 → 岚风 → 智谱；模型名留空的通道不参与该任务。
    """
    channels: list[_Channel] = []
    if settings.tencent_api_key:
        channels.append(_Channel(
            "tencent", settings.tencent_api_key, settings.tencent_base_url,
            vision_model="", text_model=settings.tencent_text_model,
        ))
    if settings.lanfeng_api_key:
        channels.append(_Channel(
            "lanfeng", settings.lanfeng_api_key, settings.lanfeng_base_url,
            vision_model=settings.lanfeng_vision_model,
            text_model=settings.lanfeng_text_model,
        ))
    if settings.zhipu_api_key:
        channels.append(_Channel(
            "zhipu", settings.zhipu_api_key, settings.zhipu_base_url,
            vision_model=settings.glm_vision_model,
            text_model=settings.glm_text_model,
        ))
    return channels


def create_llm_client(settings) -> GLMClient:
    return GLMClient(_build_channels(settings))


def build_vision_client(settings) -> GLMClient:
    """视觉分析客户端：只保留有视觉模型的通道。"""
    channels = [
        ch for ch in _build_channels(settings) if ch.vision_model
    ]
    return GLMClient(channels)


def build_text_client(settings) -> GLMClient:
    """文本分析客户端：只保留有文本模型的通道。"""
    channels = [
        ch for ch in _build_channels(settings) if ch.text_model
    ]
    return GLMClient(channels)

# ---- 视频结构化分析 Prompt（方案第 68 节，强制 JSON 输出） ----
VIDEO_ANALYSIS_PROMPT = """你是竞品视频拆解专家。以下是同一个抖音视频按时间顺序等间隔抽取的帧。

【时间换算（必须严格遵守）】共 {n_frames} 帧，帧间隔 {interval:.1f} 秒，
第 N 张帧的实际时间 = N × {interval:.1f} 秒，视频总时长 {duration:.1f} 秒。
输出所有时间戳（structure/scenes/cta 的 s、e 字段）必须按此换算成真实秒数，
并均匀覆盖整个视频时长（0 ~ {duration:.0f} 秒），禁止全部挤在开头。

视频标题：{title}
互动：赞 {likes} / 评 {comments} / 分享 {shares}

{extra_context}严格输出紧凑 JSON（不要其他文字、不要代码块）：
{{
"hook": {{"type": "问题|冲突|结果展示|悬念|利益|反常识|身份|案例", "content": "前3-5秒实际说了/出现了什么", "why_effective": "为什么有效"}},
"structure": [{{"seg": "hook|problem|solution|demo|proof|cta", "s": 0, "e": 0, "note": "该段作用"}}],
"scenes": [{{"s": 0, "e": 0, "scene": "office|home|studio|street|store|screen_recording|other"}}],
"people": {{"count": 1, "role": "presenter|demo_user|无人出镜", "actions": ["动作描述"]}},
"screen_text": [{{"t": 0, "text": "画面中重要的屏幕文字/大字报（字幕轨已给出，仅补充遗漏的关键信息）", "role": "卖点|数据证明|CTA|氛围"}}],
"speech_summary": [{{"s": 0, "e": 0, "point": "口播要点"}}],
"visual_language": {{"shots": ["镜头语言描述"], "pace": "快|中|慢"}},
"cta": {{"type": "评论区|私信|主页|链接|其他", "content": ""}},
"selling_points": ["核心卖点1", "核心卖点2"],
"insights": ["内容策略关键观察"]
}}"""


def _fmt_timecode_list(items: list[dict], empty_hint: str) -> str:
    """[{start,end,text}] → "[mm:ss-mm:ss] text" 行文本。"""
    if not items:
        return empty_hint
    lines = []
    for it in items:
        s, e = it.get("start", 0), it.get("end", 0)
        text = it.get("text") or it.get("point") or ""
        lines.append(f"[{_tc(s)}-{_tc(e)}] {text}")
    return "\n".join(lines)


def _tc(sec: float) -> str:
    m, s = divmod(int(max(sec, 0)), 60)
    return f"{m:02d}:{s:02d}"

Comment = Any  # 避免循环导入，仅用于类型提示


class _Channel:
    """一个 LLM 供应商通道（key/url/模型映射）。"""

    def __init__(self, name: str, api_key: str, base_url: str,
                 vision_model: str, text_model: str, timeout: float = 300.0):
        self.name = name
        self.vision_model = vision_model
        self.text_model = text_model
        self.http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"), timeout=timeout,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    async def close(self) -> None:
        await self.http.aclose()


class GLMClient:
    """LLM 客户端：统一 chat/chat_json 接口，OpenAI 兼容协议。

    多通道链：主通道 429/5xx/空 content 重试耗尽后自动切换下一通道
    （模型名按通道自带映射，视觉/文本分别指定）。
    """

    def __init__(self, channels: list[_Channel]):
        if not channels:
            raise ValueError("未配置任何 LLM 通道")
        self._channels = channels
        self._idx = 0

    @property
    def _ch(self) -> _Channel:
        return self._channels[self._idx]

    async def close(self) -> None:
        for ch in self._channels:
            await ch.close()

    async def __aenter__(self) -> "GLMClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()

    async def _post(self, payload: dict) -> tuple[int, httpx.Response]:
        resp = await self._ch.http.post("/chat/completions", json=payload)
        return resp.status_code, resp

    @staticmethod
    def _extract(resp: httpx.Response) -> str | None:
        """200 且 content 非空 → 返回内容；否则 None（含空 content 情况）。"""
        data = resp.json()
        content = data["choices"][0]["message"].get("content") or ""
        return content if content.strip() else None

    async def chat(
        self,
        messages: list[dict],
        model: str,
        temperature: float = 0.3,
        max_tokens: int = 4096,
        thinking: bool | None = None,
    ) -> str:
        """thinking=None 不发送该参数；False 关闭思维链（推理模型如 glm-4.5-flash
        / ox-alpha / hy3 在 JSON 输出任务上必须关闭，否则 token 全耗在 reasoning_content）。

        每个通道内 429/5xx/空 content 指数退避重试；耗尽后切下一通道再试。
        """
        is_vision = _has_image(messages)
        last_error = ""
        for attempt in range(_MAX_RETRIES):
            payload: dict = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if thinking is not None:
                payload["thinking"] = {"type": "enabled" if thinking else "disabled"}

            try:
                code, resp = await self._post(payload)
            except httpx.HTTPError as e:
                last_error = f"{self._ch.name} 网络异常 {type(e).__name__}"
                await asyncio.sleep(_RETRY_BASE_DELAY)
                continue

            if code == 200:
                content = self._extract(resp)
                if content is not None:
                    return content
                finish = resp.json()["choices"][0].get("finish_reason")
                last_error = f"空 content（finish={finish}，思维链耗尽 token）"
                await asyncio.sleep(_RETRY_BASE_DELAY)
                continue
            if code == 429:
                last_error = f"{self._ch.name} 429 限流"
                await asyncio.sleep(_RETRY_BASE_DELAY * (2 ** attempt))
                continue
            if code >= 500:
                last_error = f"{self._ch.name} 服务端 {code}"
                await asyncio.sleep(_RETRY_BASE_DELAY)
                continue
            # 4xx 客户端错误（如模型名不对）也切下一通道
            last_error = f"{self._ch.name} {code}"
            break

        # 本通道耗尽 → 下一通道（模型名按新通道的任务类型映射）
        if self._idx + 1 < len(self._channels):
            self._idx += 1
            new_model = self._ch.vision_model if is_vision else self._ch.text_model
            logger.warning("通道 %s 失败（%s），切换到 %s",
                           self._channels[self._idx - 1].name, last_error, self._ch.name)
            return await self.chat(
                messages, new_model, temperature=temperature,
                max_tokens=max_tokens, thinking=thinking,
            )
        raise RuntimeError(f"全部 LLM 通道重试耗尽（最后错误: {last_error}）: model={model}")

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
            snippet = text[start : end + 1]
            try:
                return json.loads(snippet)
            except json.JSONDecodeError:
                fixed = _try_fix_json(snippet)
                if fixed is not None:
                    return fixed
        raise


def _try_fix_json(text: str) -> Any | None:
    """常见 LLM JSON 瑕疵修复（可组合）：字符串内裸换行、键之间缺逗号。"""
    import json as _json

    # 修 1：字符串值内裸换行。逐字符扫描，仅在 "字符串内部" 时把 \n 换成 \\n
    out = []
    in_str = False
    esc = False
    for ch in text:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            if ch == "\n" and not esc:
                out.append("\\n")
                continue
        elif ch == '"':
            in_str = True
        out.append(ch)
    fixed_nl = "".join(out)

    # 修 2：值后换行直接接下一个键（缺逗号）——此时已不在字符串内，
    # 形如  "…值"\n"key"  或  ]\n"key"  → 补逗号
    fixed = re.sub(r'(["\]\d])\s*\n(\s*")', r"\1,\n\2", fixed_nl)
    # 修 3：对象内部 } \n { 缺逗号
    fixed = re.sub(r"\}\s*\n(\s*\{)", r"},\n\1", fixed)

    for cand in (text, fixed_nl, fixed):
        try:
            return _json.loads(cand)
        except json.JSONDecodeError:
            continue
    return None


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
    transcript: list[dict] | None = None,
    subtitles: list[dict] | None = None,
) -> dict:
    """多帧 + 口播转录 + 字幕轨 → 视频结构化分析。

    transcript/subtitles 由本地 ASR 与密集 OCR 产出（带时间戳），
    作为完整文本证据注入 prompt（方案第 24 节 Visual+OCR+Speech 同步）。
    """
    parts = []
    if transcript:
        parts.append("完整口播转录（ASR，带时间戳）：\n" + _fmt_timecode_list(transcript, "（无语音）"))
    if subtitles:
        parts.append("屏幕字幕轨（密集OCR，带时间戳）：\n" + _fmt_timecode_list(subtitles, "（无屏幕字幕）"))
    if not transcript and not subtitles:
        parts.append("（注意：本视频无口播转录与字幕轨，请纯靠帧画面推断，时间戳按换算规则填写）")
    extra_context = ("\n\n".join(parts) + "\n\n") if parts else ""

    prompt = VIDEO_ANALYSIS_PROMPT.format(
        n_frames=len(frames),
        interval=interval,
        duration=duration,
        title=detail.get("title", ""),
        likes=detail.get("stats", {}).get("likes", 0),
        comments=detail.get("stats", {}).get("comments", 0),
        shares=detail.get("stats", {}).get("shares", 0),
        extra_context=extra_context,
    )
    content: list[dict] = [frame_image_content(f) for f in frames]
    content.append({"type": "text", "text": prompt})
    result = await glm.chat_json(
        [{"role": "user", "content": content}], model=model,
        max_tokens=4096,
    )
    return result if isinstance(result, dict) else {"raw": result}
