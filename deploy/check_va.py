import json

va = json.load(open("data/jobs/7380669569225985291/video_analysis.json", encoding="utf-8"))
print("=== ox-alpha 视觉分析质量抽查 ===")
print("hook:", json.dumps(va.get("hook"), ensure_ascii=False)[:180])
print()
print("结构分段数:", len(va.get("structure", [])), "| 卖点数:", len(va.get("selling_points", [])))
for s in va.get("structure", [])[:4]:
    print(f"  [{s.get('s')}-{s.get('e')}] {s.get('seg')}: {(s.get('note') or '')[:36]}")
print()
print("口播要点数:", len(va.get("speech_summary", [])))
rep = open("data/jobs/7380669569225985291/report.md", encoding="utf-8").read()
print("报告长度:", len(rep), "字")
