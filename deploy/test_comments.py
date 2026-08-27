"""快速检查候选视频的评论可用性。"""
import httpx

BASE = "http://127.0.0.1:8080/api"
CANDIDATES = [
    ("7672304651466902838", "李院长面部护理-洗面奶"),
    ("7380669569225985291", "油皮混油洗面奶测评"),
]

for vid, name in CANDIDATES:
    r = httpx.get(
        f"{BASE}/douyin/web/fetch_video_comments",
        params={"aweme_id": vid, "cursor": 0, "count": 20},
        timeout=60,
    )
    data = r.json().get("data") or {}
    comments = data.get("comments") or []
    total = data.get("total")
    print(f"{name} [{vid}]: total={total} 本页={len(comments)} has_more={data.get('has_more')}")
    for c in comments[:2]:
        print(f"   - {c.get('text', '')[:30]}")
