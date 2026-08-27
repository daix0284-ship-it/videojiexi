import json

t = json.load(open("data/jobs/7380669569225985291/transcript.json", encoding="utf-8"))
full = "".join(s["text"] for s in t)
print(f"段数: {len(t)}")
for w in ("洗面奶", "鞋面", "氨基酸", "皂基", "阿尼基", "造型"):
    print(f"{w}: {full.count(w)}")
print()
for seg in t[:6]:
    print(f'  [{seg["start"]}-{seg["end"]}] {seg["text"][:46]}')
