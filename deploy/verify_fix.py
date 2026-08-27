import json

va = json.load(open("/www/wwwroot/videojiexi/data/jobs/7380669569225985291/video_analysis.json"))
print("=== structure 时间轴 ===")
for s in va.get("structure", []):
    print(f"  [{s.get('s')}-{s.get('e')}] {s.get('seg')}: {(s.get('note') or '')[:36]}")
tr = va.get("transcript", [])
sb = va.get("subtitle_track", [])
print(f"transcript: {len(tr)} 段 | subtitle_track: {len(sb)} 条")
if tr:
    print("转录首段:", tr[0]["text"][:40])
rep = open("/www/wwwroot/videojiexi/data/jobs/7380669569225985291/report.md", encoding="utf-8").read()
print("报告长度:", len(rep))
