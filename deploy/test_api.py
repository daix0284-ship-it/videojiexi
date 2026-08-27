"""API + 前端联调测试（使用已分析的缓存视频，应秒级完成）。"""
import time

import httpx

BASE = "http://127.0.0.1:8000"
VID = "7380669569225985291"

with httpx.Client(timeout=60) as c:
    # 1. 首页 HTML
    r = c.get(BASE + "/")
    assert r.status_code == 200 and "小书鸿专属视频分析网站" in r.text, "首页异常"
    print(f"[1] 首页 OK ({len(r.text)} 字符)")

    # 2. 提交分析（缓存命中应很快完成）
    r = c.post(BASE + "/analyze", json={"url": f"https://www.douyin.com/video/{VID}"})
    assert r.status_code == 200, r.text
    task_id = r.json()["task_id"]
    print(f"[2] 提交 OK task_id={task_id}")

    # 3. 轮询任务状态
    for i in range(60):
        r = c.get(f"{BASE}/tasks/{task_id}")
        rec = r.json()
        if rec["status"] == "completed":
            print(f"[3] 任务完成 video_id={rec['video_id']} steps={rec['steps']}")
            break
        if rec["status"] == "failed":
            raise SystemExit(f"[3] 任务失败: {rec['error']}")
        time.sleep(1)
    else:
        raise SystemExit("[3] 超时")

    # 4. 数据端点
    r = c.get(f"{BASE}/jobs/{VID}/data")
    d = r.json()
    assert r.status_code == 200 and d["detail"] and d["report_html"], "数据端点异常"
    assert d.get("transcript") and d.get("subtitles"), "transcript/subtitles 缺失"
    print(f"[4] 数据端点 OK: transcript={len(d['transcript'])}段 subtitles={len(d['subtitles'])}段 "
          f"report_html={bool(d['report_html'])} has_video={d['has_video']}")

    # 5. 视频文件
    r = c.get(f"{BASE}/jobs/{VID}/video")
    ct = r.headers.get("content-type", "")
    assert r.status_code == 200 and "video" in ct, f"视频端点异常 {r.status_code} {ct}"
    print(f"[5] 视频端点 OK ({ct}, {len(r.content)//1024} KB)")

    # 6. 任务列表
    r = c.get(BASE + "/jobs")
    jobs = r.json()
    job = next((j for j in jobs if j["video_id"] == VID), None)
    assert job and job.get("title") and job.get("has_report"), f"列表异常: {job}"
    print(f"[6] 任务列表 OK: {len(jobs)} 条, 标题={job['title'][:20]}, 赞={job['likes']}")

print("\n全部通过 ✓  浏览器打开 http://127.0.0.1:8000 查看前端")
