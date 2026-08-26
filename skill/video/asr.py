"""Video Understanding Skill - ASR 口播转写。

TODO(MVP-1 后续): 接入 faster-whisper（本地 CPU）或 ASR API。
当前 GLM 视觉分析已覆盖画面/屏幕文字，口播文本是盲区，尽快补上。
"""
from __future__ import annotations


async def transcribe(video_path) -> str:
    raise NotImplementedError("ASR 尚未接入（计划 faster-whisper / ASR API）")
