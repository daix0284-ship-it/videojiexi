"""Video Understanding Skill - ASR 口播转写（faster-whisper，本地 CPU）。

抖音视频字幕≈口播内容，ASR 是完整抓取字幕的主通道（方案第 24 节）。
输出带时间戳的 segment 列表，供结构分析与报告的 Evidence 机制使用。

模型经 HF 镜像下载（国内可达），首次运行下载 small int8 ≈ 484MB。
"""
from __future__ import annotations

import asyncio
import logging
import os

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")  # 必须在 import faster_whisper 前

from functools import lru_cache
from pathlib import Path

from config import get_settings

logger = logging.getLogger("asr")


class ASRError(RuntimeError):
    pass


@lru_cache
def _model():
    from faster_whisper import WhisperModel

    s = get_settings()
    # 优先使用仓库内本地模型目录（离线可用）；否则走 HF 缓存（需网络）
    local_dir = Path(__file__).resolve().parents[2] / "models" / f"whisper-{s.asr_model}"
    model_ref = str(local_dir) if (local_dir / "config.json").exists() else s.asr_model
    logger.info("加载 Whisper 模型: %s (int8/cpu)", model_ref)
    return WhisperModel(model_ref, device="cpu", compute_type="int8")


async def transcribe(
    video_path: Path,
    initial_prompt: str | None = None,
    hotwords: str | None = None,
) -> list[dict]:
    """视频 → [{"start": 0.0, "end": 3.2, "text": "..."}]（秒）。无语音返回 []。

    initial_prompt / hotwords：领域词表（视频标题、画面字幕、评论高频词），
    用于纠正口音/同音字错误（如"洗面奶"→"鞋面"）。
    """

    def _run() -> list[dict]:
        kwargs: dict = dict(vad_filter=True, beam_size=5)
        if initial_prompt:
            kwargs["initial_prompt"] = initial_prompt
        if hotwords:
            kwargs["hotwords"] = hotwords
        segments, info = _model().transcribe(str(video_path), **kwargs)
        return [
            {"start": round(seg.start, 1), "end": round(seg.end, 1), "text": seg.text.strip()}
            for seg in segments
            if seg.text.strip()
        ]

    try:
        return await asyncio.to_thread(_run)
    except Exception as e:
        raise ASRError(f"转写失败: {e}") from e
