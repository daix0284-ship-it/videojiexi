"""Video OCR Orchestrator - 烧录字幕提取（PaddleOCR 系 ONNX 引擎）。

设计原则（剪映哲学 + 用户指导）：
- 语音是口播的真值（ASR 负责，不碰 OCR）；
- OCR 只负责"创作者烧录的文字"（底部字幕 + 中央/顶部大字报）；
- 衣服装饰、商品包装、背景环境文字全部过滤 —— 对字幕情报是画蛇添足。

Pipeline（自研编排，感知引擎复用 PP-OCRv6 ONNX）：

  密集抽帧(2fps) → 全图 OCR（帧级检测）
        ↓
  字幕区域启发式（烧录字幕特征：横向 + 位置稳定 + 持续出现）
        ↓
  Text Tracking（跨帧编辑距离合并 OCR 变体 → Subtitle Event）
        ↓
  ASR 对齐（时间重叠+文本相近=烧录字幕；纯英文无重叠=环境装饰→丢弃）

TODO(后续优化)：
- ASR 引导抽帧（只在口播时间轴附近密集 OCR，降低成本）
- WhisperX 词级时间戳
- 场景/镜头检测（PySceneDetect）驱动关键帧采样
"""
from __future__ import annotations

import asyncio
import difflib
import logging
import re
from functools import lru_cache
from pathlib import Path

from config import get_settings
from skill.video.ffmpeg import FFmpegError, _run, exe

logger = logging.getLogger("ocr")

# ---- 启发式参数 ----
_MIN_CONF = 0.55          # 识别置信度门槛
_TRACK_GAP = 1.2          # 事件间允许的漏检间隙（秒）
_TRACK_SIM = 0.55         # 变体合并的文本相似度阈值
_STABLE_Y = 0.09          # 同一事件内 y 中心允许漂移（帧高比例）
_MIN_EVENTS_FRAMES = 2    # 事件至少出现的帧数（单帧=噪声）
_ASRCHECK_ASCII = True    # 纯英文且无 ASR 重叠 → 丢弃（衣服/包装装饰）


class OCRError(RuntimeError):
    pass


@lru_cache
def _ocr():
    import logging as _lg

    _lg.getLogger("rapidocr").setLevel(_lg.WARNING)
    from rapidocr import RapidOCR  # PP-OCRv6 det/rec ONNX

    logger.info("初始化 RapidOCR (PP-OCRv6)")
    return RapidOCR()


def _cn_ratio(text: str) -> float:
    cn = len(re.findall(r"[\u4e00-\u9fa5]", text))
    return cn / max(len(text), 1)


def _norm(text: str) -> str:
    return re.sub(r"[\s，。？！、,.?!~～·…：:；;\"\"''\"'-]+", "", text)


def _sim(a: str, b: str) -> float:
    a, b = _norm(a), _norm(b)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, a, b).ratio()


def _box_geo(box) -> tuple[float, float, float, float]:
    """四点 box → (中心x, 中心y, 宽, 高)。坐标统一转 float（numpy → JSON 兼容）。"""
    xs = [float(p[0]) for p in box]
    ys = [float(p[1]) for p in box]
    return (sum(xs) / 4, sum(ys) / 4, max(xs) - min(xs), max(ys) - min(ys))


async def _dense_frames(video_path: Path, out_dir: Path, fps: float) -> list[Path]:
    """按 fps 密集抽帧（幂等：已有帧则复用）。"""
    if out_dir.exists() and any(out_dir.glob("d_*.jpg")):
        return sorted(out_dir.glob("d_*.jpg"))
    out_dir.mkdir(parents=True, exist_ok=True)
    try:
        await _run(
            [
                exe("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y",
                "-i", str(video_path),
                "-vf", f"fps={fps},scale=768:-2",
                "-q:v", "4",
                str(out_dir / "d_%05d.jpg"),
            ]
        )
    except FFmpegError as e:
        raise OCRError(f"密集抽帧失败: {e}") from e
    return sorted(out_dir.glob("d_*.jpg"))


# ---------- 阶段1：帧级全图 OCR ----------

def _detect_all(frames: list[Path], fps: float) -> list[dict]:
    """逐帧识别 → [(ts, text, box, conf, geo)]（geo=中心x,中心y,w,h）。"""
    ocr = _ocr()
    dets: list[dict] = []
    for i, f in enumerate(frames):
        ts = i / fps
        result = ocr(str(f))
        txts = getattr(result, "txts", None)
        boxes = getattr(result, "boxes", None)
        scores = getattr(result, "scores", None)
        if txts is None or boxes is None or scores is None:
            continue
        for text, box, conf in zip(txts, boxes, scores):
            text = (text or "").strip()
            if not text or float(conf) < _MIN_CONF:
                continue
            cx, cy, w, h = _box_geo(box)
            dets.append({
                "ts": float(ts), "text": text, "conf": float(conf),
                "cx": float(cx), "cy": float(cy), "w": float(w), "h": float(h),
            })
    return dets


# ---------- 阶段2+3：字幕启发式 + Text Tracking ----------

def _is_horizontal(det: dict) -> bool:
    """横向排列（烧录字幕/大字报特征；衣服弧形字、竖排字排除）。"""
    return det["w"] > det["h"] * 1.1


def _track_subtitles(dets: list[dict], fps: float) -> list[dict]:
    """帧级检测 → Subtitle Events。

    合并条件（时间相邻 + 文本相似 + y 位置稳定）：
    烧录字幕帧间不动（后期叠加），衣服字随人体晃 → y 漂移大而无法
    连续合并，且文本被逐帧误读成 60+ 变体、彼此相似度低。
    """
    events: list[dict] = []
    for det in dets:
        if not _is_horizontal(det):
            continue
        placed = False
        for ev in reversed(events[-8:]):  # 只看最近几个事件
            if det["ts"] - ev["end"] > _TRACK_GAP / fps * 1.5 + 0.6:
                continue
            # y 位置稳定（烧录字幕帧间不动；衣服字随人体晃动被此条件打散）
            y_tolerance = max(_STABLE_Y * ev["cy_med"], 60)
            if abs(det["cy"] - ev["cy_med"]) > y_tolerance:
                continue
            if _sim(det["text"], ev["texts"][0][0]) >= _TRACK_SIM:
                ev["texts"].append((det["text"], det["conf"], det["ts"]))
                ev["end"] = max(ev["end"], det["ts"])
                # y 中心滑动更新（跟随字幕带缓慢漂移，如逐行上移）
                ev["cy_med"] = 0.7 * ev["cy_med"] + 0.3 * det["cy"]
                placed = True
                break
        if not placed:
            events.append({
                "start": det["ts"], "end": det["ts"],
                "texts": [(det["text"], det["conf"], det["ts"])],
                "cy_med": det["cy"],
            })
    # 事件级输出：文本取置信度加权最高频变体；过滤单帧噪声
    out: list[dict] = []
    for ev in events:
        if len(ev["texts"]) < _MIN_EVENTS_FRAMES:
            continue
        best = max(ev["texts"], key=lambda t: t[1] * min(len(t[0]), 12))
        out.append({
            "start": round(ev["start"], 1),
            "end": round(max(ev["end"], ev["start"] + 1.0 / fps), 1),
            "text": best[0],
            "frames": len(ev["texts"]),
        })
    return out


# ---------- 阶段4：ASR 对齐过滤 ----------

def refine_with_transcript(
    subtitles: list[dict], transcript: list[dict] | None
) -> list[dict]:
    """ASR 是烧录字幕的真值（音画同源）。

    - 时间重叠 + 文本相近 → source=burned_subtitle（高可信烧录字幕）
    - 时间重叠但文本独立（中文）→ source=screen_text（大字报/强调字）
    - 纯英文/数字且无 ASR 重叠 → 环境装饰（衣服/包装）→ 丢弃
    - 中文且无重叠（可能 BGM 段字幕）→ 保留为 screen_text
    """
    if not transcript:
        return subtitles
    asr_segs = [(t.get("start", 0), t.get("end", 0), t.get("text", "")) for t in transcript]
    kept: list[dict] = []
    dropped = 0
    for ev in subtitles:
        # 找时间重叠最大的 ASR 段
        best_overlap, best_text = 0.0, ""
        for s, e, text in asr_segs:
            ov = min(ev["end"], e) - max(ev["start"], s)
            if ov > best_overlap:
                best_overlap, best_text = ov, text
        text = ev["text"]
        if best_overlap > 0.2:
            if _sim(text, best_text) >= 0.4:
                ev["source"] = "burned_subtitle"
            elif _cn_ratio(text) > 0.3:
                ev["source"] = "screen_text"
            else:
                dropped += 1
                continue  # 重叠但纯英文且与口播无关 → 画面装饰
        else:
            if _cn_ratio(text) > 0.3:
                ev["source"] = "screen_text"  # 无口播段的中文（BGM段字幕）
            elif _ASRCHECK_ASCII:
                dropped += 1
                continue  # 纯英文 + 无重叠 → 衣服/包装装饰
        kept.append(ev)
    if dropped:
        logger.info("ASR 对齐过滤: 丢弃 %d 条环境装饰文字", dropped)
    return kept


# ---------- 主入口 ----------

async def extract_subtitle_track(
    video_path: Path, work_dir: Path, fps: float | None = None
) -> tuple[list[dict], list[dict]]:
    """视频 → (候选字幕事件, 帧级原始检测)。

    候选字幕 = 启发式过滤+tracking 的结果（未经 ASR 对齐）；
    原始检测返回给调用方做词表/缓存。最终字幕轨由
    refine_with_transcript() 在 ASR 完成后产出。
    """
    s = get_settings()
    fps = fps or s.ocr_fps
    frames = await _dense_frames(video_path, work_dir / "ocr_frames", fps)
    logger.info("密集抽帧: %d 帧 @%.1ffps", len(frames), fps)

    dets = await asyncio.to_thread(_detect_all, frames, fps)
    logger.info("帧级检测: %d 条文本", len(dets))

    subs = _track_subtitles(dets, fps)
    logger.info("Text Tracking: %d 个候选字幕事件", len(subs))
    return subs, dets
