"""FastAPI 入口：提交分析任务 + 查询任务状态。

MVP-1 同步执行（串行管线，单请求单视频）；并发队列 Phase 2 再上。
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from agent.pipeline import AnalysisPipeline
from config import get_settings

app = FastAPI(title="竞品视频情报分析", version="0.1.0")


class AnalyzeRequest(BaseModel):
    url: str
    force_analysis: bool = False


class AnalyzeResponse(BaseModel):
    video_id: str
    job_dir: str
    steps: dict


@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest) -> dict:
    """提交抖音视频链接，返回完整分析结果（MVP-1 同步执行，串行管线）。"""
    pipeline = AnalysisPipeline(get_settings())
    try:
        return await pipeline.run(req.url, force_analysis=req.force_analysis)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"分析失败: {e}") from e


@app.get("/jobs")
async def list_jobs() -> list[dict]:
    """列出全部任务及各步骤完成状态。"""
    jobs_dir = get_settings().jobs_dir
    if not jobs_dir.exists():
        return []
    jobs = []
    for job_dir in sorted(p for p in jobs_dir.iterdir() if p.is_dir()):
        jobs.append({
            "video_id": job_dir.name,
            "steps": {
                f.name if f.is_dir() else f.name.rsplit(".", 1)[0]: f.exists()
                for f in _job_artifacts(job_dir)
            },
        })
    return jobs


def _job_artifacts(job_dir: Path) -> list[Path]:
    names = [
        "detail.json", "comments.json", "video.mp4",
        "video_analysis.json", "comment_analysis.json", "report.md",
    ]
    return [job_dir / n for n in names] + [job_dir / "frames"]


@app.get("/jobs/{video_id}/report")
async def get_report(video_id: str) -> dict:
    """获取生成的报告内容。"""
    report_path = get_settings().jobs_dir / video_id / "report.md"
    if not report_path.exists():
        raise HTTPException(status_code=404, detail="报告尚未生成")
    return {"video_id": video_id, "report": report_path.read_text(encoding="utf-8")}
