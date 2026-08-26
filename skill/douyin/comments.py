"""Douyin Data Skill - 评论与回复。

方案第 16 节：Comment + Replies 必须作为完整讨论 Thread 抓取，
高赞评论的回复里往往藏着真实需求与购买意图。
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass, field
from typing import Any

from .client import DouyinAPIClient

# 同一时刻对数据源的并发请求数（避免触发风控）
_MAX_CONCURRENCY = 3


@dataclass
class Comment:
    comment_id: str
    text: str
    likes: int
    reply_count: int
    created_at: str = ""  # ISO
    user_nickname: str = ""
    replies: list["Comment"] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["replies"] = [r.to_dict() for r in self.replies]
        return d


def _parse_comment(raw: dict) -> Comment:
    user = raw.get("user") or {}
    return Comment(
        comment_id=str(raw.get("cid") or raw.get("comment_id") or ""),
        text=(raw.get("text") or "").strip(),
        likes=int(raw.get("digg_count") or 0),
        reply_count=int(raw.get("reply_comment_total") or raw.get("reply_count") or 0),
        created_at=str(raw.get("create_time") or ""),
        user_nickname=user.get("nickname") or "",
    )


async def get_comments(
    client: DouyinAPIClient, aweme_id: str, max_count: int = 200, page_size: int = 20
) -> list[Comment]:
    """翻页抓取一级评论（按热度排序，默认取前 max_count 条）。"""
    comments: list[Comment] = []
    cursor = 0
    while len(comments) < max_count:
        data = await client.fetch_video_comments(aweme_id, cursor=cursor, count=page_size)
        batch = [_parse_comment(c) for c in (data.get("comments") or [])]
        if not batch:
            break
        comments.extend(batch)
        if not data.get("has_more"):
            break
        cursor = int(data.get("cursor") or cursor + page_size)
    # 去重（cid）
    seen: set[str] = set()
    unique: list[Comment] = []
    for c in comments:
        if c.comment_id and c.comment_id not in seen:
            seen.add(c.comment_id)
            unique.append(c)
    return unique[:max_count]


async def get_replies(
    client: DouyinAPIClient,
    aweme_id: str,
    comment_id: str,
    max_count: int = 50,
    page_size: int = 20,
) -> list[Comment]:
    """抓取指定一级评论下的回复。"""
    replies: list[Comment] = []
    cursor = 0
    while len(replies) < max_count:
        data = await client.fetch_comment_replies(
            aweme_id, comment_id, cursor=cursor, count=page_size
        )
        batch = [_parse_comment(c) for c in (data.get("comments") or [])]
        if not batch:
            break
        replies.extend(batch)
        if not data.get("has_more"):
            break
        cursor = int(data.get("cursor") or cursor + page_size)
    return replies[:max_count]


async def get_comment_threads(
    client: DouyinAPIClient,
    aweme_id: str,
    max_comments: int = 200,
    top_n_replies: int = 20,
    replies_per_comment: int = 30,
) -> list[Comment]:
    """一级评论 + 高赞评论的回复，组成完整 Thread。

    策略：只对点赞最高的 top_n_replies 条一级评论抓回复，
    控制请求量同时保住最有价值的讨论串。
    """
    comments = await get_comments(client, aweme_id, max_count=max_comments)
    targets = sorted(comments, key=lambda c: c.likes, reverse=True)[:top_n_replies]
    targets = [c for c in targets if c.reply_count > 0]
    if not targets:
        return comments

    sem = asyncio.Semaphore(_MAX_CONCURRENCY)

    async def fetch_replies(comment: Comment) -> None:
        async with sem:
            try:
                comment.replies = await get_replies(
                    client, aweme_id, comment.comment_id, max_count=replies_per_comment
                )
            except Exception:
                # 单条回复失败不阻塞整体（回复接口偶发风控）
                comment.replies = []

    await asyncio.gather(*(fetch_replies(c) for c in targets))
    return comments
