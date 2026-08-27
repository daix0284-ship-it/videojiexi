"""hy3 视觉第五轮：OpenAI 格式 + hunyuan 原生字段名（腾讯官方 ChatCompletions 用 ImageUrl 对象）。"""
import base64
from pathlib import Path

import httpx

KEY = "eyJhbGciOiJSUzI1NiIsImtpZCI6IjlkMWRjMzFlLWI0ZDAtNDQ4Yi1hNzZmLWIwY2M2M2Q4MTQ5OCJ9.eyJhdWQiOiJjc2dvMmNoYXQtZDdnZTU1MzR6MzBlNTNhNzkiLCJleHAiOjI1MzQwMjMwMDc5OSwiaWF0IjoxNzgzNDEzNTk2LCJhdF9oYXNoIjoiNXJZS19YNTlSUUdSWE9Bdkd3U1U2QSIsInByb2plY3RfaWQiOiJjc2dvMmNoYXQtZDdnZTU1MzR6MzBlNTNhNzkiLCJtZXRhIjp7InBsYXRmb3JtIjoiQXBpS2V5In0sImFkbWluaXN0cmF0b3JfaWQiOiIyMDc0NDEyNjAyNzgwMDM3MTIxIiwidXNlcl90eXBlIjoiIiwiY2xpZW50X3R5cGUiOiJjbGllbnRfc2VydmVyIiwiaXNfc3lzdGVtX2FkbWluIjp0cnVlfQ.AKRK1FZui28M6IXNFlQKoIh5iKIQf5OBo8_terF8LTZZ1zCTmKA0XnkF9sPhxSG_Q2ZL0phmCwWlv7AcVPOeXnL_x5E8mXm2zYZCNLVa3xnHbyfAOlZlWdKWjrz94bist2-bkJqswjX1ep4xXVMT8bnQemItisMI6mi0Nsz1wutLGO-gCG67IIus2K6A3rQzqW6zw_LcV8OalWnXWtdfceP_9ArxcqcVQGAXI_YHKAVqxE6XRoGHPF3ZP8p2wMYsAYKrzgUmfz1w0yL4qxpnmqLcLWWSnokcNckFDEWkZ6xSYiZOcB59Spy7ZTLrjjAIwOr9hpcm5z38xxRMs-cRMw"
BASE = "https://csgo2chat-d7ge5534z30e53a79.api.tcloudbasegateway.com/v1/ai/cloudbase"
s = httpx.Client(timeout=120, headers={"Authorization": f"Bearer {KEY}"})

frames = sorted(Path("data/jobs/7380669569225985291/frames").glob("frame_*.jpg"))
b64 = base64.b64encode(frames[3].read_bytes()).decode()


def chat(messages, **kw):
    r = s.post(BASE + "/chat/completions", json={"model": "hy3", "messages": messages, "max_tokens": 300, **kw})
    try:
        d = r.json()
    except Exception:
        return f"<{r.status_code} {r.text[:80]}>"
    if "choices" not in d:
        return f"<{r.status_code}: {str(d)[:100]}>"
    return (d["choices"][0]["message"].get("content") or "")[:80]


# I. 腾讯原生格式：content 数组里 {"type":"image_url","image_url":{"url":...}}（官方 SDK 同款）已试过失败
#    试 content 数组里 type=image_url + url 直接挂在块上
print("I 块级url:", chat([{"role": "user", "content": [
    {"type": "image_url", "url": f"data:image/jpeg;base64,{b64}"},
    {"type": "text", "text": "图里有什么？一句话"},
]}]))

# J. 图片放多模数组成员但 model 试 hunyuan-vision 别名
r = s.post(BASE + "/chat/completions", json={
    "model": "hunyuan-vision", "max_tokens": 300,
    "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
        {"type": "text", "text": "图里有什么？一句话"},
    ]}],
})
try:
    d = r.json()
    out = (d["choices"][0]["message"].get("content") or "")[:80] if "choices" in d else str(d)[:100]
except Exception:
    out = r.text[:100]
print("J hunyuan-vision:", r.status_code, out)
