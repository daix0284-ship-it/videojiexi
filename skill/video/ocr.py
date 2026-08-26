"""Video Understanding Skill - 密集帧 OCR 字幕轨（RapidOCR）。

GLM 稀疏 16 帧会漏掉帧间字幕，这里用 2fps 密集抽帧 + 本地 OCR 逐帧识别：
- 每帧取「底部主字幕」（抖音字幕固定在画面下方，取底部区域内面积最大的文本框）
- 相邻帧相同文本去重合并 → 字幕事件 {start, end, text}
非语音屏幕文字（价格牌/产品名大字报）也被捕获（方案第 23 节）。

RapidOCR 模型内置于 pip 包，无网络下载。
"""
from __future__ import annotations

import asyncio
import logging
import re
from functools import lru_cache
from pathlib import Path

from config import get_settings
from skill.video.ffmpeg import FFmpegError, _run, exe

logger = logging.getLogger("ocr")

# 底部字幕判定：文本框中心纵坐标在画面高度的此比例以下
_BOTTOM_RATIO = 0.62


class OCRError(RuntimeError):
    pass


@lru_cache
def _ocr():
    from rapidocr_onnxruntime import RapidOCR

    logger.info("初始化 RapidOCR")
    return RapidOCR()


def _frame_texts(img_path: Path) -> list[tuple[list, str, float]]:
    """单帧 → [(box, text, conf)]。"""
    result, _ = _ocr()(str(img_path))
    out = []
    for item in result or []:
        box, text, conf = item[0], item[1], item[2]
        if text and float(conf) > 0.5:
            out.append((box, text, float(conf)))
    return out


def _pick_subtitle(texts: list[tuple[list, str, float]], frame_h: int) -> str:
    """取底部区域面积最大的文本作为主字幕；底部没有则回退全局最大。"""
    def area(box) -> float:
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        return (max(xs) - min(xs)) * (max(ys) - min(ys))

    def center_y(box) -> float:
        return sum(p[1] for p in box) / len(box)

    bottom = [t for t in texts if center_y(t[0]) / frame_h > _BOTTOM_RATIO]
    pool = bottom or texts
    if not pool:
        return ""
    return max(pool, key=lambda t: area(t[0]))[1].strip()


def _norm(text: str) -> str:
    """去空白与常见标点，用于相邻帧字幕相同判定。"""
    return re.sub(r"[\s，。？！、,.?!~～·…：:；;""''\"']+", "", text)


async def _dense_frames(video_path: Path, out_dir: Path, fps: float) -> list[Path]:
    """按 fps 密集抽帧（幂等：已有帧则复用）。"""
    if out_dir.exists() and any(out_dir.glob("d_*.jpg")):
        return sorted(out_dir.glob("d_*.jpg"))
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        await _run(
            [
                exe("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(video_path),
                "-vf", f"fps={fps},scale=768:-2",
                "-q:v", "4",
                str(out_dir / "d_%05d.jpg"),
            ]
        )
    except FFmpegError as e:
        raise OCRError(f"密集抽帧失败: {e}") from e
    return sorted(out_dir.glob("d_*.jpg"))


def _merge_events(cues: list[tuple[float, str]], fps: float) -> list[dict]:
    """(timestamp, text) 序列 → 连续相同文本合并为事件。"""
    events: list[dict] = []
    gap = 1.5 / fps  # 允许的漏检间隙（约1.5帧）
    for ts, text in cues:
        if not text:
            continue
        if events:
            last = events[-1]
            if _norm(last["text"]) == _norm(text) and ts - last["end"] <= gap + 0.6:
                last["end"] = ts
                continue
        events.append({"start": round(ts, 1), "end": round(ts, 1), "text": text})
    # 单帧事件（start==end）补一帧时长
    for ev in events:
        if ev["end"] <= ev["start"]:
            ev["end"] = round(ev["start"] + 1.0 / fps, 1)
    return events


async def extract_subtitle_track(
    video_path: Path, work_dir: Path, fps: float | None = None
) -> list[dict]:
    """视频 → 字幕事件列表 [{"start", "end", "text"}]。"""
    s = get_settings()
    fps = fps or s.ocr_fps
    frames = await _dense_frames(video_path, work_dir / "ocr_frames", fps)

    def _run_ocr_all() -> list[tuple[float, str]]:
        cues: list[tuple[float, str]] = []
        for i, f in enumerate(frames):
            # ffmpeg %05d 从 1 开始：第 n 帧时间 ≈ (n-1)/fps
            ts = i / fps
            texts = _frame_texts(f)
            if not texts:
                cues.append((ts, ""))
                continue
            # 从 box 坐标推帧高（取所有文本框的最大 y）
            frame_h = max(p[1] for t in texts for p in t[0])
            cues.append((ts, _pick_subtitle(texts, frame_h)))
        return cues

    try:
        cues = await asyncio.to_thread(_run_ocr_all)
    except Exception as e:
        raise OCRError(f"OCR 失败: {e}") from e
    events = _merge_events(cues, fps)
    logger.info("字幕轨: %d 帧 → %d 个字幕事件", len(frames), len(events))
    return events
