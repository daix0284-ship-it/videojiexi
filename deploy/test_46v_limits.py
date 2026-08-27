"""带重试探测 glm-4.6v-flash 限制（免费模型限流严重，需多次重试）。"""
import base64
import time
from pathlib import Path

import httpx

KEY = "a0cef96889c646f0a341da7e8f0f1a53.AVZss6QAwrolcRTc"
frames = sorted(Path("data/jobs/7380669569225985291/frames").glob("frame_*.jpg"))
session = httpx.Client(timeout=300, headers={"Authorization": f"Bearer {KEY}"})


def call_with_retry(content: list, max_tokens: int, retries: int = 8) -> tuple[int, str]:
    for attempt in range(retries):
        r = session.post(
            "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            json={
                "model": "glm-4.6v-flash",
                "messages": [{"role": "user", "content": content}],
                "max_tokens": max_tokens,
            },
        )
        if r.status_code == 200:
            return 200, r.json()["choices"][0]["message"].get("content", "")[:80]
        if r.status_code == 429:
            time.sleep(15)
            continue
        return r.status_code, r.json().get("error", {}).get("message", "")[:60]
    return 429, "重试耗尽"


def make_content(n: int, text: str = "用一句话描述这些帧") -> list:
    content = []
    for f in frames[:n]:
        b64 = base64.b64encode(f.read_bytes()).decode()
        content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    content.append({"type": "text", "text": text})
    return content


print("=== 图片数量上限（16→8）===")
for n in (16, 8):
    code, msg = call_with_retry(make_content(n), 200)
    print(f"{n} 张: {code} {msg}")
    time.sleep(5)

print("=== max_tokens 上限 ===")
code, msg = call_with_retry(make_content(1), 8192)
print(f"8192: {code} {msg}")
