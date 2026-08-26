"""Video Understanding Skill - FFmpeg 抽帧与时长探测。"""
from __future__ import annotations

import asyncio
from pathlib import Path

# 输出帧最大宽度（控制 GLM token 消耗，竖屏 9:16 亦适用）
_FRAME_WIDTH = 768


class FFmpegError(RuntimeError):
    pass


async def _run(cmd: list[str]) -> str:
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise FFmpegError(f"命令失败: {' '.join(cmd[:4])}...: {stderr.decode(errors='ignore')[:500]}")
    return stdout.decode(errors="ignore")


async def get_duration(video_path: Path) -> float:
    """ffprobe 读取视频时长（秒）。"""
    out = await _run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ]
    )
    return float(out.strip())


async def extract_frames(
    video_path: Path, out_dir: Path, interval: float = 2.0, max_frames: int = 16
) -> list[Path]:
    """等间隔抽帧到 out_dir，返回按时间排序的帧列表（幂等：已有帧则直接复用）。"""
    if out_dir.exists() and any(out_dir.glob("frame_*.jpg")):
        return sorted(out_dir.glob("frame_*.jpg"))

    out_dir.mkdir(parents=True, exist_ok=True)
    await _run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            "-i", str(video_path),
            "-vf", f"fps=1/{interval},scale={_FRAME_WIDTH}:-2",
            "-frames:v", str(max_frames),
            "-q:v", "3",
            str(out_dir / "frame_%03d.jpg"),
        ]
    )
    return sorted(out_dir.glob("frame_*.jpg"))
