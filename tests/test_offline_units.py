"""单元测试：数据归一化与评论解析（离线 fixture，不依赖网络与数据源）。"""
from __future__ import annotations

import pytest

from skill.comments.classifier import aggregate
from skill.douyin.client import DouyinAPIError
from skill.douyin.comments import _parse_comment
from skill.douyin.video import normalize_hybrid_data
from skill.video.glm import parse_json_content

# 来自 /api/hybrid/video_data 的 douyin 视频响应样例（字段结构取自 hybrid_crawler.py）
HYBRID_VIDEO_FIXTURE = {
    "type": "video",
    "platform": "douyin",
    "video_id": "7372484719365098803",
    "desc": "AI 帮你自动写公众号文章 #AI #效率工具",
    "create_time": 1724000000,
    "author": {"nickname": "竞品账号A", "sec_uid": "MS4wLjABAAAA_test"},
    "music": {"title": "BGM"},
    "statistics": {
        "digg_count": 123456,
        "comment_count": 3210,
        "share_count": 8765,
        "collect_count": 4321,
    },
    "cover_data": {},
    "hashtags": [],
    "video_data": {
        "wm_video_url": "https://aweme.snssdk.com/aweme/v1/playwm/?video_id=x",
        "nwm_video_url": "https://aweme.snssdk.com/aweme/v1/play/?video_id=x",
        "nwm_video_url_HQ": "https://www.douyin.com/aweme/v1/play/?video_id=x&ratio=1080p",
    },
}

COMMENT_FIXTURE = {
    "cid": "7354669356632638218",
    "text": "这个多少钱？",
    "digg_count": 230,
    "reply_comment_total": 18,
    "create_time": "1724000000",
    "user": {"nickname": "用户A"},
}


class TestNormalizeHybridData:
    def test_basic_mapping(self):
        d = normalize_hybrid_data(HYBRID_VIDEO_FIXTURE)
        assert d.video_id == "7372484719365098803"
        assert d.title.startswith("AI 帮你自动写")
        assert d.author_name == "竞品账号A"
        assert d.author_sec_uid == "MS4wLjABAAAA_test"
        assert d.stats.likes == 123456
        assert d.stats.comments == 3210
        assert d.stats.shares == 8765
        assert d.stats.favorites == 4321
        assert d.video_url.endswith("ratio=1080p")  # 优先 HQ 直链
        assert d.published_at.startswith("20")
        assert d.raw is HYBRID_VIDEO_FIXTURE  # 保留原始数据

    def test_to_dict_excludes_raw(self):
        d = normalize_hybrid_data(HYBRID_VIDEO_FIXTURE)
        assert "raw" not in d.to_dict()

    def test_missing_fields_tolerated(self):
        d = normalize_hybrid_data({"type": "video", "platform": "douyin"})
        assert d.video_id == ""
        assert d.stats.likes == 0
        assert d.published_at == ""

    def test_image_post_rejected(self):
        with pytest.raises(DouyinAPIError):
            normalize_hybrid_data({"type": "image", "platform": "douyin"})


class TestCommentParsing:
    def test_parse_comment(self):
        c = _parse_comment(COMMENT_FIXTURE)
        assert c.comment_id == "7354669356632638218"
        assert c.text == "这个多少钱？"
        assert c.likes == 230
        assert c.reply_count == 18
        assert c.user_nickname == "用户A"

    def test_parse_comment_missing_fields(self):
        c = _parse_comment({})
        assert c.comment_id == ""
        assert c.likes == 0
        assert c.reply_count == 0


class TestAggregate:
    def test_topic_distribution(self):
        classified = [
            {"topic": "price", "likes": 10, "text": "多少钱"},
            {"topic": "price", "likes": 5, "text": "有没有免费版"},
            {"topic": "question", "likes": 2, "text": "怎么下载"},
        ]
        agg = aggregate(classified)
        assert agg["total"] == 3
        assert agg["topics"][0] == {"topic": "price", "count": 2, "ratio": 0.667}
        # 代表性评论按点赞排序
        assert agg["examples"]["price"][0]["likes"] == 10


class TestParseJsonContent:
    def test_plain_json(self):
        assert parse_json_content('{"a": 1}') == {"a": 1}

    def test_fenced_json(self):
        assert parse_json_content('```json\n{"a": 1}\n```') == {"a": 1}

    def test_json_with_prefix_text(self):
        assert parse_json_content('结果是 {"a": 1} 请查收') == {"a": 1}
