"""验证词表过滤 + prompt 格式修正后的 ASR 纠错（对比两种组合）。"""
import asyncio
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, ".")
from skill.video.asr import transcribe

job = Path("data/jobs/7380669569225985291")
detail = json.loads((job / "detail.json").read_text(encoding="utf-8"))
subtitles = json.loads((job / "subtitles.json").read_text(encoding="utf-8"))
comments = json.loads((job / "comments.json").read_text(encoding="utf-8"))

# ==== 改进版词表：只留中文为主的词（杀掉 MIJATAS 类 OCR 垃圾） ====
def chinese_ratio(w: str) -> float:
    cn = len(re.findall(r"[\u4e00-\u9fa5]", w))
    return cn / max(len(w), 1)

sub_texts = [s.get("text", "") for s in subtitles if s.get("text")]
grams: Counter = Counter()
for c in comments[:100]:
    text = c.get("text", "")
    for n in (2, 3, 4):
        clean = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]+", "", text)
        grams.update(clean[i : i + n] for i in range(len(clean) - n + 1))
hot = [w for w, _ in grams.most_common(50) if re.search(r"[\u4e00-\u9fa5]", w)]
words = list(dict.fromkeys(sub_texts + hot))
words = [w for w in words if 2 <= len(w) <= 8 and chinese_ratio(w) >= 0.6][:20]
print("过滤后词表:", words)

prompt = "这是抖音视频的口播内容，涉及主题：" + (detail.get("title") or "") + "，关键词：" + "、".join(words) + "。"


async def run_case(name: str, use_hotwords: bool):
    kwargs = {"initial_prompt": prompt}
    if use_hotwords:
        kwargs["hotwords"] = " ".join(words[:10])
    result = await transcribe(job / "video.mp4", **kwargs)
    full = "".join(s["text"] for s in result)
    print(f"\n=== {name} ===")
    print(f"段数: {len(result)} | 洗面奶:{full.count('洗面奶')} 鞋面:{full.count('鞋面')} "
          f"氨基酸:{full.count('氨基酸')} 皂基:{full.count('皂基')}")
    for seg in result[:3]:
        print(f"  [{seg['start']}-{seg['end']}] {seg['text'][:50]}")
    return result


async def main():
    r1 = await run_case("A: 仅initial_prompt（句号结尾）", use_hotwords=False)
    r2 = await run_case("B: prompt+hotwords", use_hotwords=True)
    # 保留分段更好的一版
    better = r1 if len(r1) >= len(r2) else r2
    (job / "transcript.json").write_text(
        json.dumps(better, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n已保存更优版本（{len(better)} 段）到 transcript.json")


asyncio.run(main())
