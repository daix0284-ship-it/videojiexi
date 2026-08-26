"""MVP-1 固定管线（方案第 74 节的 10 步开发顺序）。

URL → 详情 → 评论(含回复) → 下载 → 抽帧 → GLM 视觉分析 → 评论分类
→ 评论洞察 → 融合 → 报告

设计要点：
- 每步产物落盘 data/jobs/{video_id}/，文件存在即跳过 → 幂等、断点续跑（方案第 46 节）
- 详情总是重新拉取：一次请求很轻，且互动数据本就随时间变化（方案第 39 节）
- GLM 未配置 API Key 时跳过 AI 步骤，数据采集步骤照常完成（便于先验证数据链路）
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from config import Settings, get_settings
from skill.douyin.client import DouyinAPIClient
from skill.douyin.comments import get_comment_threads
from skill.douyin.video import VideoDetail, download_video, get_video_detail
from skill.video import ffmpeg
from skill.video import ffmpeg
from skill.video.glm import analyze_video_frames

logger = logging.getLogger("pipeline")

# 每个任务的采集参数（MVP-1 固定值）
MAX_COMMENTS = 200
TOP_N_REPLIES = 20


def _save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_json(path: Path):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


class AnalysisPipeline:
    def __init__(
        self,
        settings: Settings | None = None,
        on_step=None,
        enable_asr: bool = True,
        enable_ocr: bool = True,
    ):
        """on_step(name, status)：每步完成后的进度回调（API 层用于任务轮询）。

        enable_asr/enable_ocr：感知模块开关（前端按需勾选）。
        关闭 ASR：跳过转写，视觉分析只有帧图（口播证据缺失）。
        关闭 OCR：跳过密集字幕轨（词表退化为标题+评论）。
        两者都不影响评论分析与报告生成——粗筛场景仍可出报告。
        """
        self.settings = settings or get_settings()
        self._on_step = on_step
        self.enable_asr = enable_asr
        self.enable_ocr = enable_ocr

    def _mark(self, steps: dict, name: str, status: str) -> None:
        steps[name] = status
        if self._on_step:
            try:
                self._on_step(name, status)
            except Exception:
                pass  # 进度回调失败不影响管线

    async def run(self, url: str, force_analysis: bool = False) -> dict:
        steps: dict[str, str] = {}

        async with DouyinAPIClient(self.settings.douyin_api_base) as douyin:
            # 1. 视频详情（总是拉取，刷新互动数据）
            d = await get_video_detail(douyin, url)
            video_id = d.video_id
            job_dir = self.settings.jobs_dir / video_id
            detail_path = job_dir / "detail.json"
            detail = _load_json(detail_path) or d.to_dict()
            # 用最新数据覆盖指标字段
            detail.update(d.to_dict())
            _save_json(detail_path, detail)
            self._mark(steps, "detail", "ok")
            logger.info("[%s] 详情: %s", video_id, detail.get("title", "")[:40])

            # 2. 评论（含回复线程，方案第 16 节）
            comments_path = job_dir / "comments.json"
            comments = _load_json(comments_path)
            if comments is None:
                threads = await get_comment_threads(
                    douyin, video_id,
                    max_comments=MAX_COMMENTS, top_n_replies=TOP_N_REPLIES,
                )
                comments = [c.to_dict() for c in threads]
                _save_json(comments_path, comments)
            self._mark(steps, "comments", f"ok({len(comments)})")

            # 3. 下载视频 + ffprobe 补全时长
            video_path = job_dir / "video.mp4"
            if not video_path.exists():
                await download_video(d, video_path)
                logger.info("[%s] 下载完成", video_id)
            if detail.get("duration") is None and video_path.exists():
                detail["duration"] = await ffmpeg.get_duration(video_path)
                _save_json(detail_path, detail)
            self._mark(steps, "download", "ok")

            # 4. 抽帧（自适应间隔：让 max_frames 帧均匀铺满全片，
            #    避免短视频配置下只覆盖开头几秒）
            frames_dir = job_dir / "frames"
            duration = detail.get("duration") or 0.0
            if duration > 0:
                interval = max(
                    self.settings.frame_interval,
                    duration / self.settings.max_frames,
                )
            else:
                interval = self.settings.frame_interval
            frames = await ffmpeg.extract_frames(
                video_path, frames_dir,
                interval=interval,
                max_frames=self.settings.max_frames,
            )
            self._mark(steps, "frames", f"ok({len(frames)})")

            # 4b. OCR 感知 + 字幕区域检测 + Text Tracking（先跑：
            #     候选字幕供 ASR 词表纠口音；最终过滤在 ASR 之后做）
            ocr_dets_path = job_dir / "ocr_detections.json"
            ocr_dets = _load_json(ocr_dets_path)
            candidates: list[dict] = []
            if not self.enable_ocr:
                self._mark(steps, "ocr", "off(用户关闭)")
                candidates = []
            elif ocr_dets is None:
                from skill.video.ocr import OCRError, extract_subtitle_track
                try:
                    candidates, ocr_dets = await extract_subtitle_track(video_path, job_dir)
                    # detections 只存轻量字段（原始帧级检测较贵，缓存避免重跑）
                    _save_json(ocr_dets_path, ocr_dets)
                    _save_json(job_dir / "subtitle_candidates.json", candidates)
                except OCRError as e:
                    logger.warning("[%s] 密集OCR失败，跳过: %s", video_id, e)
                    ocr_dets = []
                    _save_json(ocr_dets_path, ocr_dets)
            else:
                from skill.video.ocr import _track_subtitles
                candidates = _track_subtitles(ocr_dets, self.settings.ocr_fps)

            # 4c. ASR 口播转写（词表=候选字幕+评论；失败不阻塞）
            transcript_path = job_dir / "transcript.json"
            transcript = _load_json(transcript_path)
            if not self.enable_asr:
                self._mark(steps, "asr", "off(用户关闭)")
                transcript = []
            elif transcript is None:
                from skill.video.asr import ASRError, transcribe

                def _asr_context() -> tuple[str, str]:
                    """标题+候选字幕+评论 → (initial_prompt, hotwords)。"""
                    import re
                    from collections import Counter

                    grams: Counter = Counter()

                    def _add(text: str) -> None:
                        clean = re.sub(r"[^\u4e00-\u9fa5A-Za-z0-9]+", "", text)
                        for n in (2, 3, 4):
                            grams.update(clean[i : i + n] for i in range(len(clean) - n + 1))

                    for c in comments[:100]:
                        _add(c.get("text", ""))
                    for s in candidates:
                        _add(s.get("text", ""))

                    def _cn_ratio(w: str) -> float:
                        cn = len(re.findall(r"[\u4e00-\u9fa5]", w))
                        return cn / max(len(w), 1)

                    words = [
                        w for w, _ in grams.most_common(80)
                        if 2 <= len(w) <= 6 and _cn_ratio(w) >= 0.6
                    ][:20]
                    prompt = (
                        "这是抖音视频的口播内容，涉及主题："
                        + (detail.get("title") or "无")
                        + "，关键词：" + "、".join(words) + "。"
                    )
                    return prompt, ""  # hotwords 实测会降低分段粒度，弃用

                try:
                    prompt, hotwords = _asr_context()
                    transcript = await transcribe(
                        video_path, initial_prompt=prompt, hotwords=hotwords or None
                    )
                    _save_json(transcript_path, transcript)
                except ASRError as e:
                    logger.warning("[%s] ASR 失败，跳过: %s", video_id, e)
                    transcript = []
                    _save_json(transcript_path, transcript)
            self._mark(steps, "asr", f"ok({len(transcript)})")

            # 4d. ASR 对齐 → 最终字幕轨（纯英文环境装饰在此丢弃）
            subtitles_path = job_dir / "subtitles.json"
            subtitles = _load_json(subtitles_path)
            if not self.enable_ocr:
                subtitles = []
            elif subtitles is None:
                from skill.video.ocr import refine_with_transcript
                subtitles = refine_with_transcript(candidates, transcript)
                _save_json(subtitles_path, subtitles)
            self._mark(steps, "ocr", f"ok({len(subtitles)})")

        # ---- AI 步骤（未配置任何 Key 则跳过） ----
        if not (
            self.settings.lanfeng_api_key
            or self.settings.zhipu_api_key
            or self.settings.tencent_api_key
        ):
            for k in ("video_analysis", "comment_analysis", "report"):
                self._mark(steps, k, "skipped(无 LLM API Key)")
            logger.warning("[%s] 未配置 LLM API Key，跳过 AI 分析步骤", video_id)
            return {"video_id": video_id, "job_dir": str(job_dir), "steps": steps}

        # 视觉/文本分通道：模型名留空表示该任务不走此通道（回落下一通道）。
        # 文本优先级：腾讯 hy3（中文强）→ 岚风 → 智谱；
        # 视觉优先级：岚风 ox-alpha → 智谱（腾讯网关 hy3 无视觉能力）。
        s = self.settings
        if s.lanfeng_api_key and s.lanfeng_vision_model:
            vision_model, vision_client = s.lanfeng_vision_model, (
                s.lanfeng_api_key, s.lanfeng_base_url)
        else:
            vision_model, vision_client = s.glm_vision_model, (
                s.zhipu_api_key, s.zhipu_base_url)
        if s.tencent_api_key and s.tencent_text_model:
            text_model, text_client = s.tencent_text_model, (
                s.tencent_api_key, s.tencent_base_url)
        elif s.lanfeng_api_key and s.lanfeng_text_model:
            text_model, text_client = s.lanfeng_text_model, (
                s.lanfeng_api_key, s.lanfeng_base_url)
        else:
            text_model, text_client = s.glm_text_model, (
                s.zhipu_api_key, s.zhipu_base_url)

        from skill.video.glm import GLMClient
        async with GLMClient(*vision_client) as vglm, GLMClient(*text_client) as tglm:
            # 5. 视频结构化分析（帧 + 口播转录 + 字幕轨 → 视觉通道 LLM）
            va_path = job_dir / "video_analysis.json"
            video_analysis = _load_json(va_path)
            if video_analysis is None or force_analysis:
                video_analysis = await analyze_video_frames(
                    vglm, vision_model,
                    frames, interval, detail.get("duration") or 0.0, detail,
                    transcript=transcript, subtitles=subtitles,
                )
                # 完整文本证据并入分析结果（报告层直接可用）
                video_analysis["transcript"] = transcript
                video_analysis["subtitle_track"] = subtitles
                _save_json(va_path, video_analysis)
            self._mark(steps, "video_analysis", "ok")

            # 6. 评论分类 + 洞察
            ca_path = job_dir / "comment_analysis.json"
            comment_analysis = _load_json(ca_path)
            if comment_analysis is None or force_analysis:
                from skill.comments.classifier import (
                    aggregate, classify_comments, extract_insights,
                )
                classified = await classify_comments(
                    tglm, text_model,
                    comments, detail.get("title", ""),
                )
                comment_analysis = {
                    "aggregate": aggregate(classified),
                    "insights": await extract_insights(
                        tglm, text_model,
                        detail.get("title", ""), classified,
                    ),
                }
                _save_json(ca_path, comment_analysis)
            self._mark(steps, "comment_analysis", "ok")

            # 7. 融合生成报告（方案第 33 节：视频×评论 → 商业洞察）
            report_path = job_dir / "report.md"
            if not report_path.exists() or force_analysis:
                from skill.report.generator import generate_report
                report = await generate_report(
                    tglm, text_model,
                    detail, video_analysis, comment_analysis,
                )
                report_path.write_text(report, encoding="utf-8")
            self._mark(steps, "report", "ok")

        return {"video_id": video_id, "job_dir": str(job_dir), "steps": steps}


if __name__ == "__main__":
    # 本地手动跑单条: python -m agent.pipeline <抖音链接>
    import asyncio
    import sys

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if len(sys.argv) < 2:
        sys.exit("用法: python -m agent.pipeline <抖音视频链接/分享口令>")
    result = asyncio.run(AnalysisPipeline().run(sys.argv[1]))
    print(json.dumps(result, ensure_ascii=False, indent=2))
