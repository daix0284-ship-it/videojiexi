import json
import re

ca = json.load(open("data/jobs/7380669569225985291/comment_analysis.json", encoding="utf-8"))
agg = ca.get("aggregate", {})
print("评论总数:", agg.get("total"), "| 主题数:", len(agg.get("topics", [])))
for t in agg.get("topics", [])[:5]:
    print(f"  {t['topic']}: {t['count']} ({t['ratio']*100:.1f}%)")
ins = ca.get("insights", {})
print()
print("洞察键:", list(ins.keys()))
needs = ins.get("top_needs", [])
print("需求条数:", len(needs))
for n in needs[:3]:
    if isinstance(n, dict):
        print("  -", (n.get("need") or "")[:40], "| 证据:", (n.get("evidence") or "")[:30])
    else:
        print("  -", str(n)[:50])

rep = open("data/jobs/7380669569225985291/report.md", encoding="utf-8").read()
print()
print("报告长度:", len(rep), "字")
h2 = re.findall(r"^## (.+)$", rep, re.M)
print("报告章节:", len(h2), "个 |", ", ".join(h2[:6]))
