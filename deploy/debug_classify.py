"""检查 chat() 拿到的完整响应结构（可能是 reasoning_content 或 finish_reason 问题）。"""
import asyncio
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import get_settings
from skill.comments.classifier import _CLASSIFY_PROMPT, _clean_for_llm, _flatten_comments


async def main():
    s = get_settings()
    comments = json.loads(
        Path("data/jobs/7380669569225985291/comments.json").read_text(encoding="utf-8")
    )
    flat = _clean_for_llm(_flatten_comments(comments))
    batch = flat[:50]
    comments_text = "\n".join(
        json.dumps({"i": c["i"], "text": c["text"], "likes": c["likes"]}, ensure_ascii=False)
        for c in batch
    )
    prompt = _CLASSIFY_PROMPT.format(
        title="油皮混油混干闭眼入", _categories="question|price", comments=comments_text
    )

    async with httpx.AsyncClient(
        base_url=s.zhipu_base_url,
        headers={"Authorization": f"Bearer {s.zhipu_api_key}"},
        timeout=300,
    ) as http:
        resp = await http.post(
            "/chat/completions",
            json={
                "model": s.glm_text_model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
                "max_tokens": 4096,
            },
        )
    payload = resp.json()
    print("finish_reason:", payload["choices"][0].get("finish_reason"))
    msg = payload["choices"][0]["message"]
    print("message keys:", list(msg.keys()))
    print("content 长度:", len(msg.get("content") or ""))
    rc = msg.get("reasoning_content")
    print("reasoning_content 长度:", len(rc) if rc else 0)
    if rc:
        print("reasoning 前200字:", rc[:200])
    print("usage:", payload.get("usage"))


asyncio.run(main())
