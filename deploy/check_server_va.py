import json

for vid in ("7380669569225985291", "7627045153513493499"):
    try:
        base = f"/www/wwwroot/videojiexi/data/jobs/{vid}"
        va = json.load(open(f"{base}/video_analysis.json"))
        d = json.load(open(f"{base}/detail.json"))
        print(f"===== {vid} =====")
        print("title:", (d.get("title") or "")[:30])
        print("duration:", d.get("duration"))
        print("VA keys:", sorted(va.keys()))
        st = va.get("structure", [])
        print(f"structure {len(st)}段:")
        for s in st:
            print(f"   [{s.get('s')}-{s.get('e')}] {s.get('seg')}: {(s.get('note') or '')[:30]}")
        print("hook:", json.dumps(va.get("hook", {}), ensure_ascii=False)[:120])
        print("transcript:", len(va.get("transcript", [])), "段 | subtitle_track:", len(va.get("subtitle_track", [])), "条")
        import os
        for f in ("transcript.json", "subtitles.json", "ocr_detections.json"):
            print(f"  {f}: {'存在' if os.path.exists(f'{base}/{f}') else '缺失'}")
    except Exception as e:
        print(vid, "ERROR:", e)
