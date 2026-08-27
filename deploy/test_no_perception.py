"""验证两个开关全关时管线仍能产出报告（粗筛模式）。

复用已缓存任务目录：临时清掉 transcript/subtitles/video_analysis/report，
用 enable_asr=False, enable_ocr=False 重跑。
"""
import asyncio
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, ".")
from agent.pipeline import AnalysisPipeline

SRC = Path("data/jobs/7380669569225985291")
TEST_ID = "7380669569225985291"  # 原目录直接跑（缓存会跳过下载等）

# 备份后删除感知与分析产物
backup = {}
for name in ("transcript.json", "subtitles.json", "video_analysis.json", "report.md"):
    p = SRC / name
    if p.exists():
        backup[name] = p.read_text(encoding="utf-8")
        p.unlink()
print("已清缓存:", list(backup))


async def main():
    pipeline = AnalysisPipeline(enable_asr=False, enable_ocr=False)
    result = await pipeline.run("https://www.douyin.com/video/" + TEST_ID)
    print("步骤:", json.dumps(result["steps"], ensure_ascii=False, indent=2))

    # 检查报告
    rp = SRC / "report.md"
    assert rp.exists(), "报告未生成！"
    content = rp.read_text(encoding="utf-8")
    print(f"\n报告已生成: {len(content)} 字")
    print("包含评论分析:", "评论" in content)
    print("包含用户需求:", "用户需求" in content)

    # 恢复原产物（避免污染全量分析结果）
    for name, text in backup.items():
        (SRC / name).write_text(text, encoding="utf-8")
    print("\n原产物已恢复")


asyncio.run(main())
