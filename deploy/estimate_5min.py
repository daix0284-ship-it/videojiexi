"""管线耗时模型：用实测数据推算 5 分钟（300s）视频的各阶段耗时。

实测基准（87s 洗面奶视频，本机 CPU）：
- OCR 感知：174 帧（2fps×87s）→ 447 条检测 → 约 150s
- ASR：87s 音频 → 约 130s（whisper small int8, 含模型加载）
- 数据采集：详情+200评论+回复线程+下载 ≈ 90s
- GLM 视觉分析：岚风 ox-alpha ≈ 110s（含重试）
- GLM 文本三连：评论分类+洞察+报告 ≈ 170s（含429重试）
"""
from __future__ import annotations

BASE = {
    "数据采集(详情/评论/下载)": 90,
    "OCR 感知(全图识别+tracking)": 150,
    "ASR 转写(whisper small int8)": 130,
    "GLM 视觉分析(ox-alpha)": 110,
    "GLM 文本三连(分类/洞察/报告)": 170,
}
TOTAL_87 = sum(BASE.values())
print(f"87s 视频实测合计: {TOTAL_87}s ≈ {TOTAL_87/60:.1f} 分钟\n")

print("=" * 78)
print(f"{'阶段':<28}{'87s视频':>10}{'300s视频':>10}{'缩放依据':<24}")
print("=" * 78)

# 各阶段随视频时长的缩放特性
scaling = [
    ("数据采集(详情/评论/下载)", "linear", "视频更长/评论更多"),
    ("OCR 感知(全图识别+tracking)", "linear", "帧数∝时长"),
    ("ASR 转写(whisper small int8)", "linear", "音频长度∝时长"),
    ("GLM 视觉分析(ox-alpha)", "fixed+", "16帧封顶,上下文微增"),
    ("GLM 文本三连(分类/洞察/报告)", "sublinear", "评论量瓶颈非时长"),
]

factor = 300 / 87
rows = []
for name, mode, note in scaling:
    base = BASE[name]
    if mode == "linear":
        est = base * factor
    elif mode == "fixed+":
        est = base * 1.15  # 16帧不变，转录上下文变长少许
    else:  # sublinear
        est = base * 1.4  # 5分钟视频通常评论更多，批次数增加
    rows.append((name, base, est, note))
    print(f"{name:<26}{base:>8.0f}s{est:>9.0f}s   {note}")

total = sum(r[2] for r in rows)
print("=" * 78)
print(f"{'合计':<26}{TOTAL_87:>8.0f}s{total:>9.0f}s")
print(f"\n300s 视频预计: {total:.0f}s ≈ {total/60:.1f} 分钟（串行管线，含各类重试余量）")

# 分档输出
print("\n--- 分场景参考 ---")
print(f"乐观（无429限流/缓存命中部分步骤）: ~{(total-120)/60:.0f} 分钟")
print(f"悲观（GLM 429重试频繁）          : ~{(total+300)/60:.0f} 分钟")
print(f"\n服务器 2核4G vs 本机: OCR/ASR 的 CPU 密集部分约慢 1.5~2 倍")
print(f"服务器预计: {total*1.6/60:.0f} ~ {total*1.9/60:.0f} 分钟")
