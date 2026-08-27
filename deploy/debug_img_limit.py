"""二分测试 glm-4v-flash 单请求图片数量上限。"""
import base64
from pathlib import Path

import httpx

KEY = "a0cef96889c646f0a341da7e8f0f1a53.AVZss6QAwrolcRTc"
frames = sorted(Path("data/jobs/7380669569225985291/frames").glob("frame_*.jpg"))


def make_content(n: int) -> list:
    content = []
    for f in frames[:n]:
        b64 = base64.b64encode(f.read_bytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    content.append({"type": "text", "text": "一句话描述这些帧"})
    return content


for n in (7, 6):
    r = httpx.post(
        "https://open.bigmodel.cn/api/paas/v4/chat/completions",
        headers={"Authorization": f"Bearer {KEY}"},
        json={
            "model": "glm-4v-flash",
            "messages": [{"role": "user", "content": make_content(n)}],
            "max_tokens": 100,
        },
        timeout=300,
    )
    if r.status_code == 200:
        print(f"{n} 张: OK")
        break
    print(f"{n} 张: {r.json().get('error', {}).get('message', '')[:40]}")
