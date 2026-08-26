"""Douyin Data Skill - 视频数据归一化与下载。

把数据源原始响应转换为开发方案第 14 节定义的统一 schema：
VideoDetail / VideoStats，供后续分析与报告层使用。
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from .client import DouyinAPIClient, DouyinAPIError

# 抖音 CDN 对无 UA 的请求可能拒绝
_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


@dataclass
class VideoStats:
    likes: int = 0
    comments: int = 0
    shares: int = 0
    favorites: int = 0


@dataclass
class VideoDetail:
    video_id: str
    url: str
    title: str
    description: str = ""
    author_name: str = ""
    author_sec_uid: str = ""
    stats: VideoStats = field(default_factory=VideoStats)
    published_at: str = ""
    video_url: str = ""  # 无水印直链
    duration: float | None = None  # 秒；下载后由 ffprobe 补全
    raw: dict = field(default_factory=dict, repr=False)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw", None)
        return d


def _to_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _to_iso(ts: Any) -> str:
    """unix 秒 → ISO 8601（本地时区）。"""
    try:
        return datetime.fromtimestamp(int(ts), tz=timezone.utc).astimezone().isoformat()
    except (TypeError, ValueError, OSError):
        return ""


def normalize_hybrid_data(data: dict) -> VideoDetail:
    """把 /api/hybrid/video_data 返回的 data 归一化为 VideoDetail。

    关键字段（源自 crawlers/hybrid/hybrid_crawler.py）：
    type / platform / video_id / desc / create_time / author / statistics
    / video_data.nwm_video_url(HQ) / music / hashtags
    """
    if data.get("platform") == "douyin" and data.get("type") == "image":
        raise DouyinAPIError("图集作品暂不支持（MVP-1 仅支持视频）")

    stats = data.get("statistics") or {}
    author = data.get("author") or {}
    video_data = data.get("video_data") or {}
    video_url = video_data.get("nwm_video_url_HQ") or video_data.get("nwm_video_url") or ""

    return VideoDetail(
        video_id=str(data.get("video_id") or ""),
        url=f"https://www.douyin.com/video/{data.get('video_id')}",
        title=(data.get("desc") or "").strip(),
        author_name=author.get("nickname") or "",
        author_sec_uid=author.get("sec_uid") or "",
        stats=VideoStats(
            likes=_to_int(stats.get("digg_count")),
            comments=_to_int(stats.get("comment_count")),
            shares=_to_int(stats.get("share_count")),
            favorites=_to_int(stats.get("collect_count")),
        ),
        published_at=_to_iso(data.get("create_time")),
        video_url=video_url,
        raw=data,
    )


async def get_video_detail(client: DouyinAPIClient, url: str) -> VideoDetail:
    """任意抖音链接（短链/口令/网页链接）→ 归一化详情。

    minimal=True：数据源做归一化（type/platform/video_id/video_data 结构）；
    minimal=False 会直接返回原始 aweme_detail，字段位置完全不同。
    """
    data = await client.hybrid_video_data(url, minimal=True)
    detail = normalize_hybrid_data(data)
    if not detail.video_id:
        raise DouyinAPIError(f"无法从链接解析出作品 id: {url}")
    return detail


async def download_video(
    detail: VideoDetail, save_path: Path, timeout: float = 300.0
) -> Path:
    """流式下载无水印视频。抖音 CDN 直链可直接下载（TikTok 需经数据源中转，暂不支持）。"""
    if not detail.video_url:
        raise DouyinAPIError(f"作品 {detail.video_id} 无可用视频直链")
    save_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = save_path.with_suffix(".part")
    async with httpx.AsyncClient(
        headers={"User-Agent": _UA, "Referer": "https://www.douyin.com/"},
        timeout=timeout,
        follow_redirects=True,
    ) as http:
        async with http.stream("GET", detail.video_url) as resp:
            resp.raise_for_status()
            with open(tmp_path, "wb") as f:
                async for chunk in resp.aiter_bytes(chunk_size=1 << 20):
                    f.write(chunk)
    tmp_path.replace(save_path)
    return save_path
