"""分析 subtitles.json 里的英文乱码条目：时间分布、变体、来源推断。"""
import json
import re

subs = json.load(open("data/jobs/7380669569225985291/subtitles.json", encoding="utf-8"))

en_items = [s for s in subs if re.search(r"[A-Za-z]", s["text"]) and not re.search(r"[\u4e00-\u9fa5]", s["text"])]
cn_items = [s for s in subs if re.search(r"[\u4e00-\u9fa5]", s["text"])]

print(f"字幕事件总数: {len(subs)} | 纯中文: {len(cn_items)} | 纯英文/乱码: {len(en_items)}")
print()
print("=== 英文条目明细（时间 + 文本）===")
for s in en_items:
    print(f"  [{s['start']:6.1f}-{s['end']:6.1f}] {s['text']!r}")

# 变体聚类：按首字母/相似度粗略归组
from collections import Counter
texts = [s["text"] for s in en_items]
print()
print("=== 英文文本频次 ===")
for t, n in Counter(texts).most_common():
    print(f"  {n}x {t!r}")

# 时间分布：是否集中在片头（水印）还是全程（瓶身logo）
if en_items:
    ts = sorted(s["start"] for s in en_items)
    print(f"\n英文条目时间范围: {ts[0]:.1f}s ~ {ts[-1]:.1f}s（视频 87s）")
    first_half = sum(1 for t in ts if t < 43)
    print(f"前半段 {first_half} 条 / 后半段 {len(ts) - first_half} 条")
