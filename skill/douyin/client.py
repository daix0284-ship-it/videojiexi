"""Douyin Data Skill - HTTP 客户端。

封装自部署的 Douyin_TikTok_Download_API（https://github.com/Evil0ctal/Douyin_TikTok_Download_API）。
本模块是数据源可替换层：未来切换官方抖音 MCP 时仅重写此处，
上层（video.py / comments.py / creator.py / pipeline）接口保持不变。

端点响应统一为 {"code": 200, "router": ..., "data": ...}，这里只返回 data。
"""
from __future__ import annotations

from typing import Any

import httpx


class DouyinAPIError(RuntimeError):
    """数据源接口返回异常。"""


class DouyinAPIClient:
    def __init__(self, base_url: str, timeout: float = 60.0):
        self._http = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout,
            headers={"User-Agent": "competitor-intelligence/0.1"},
        )

    async def close(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> "DouyinAPIClient":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.close()

    async def _get(self, path: str, params: dict | None = None) -> Any:
        resp = await self._http.get(path, params=params)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("code") != 200:
            raise DouyinAPIError(f"{path} 返回异常: code={payload.get('code')}")
        return payload.get("data")

    # ---- 混合解析（任意分享链接/口令 → 结构化数据，含无水印直链） ----
    async def hybrid_video_data(self, url: str, minimal: bool = False) -> dict:
        return await self._get("/hybrid/video_data", {"url": url, "minimal": minimal})

    # ---- 作品 ----
    async def extract_aweme_id(self, url: str) -> str:
        return str(await self._get("/douyin/web/get_aweme_id", {"url": url}))

    async def fetch_one_video(self, aweme_id: str) -> dict:
        return await self._get("/douyin/web/fetch_one_video", {"aweme_id": aweme_id})

    # ---- 评论 ----
    async def fetch_video_comments(self, aweme_id: str, cursor: int = 0, count: int = 20) -> dict:
        return await self._get(
            "/douyin/web/fetch_video_comments",
            {"aweme_id": aweme_id, "cursor": cursor, "count": count},
        )

    async def fetch_comment_replies(
        self, item_id: str, comment_id: str, cursor: int = 0, count: int = 20
    ) -> dict:
        return await self._get(
            "/douyin/web/fetch_video_comment_replies",
            {"item_id": item_id, "comment_id": comment_id, "cursor": cursor, "count": count},
        )

    # ---- 作者 ----
    async def fetch_user_profile(self, sec_user_id: str) -> dict:
        return await self._get("/douyin/web/handler_user_profile", {"sec_user_id": sec_user_id})

    async def fetch_user_post_videos(
        self, sec_user_id: str, max_cursor: int = 0, count: int = 20
    ) -> dict:
        return await self._get(
            "/douyin/web/fetch_user_post_videos",
            {"sec_user_id": sec_user_id, "max_cursor": max_cursor, "count": count},
        )
