"""排查服务器上 JSONDecodeError：直接在服务器复现 GLM 返回并看原始输出。"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, "/www/wwwroot/videojiexi")
import os
os.chdir("/www/wwwroot/videojiexi")

from config import get_settings
from skill.video.glm import GLMClient, build_text_client, parse_json_content, VIDEO_ANALYSIS_PROMPT
from skill.video.glm import _fmt_timecode_list

# 复刻 classify_comments 的调用
from skill.comments.classifier import _CLASSIFY_PROMPT, _clean_for_llm, _flatten_comments

comments = json.loads(Path("data/jobs/7380669569225985291/comments.json").read_text(encoding="utf-8"))
flat = _clean_for_llm(_flatten_comments(comments))
batch = flat[:50]
comments_text = "\n".join(
    json.dumps({"i": c["i"], "text": c["text"], "likes": c["likes"]}, ensure_ascii=False)
    for c in batch
)
prompt = _CLASSIFY_PROMPT.format(
    title="油皮混油混干闭眼入", _categories="question|praise|criticism|skepticism|feature_request|price|purchase_intent|usage_problem|comparison|experience|other", comments=comments_text
)

settings = get_settings()
tglm = build_text_client(settings)


async def main():
    # 直接 chat 拿原始文本（不走 chat_json）
    raw = await tglm.chat(
        [{"role": "user", "content": prompt}],
        model=tglm._channels[0].text_model,
        thinking=False, max_tokens=4096,
    )
    print("=== 原始返回（前500字）===")
    print(raw[:500])
    print("=== 原始返回（后300字）===")
    print(raw[-300:])
    print("=== 总长度:", len(raw))
    try:
        parse_json_content(raw)
        print("解析 OK")
    except Exception as e:
        print("解析失败:", e)

asyncio.run(main())
