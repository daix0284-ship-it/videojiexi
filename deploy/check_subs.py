import json
import re

subs = json.load(open("data/jobs/7380669569225985291/subtitles.json", encoding="utf-8"))
en = [s for s in subs if not re.search(r"[\u4e00-\u9fa5]", s["text"])]
print(f"最终字幕事件: {len(subs)} | 纯英文残留: {len(en)}")
for s in subs[:14]:
    print(f"  [{s['start']:5.1f}-{s['end']:5.1f}] ({s.get('source', '?')}) {s['text'][:42]}")
if en:
    print("英文残留明细:", [s["text"] for s in en][:10])
