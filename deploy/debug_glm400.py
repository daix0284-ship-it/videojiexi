"""复现视觉分析请求，看 GLM 400 的具体错误信息。"""
import asyncio
import base64
import json
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import get_settings
from skill.video.glm import VIDEO_ANALYSIS_PROMPT

s = get_settings()

frames = sorted(Path("data/jobs/7380669569225985291/frames").glob("frame_*.jpg"))
print(f"帧数: {len(frames)}")
detail = json.loads(Path("data/jobs/7380669569225985291/detail.json").read_text(encoding="utf-8"))

prompt = VIDEO_ANALYSIS_PROMPT.format(
    interval=s.frame_interval,
    duration=detail.get("duration") or 0.0,
    title=detail.get("title", ""),
    author=detail.get("author_name", ""),
    likes=detail["stats"]["likes"], comments=detail["stats"]["comments"],
    shares=detail["stats"]["shares"], favorites=detail["stats"]["favorites"],
)

content = []
for f in frames:
    b64 = base64.b64encode(f.read_bytes()).decode()
    content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
content.append({"type": "text", "text": prompt})

r = httpx.post(
    f"{s.zhipu_base_url}/chat/completions",
    headers={"Authorization": f"Bearer {s.zhipu_api_key}"},
    json={
        "model": s.glm_vision_model,
        "messages": [{"role": "user", "content": content}],
        "temperature": 0.3,
        "max_tokens": 1024,
    },
    timeout=300,
)
print("status:", r.status_code)
try:
    print("回复前200字:", r.json()["choices"][0]["message"]["content"][:200])
except Exception:
    print("错误详情:", json.dumps(r.json(), ensure_ascii=False)[:600])
