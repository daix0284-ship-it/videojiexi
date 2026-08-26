"""Douyin Data Skill - 竞品账号数据（MVP-2 使用，端点已就绪）。"""
from __future__ import annotations

from dataclasses import asdict, dataclass

from .client import DouyinAPIClient


@dataclass
class Creator:
    sec_user_id: str
    nickname: str = ""
    follower_count: int = 0
    total_favorited: int = 0
    video_count: int = 0
    signature: str = ""
    raw: dict = None  # type: ignore[assignment]

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw", None)
        return d


def normalize_user_profile(data: dict) -> Creator:
    user = data.get("user") or data
    return Creator(
        sec_user_id=user.get("sec_uid") or "",
        nickname=user.get("nickname") or "",
        follower_count=int(user.get("follower_count") or 0),
        total_favorited=int(user.get("total_favorited") or 0),
        video_count=int(user.get("aweme_count") or 0),
        signature=(user.get("signature") or "").strip(),
        raw=data,
    )


async def get_creator(client: DouyinAPIClient, sec_user_id: str) -> Creator:
    return normalize_user_profile(await client.fetch_user_profile(sec_user_id))


async def get_creator_videos(
    client: DouyinAPIClient, sec_user_id: str, max_count: int = 30, page_size: int = 20
) -> list[dict]:
    """翻页抓取账号作品列表（返回原始 aweme 摘要列表，含统计数据）。

    注意：该接口按时间倒序返回，max_cursor 翻页。
    """
    from .video import normalize_hybrid_data  # noqa: F401  (MVP-2 再做批量归一化)

    awemes: list[dict] = []
    cursor = 0
    while len(awemes) < max_count:
        data = await client.fetch_user_post_videos(
            sec_user_id, max_cursor=cursor, count=page_size
        )
        batch = data.get("aweme_list") or []
        if not batch:
            break
        awemes.extend(batch)
        if not data.get("has_more"):
            break
        cursor = int(data.get("max_cursor") or 0)
    return awemes[:max_count]
