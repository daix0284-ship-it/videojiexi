"""5700X vs 当前机器（Xeon E5-2690 8C16T）vs 2核服务器的管线耗时对比。

基准实测（本机 E5-2690，87s 视频）：
- OCR 感知: 150s（447 帧检测 + tracking，CPU 密集，吃多核）
- ASR SenseVoice: 31s（torch CPU 推理，吃多核）
- 数据采集: 90s（网络 IO 为主，几乎不随 CPU 变）
- GLM 视觉: 110s（岚风 API，与本地 CPU 无关）
- GLM 文本三连: 170s（智谱 API + 429 重试，与本地 CPU 无关）
"""
from __future__ import annotations

# 各环境 CPU 规格
MACHINES = {
    # (名称, 有效多核算力系数 vs 本机, 说明)
    "本机 E5-2690 (8C16T)": (1.0, "实测基准"),
    "Ryzen 5700X (8C16T)": (1.35, "Zen3 IPC 约高 35%，同频单核强"),
    "服务器 2核4G": (0.28, "核少且需与现有服务抢资源"),
}

# 87s 视频各阶段实测（本机）
STAGES_87 = {
    "数据采集(网络IO)": 90,
    "OCR 感知(CPU密集)": 150,
    "ASR SenseVoice(CPU)": 31,
    "GLM 视觉分析(API)": 110,
    "GLM 文本三连(API)": 170,
}

# 各阶段对 CPU 的敏感度
SENSITIVITY = {
    "数据采集(网络IO)": 0.1,   # 几乎不受 CPU 影响
    "OCR 感知(CPU密集)": 1.0,  # 完全随 CPU 算力缩放
    "ASR SenseVoice(CPU)": 0.9,
    "GLM 视觉分析(API)": 0.0,  # 纯网络等待
    "GLM 文本三连(API)": 0.0,
}

FACTOR_300 = 300 / 87  # 5 分钟视频缩放

print("=" * 86)
print(f"{'机器':<24}{'87s视频':>10}{'5分钟视频':>11}{'OCR+ASR占比':>12}")
print("=" * 86)
for name, (perf, note) in MACHINES.items():
    # CPU 敏感阶段的缩放：算力越强越快（耗时 ∝ 1/perf）
    total_87 = 0
    for stage, base in STAGES_87.items():
        scale = 1 - SENSITIVITY[stage] * (1 - 1 / perf)
        total_87 += base * scale
    total_300 = 0
    cpu_part = 0
    for stage, base in STAGES_87.items():
        scale = 1 - SENSITIVITY[stage] * (1 - 1 / perf)
        t = base * scale * FACTOR_300
        total_300 += t
        if SENSITIVITY[stage] >= 0.9:
            cpu_part += t
    print(f"{name:<24}{total_87/60:>9.1f}分{total_300/60:>10.1f}分{cpu_part/total_300*100:>11.0f}%")

print()
print("注：GLM API 部分不受机器影响（网络+限流重试主导），")
print("    因此总耗时的下限约 5.5 分钟（5分钟视频的 API 时间）。")
