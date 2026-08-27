"""验证 funasr + SenseVoiceSmall 转写（含耗时对比）。"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, ".")
from skill.video.asr import transcribe

video = Path("data/jobs/7380669569225985291/video.mp4")

t0 = time.time()
result = asyncio.run(transcribe(video))
elapsed = time.time() - t0

print(f"转写耗时: {elapsed:.1f}s（音频 87s，RTF={elapsed/87:.2f}）")
print(f"段数: {len(result)}")
full = "".join(s["text"] for s in result)
print(f"总字数: {len(full)}")
for w in ("洗面奶", "鞋面", "氨基酸", "皂基"):
    print(f"  {w}: {full.count(w)}")
print()
for seg in result[:3]:
    print(f"  [{seg['start']}-{seg['end']}] {seg['text'][:60]}")
