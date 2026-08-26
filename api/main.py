"""FastAPI 入口：静态前端 + 后台分析任务 + 数据查询。

- POST /analyze 提交后立即返回 task_id，管线在后台跑（全流程 3-6 分钟）
- 前端轮询 GET /tasks/{task_id} 展示逐步进度
- GET /jobs/{video_id}/data 一次性返回分析页所需全部数据
- GET / 提供内嵌单页前端（web/index.html，无构建依赖）
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path

import markdown
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agent.pipeline import AnalysisPipeline
from config import get_settings

app = FastAPI(title="小书鸿专属视频分析网站", version="0.2.0")

WEB_DIR = Path(__file__).resolve().parents[1] / "web"
app.mount("/static", StaticFiles(directory=WEB_DIR / "static"), name="static")

# 内存任务注册表（服务重启即失；任务产物在 data/jobs/ 持久化，可从 /jobs 恢复）
_tasks: dict[str, dict] = {}
# 串行执行信号量：2核服务器上并发跑多个管线会 CPU 打满/内存翻倍，
# 排队执行（提交立即返回，前端轮询看到的是排队中）
_pipeline_sem = asyncio.Semaphore(1)


class AnalyzeRequest(BaseModel):
    url: str
    force_analysis: bool = False
    # 感知模块开关（前端勾选框；关闭则跳过对应本地 CPU 步骤）
    enable_asr: bool = True
    enable_ocr: bool = True


async def _run_task(task_id: str, req: AnalyzeRequest) -> None:
    rec = _tasks[task_id]

    def on_step(name: str, status: str) -> None:
        rec["steps"][name] = status

    pipeline = AnalysisPipeline(
        get_settings(), on_step=on_step,
        enable_asr=req.enable_asr, enable_ocr=req.enable_ocr,
    )
    try:
        async with _pipeline_sem:
            rec.update(status="running")
            result = await pipeline.run(req.url, force_analysis=req.force_analysis)
        rec.update(status="completed", video_id=result["video_id"], steps=result["steps"])
    except Exception as e:
        rec.update(status="failed", error=f"{type(e).__name__}: {e}")


@app.post("/analyze")
async def analyze(req: AnalyzeRequest) -> dict:
    """提交抖音视频链接，立即返回 task_id；用 GET /tasks/{task_id} 轮询进度。"""
    # 同一 URL 已在排队或运行则直接复用，避免并发写同一任务目录
    for rec in _tasks.values():
        if rec["url"] == req.url and rec["status"] in ("queued", "running"):
            return {"task_id": rec["task_id"]}
    task_id = uuid.uuid4().hex[:12]
    _tasks[task_id] = {
        "task_id": task_id,
        "url": req.url,
        "status": "queued",
        "video_id": None,
        "steps": {},
        "error": None,
        "started_at": time.time(),
    }
    asyncio.create_task(_run_task(task_id, req))
    return {"task_id": task_id}


@app.get("/tasks/{task_id}")
async def task_status(task_id: str) -> dict:
    rec = _tasks.get(task_id)
    if not rec:
        raise HTTPException(status_code=404, detail="任务不存在（或服务已重启）")
    return rec


@app.get("/jobs")
async def list_jobs() -> list[dict]:
    """历史任务列表（按任务目录修改时间倒序）。"""
    jobs_dir = get_settings().jobs_dir
    if not jobs_dir.exists():
        return []
    jobs = []
    for job_dir in sorted(
        (p for p in jobs_dir.iterdir() if p.is_dir()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    ):
        rec: dict = {"video_id": job_dir.name}
        detail_path = job_dir / "detail.json"
        if detail_path.exists():
            try:
                d = json.loads(detail_path.read_text(encoding="utf-8"))
                rec.update(
                    title=d.get("title"),
                    author=d.get("author_name"),
                    likes=(d.get("stats") or {}).get("likes"),
                )
            except Exception:
                pass
        rec["has_report"] = (job_dir / "report.md").exists()
        rec["steps"] = {
            f.name.rsplit(".", 1)[0]: True for f in job_dir.glob("*.json")
        }
        rec["steps"]["video"] = (job_dir / "video.mp4").exists()
        jobs.append(rec)
    return jobs


@app.get("/jobs/{video_id}/data")
async def job_data(video_id: str) -> dict:
    """分析页所需全部数据（详情/视觉分析/评论分析/报告HTML）。"""
    job_dir = get_settings().jobs_dir / video_id
    if not job_dir.is_dir():
        raise HTTPException(status_code=404, detail="任务不存在")

    def load_json(name: str):
        p = job_dir / name
        return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

    report_path = job_dir / "report.md"
    report_html = None
    if report_path.exists():
        report_html = markdown.markdown(
            report_path.read_text(encoding="utf-8"),
            extensions=["tables", "fenced_code"],
        )
    return {
        "video_id": video_id,
        "detail": load_json("detail.json"),
        "video_analysis": load_json("video_analysis.json"),
        "comment_analysis": load_json("comment_analysis.json"),
        "transcript": load_json("transcript.json"),
        "subtitles": load_json("subtitles.json"),
        "report_html": report_html,
        "has_video": (job_dir / "video.mp4").exists(),
    }


@app.get("/jobs/{video_id}/video")
async def job_video(video_id: str) -> FileResponse:
    p = get_settings().jobs_dir / video_id / "video.mp4"
    if not p.exists():
        raise HTTPException(status_code=404, detail="视频未下载")
    return FileResponse(p, media_type="video/mp4", filename=f"{video_id}.mp4")


@app.get("/jobs/{video_id}/report")
async def get_report(video_id: str) -> dict:
    """报告 Markdown 原文（CLI / 调试用）。"""
    report_path = get_settings().jobs_dir / video_id / "report.md"
    if not report_path.exists():
        raise HTTPException(status_code=404, detail="报告尚未生成")
    return {"video_id": video_id, "report": report_path.read_text(encoding="utf-8")}


@app.get("/", response_class=HTMLResponse)
async def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")
