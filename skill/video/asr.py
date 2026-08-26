"""Video Understanding Skill - ASR 口播转写（多引擎：funasr / whisper）。

抖音视频字幕≈口播内容，ASR 是完整抓取字幕的主通道（方案第 24 节）。
输出带时间戳的 segment 列表，供结构分析与报告的 Evidence 机制使用。

引擎选择（VCI_ASR_ENGINE）：
- funasr（推荐）: 阿里开源，CPU 上比 whisper 快 5-10 倍，中文准确率更高，
  原生热词支持（接管线领域词表），模型自动经 ModelScope/HF 镜像下载
  （SenseVoiceSmall ≈ 230MB / paraformer-zh ≈ 840MB）
- whisper: faster-whisper int8（备选，多语种泛化更好）

模型经 HF 镜像下载，首次运行需联网。
"""
from __future__ import annotations

import asyncio
import logging
import os

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")  # 需在 import 前设置

from functools import lru_cache
from pathlib import Path

from config import get_settings

logger = logging.getLogger("asr")


class ASRError(RuntimeError):
    pass


# ---------------- FunASR 引擎 ----------------

def _ensure_ffmpeg_on_path() -> None:
    """torchaudio 解码 mp4 需要 PATH 中的 ffmpeg；注入 FFMPEG_BIN 配置。"""
    import shutil

    if shutil.which("ffmpeg"):
        return
    cfg_bin = get_settings().ffmpeg_bin
    if cfg_bin:
        import os as _os

        _os.environ["PATH"] = str(Path(cfg_bin)) + _os.pathsep + _os.environ.get("PATH", "")


@lru_cache
def _funasr_model(engine: str):
    from funasr import AutoModel

    _ensure_ffmpeg_on_path()

    s = get_settings()
    model_name = s.asr_model or "iic/SenseVoiceSmall"
    # SenseVoice 无需 VAD/punc（内置标点）；paraformer 配 VAD+标点
    if "sensevoice" in model_name.lower():
        model = AutoModel(model=model_name, disable_update=True, device="cpu")
    else:
        model = AutoModel(
            model=model_name,
            vad_model="fsmn-vad",
            punc_model="ct-punc",
            disable_update=True,
            device="cpu",
        )
    logger.info("加载 FunASR 模型: %s (cpu)", model_name)
    return model


def _run_funasr(video_path: Path, hotwords: str | None) -> list[dict]:
    model = _funasr_model("funasr")
    s = get_settings()
    model_name = s.asr_model or "iic/SenseVoiceSmall"
    kwargs: dict = {}
    if hotwords and "paraformer" in model_name.lower():
        kwargs["hotword"] = hotwords  # paraformer 原生热词
    res_list = model.generate(input=str(video_path), **kwargs)
    out: list[dict] = []
    for res in res_list:
        # 带 VAD 的 paraformer：sentence_info 逐句带时间戳
        if "sentence_info" in res:
            for seg in res["sentence_info"]:
                text = _clean_sensevoice_tags(seg.get("text") or "")
                if text:
                    out.append({
                        "start": round(seg["start"] / 1000, 1),
                        "end": round(seg["end"] / 1000, 1),
                        "text": text,
                    })
            continue
        # SenseVoice：整段文本，无句级时间戳 → 单段返回
        text = _clean_sensevoice_tags(res.get("text") or "")
        if text:
            out.append({"start": 0.0, "end": 0.0, "text": text})
    return out


def _clean_sensevoice_tags(text: str) -> str:
    """去掉 SenseVoice 富文本标签（<|zh|><|NEUTRAL|><|Speech|> 等）。"""
    import re

    return re.sub(r"<\|[^|]*\|>", "", text).strip()


# ---------------- Whisper 引擎 ----------------

@lru_cache
def _whisper_model():
    from faster_whisper import WhisperModel

    s = get_settings()
    # 优先使用仓库内本地模型目录（离线可用）；否则走 HF 缓存（需网络）
    local_dir = Path(__file__).resolve().parents[2] / "models" / f"whisper-{s.asr_model}"
    model_ref = str(local_dir) if (local_dir / "config.json").exists() else s.asr_model
    logger.info("加载 Whisper 模型: %s (int8/cpu)", model_ref)
    return WhisperModel(model_ref, device="cpu", compute_type="int8")


def _run_whisper(video_path: Path, initial_prompt: str | None) -> list[dict]:
    kwargs: dict = dict(vad_filter=True, beam_size=5)
    if initial_prompt:
        kwargs["initial_prompt"] = initial_prompt
    segments, info = _whisper_model().transcribe(str(video_path), **kwargs)
    return [
        {"start": round(seg.start, 1), "end": round(seg.end, 1), "text": seg.text.strip()}
        for seg in segments
        if seg.text.strip()
    ]


# ---------------- 统一入口 ----------------

async def transcribe(
    video_path: Path,
    initial_prompt: str | None = None,
    hotwords: str | None = None,
) -> list[dict]:
    """视频 → [{"start": 0.0, "end": 3.2, "text": "..."}]（秒）。无语音返回 []。

    - whisper 引擎用 initial_prompt（解码偏置纠口音）
    - funasr/paraformer 引擎用原生 hotwords；SenseVoice 则两者都不用
      （其上下文理解本身较强，词表兜底交给报告层语境纠错）
    """
    engine = get_settings().asr_engine

    def _run() -> list[dict]:
        if engine == "funasr":
            return _run_funasr(video_path, hotwords)
        return _run_whisper(video_path, initial_prompt)

    try:
        return await asyncio.to_thread(_run)
    except Exception as e:
        raise ASRError(f"转写失败({engine}): {e}") from e
