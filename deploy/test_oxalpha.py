"""ox-alpha 二次探测：关思维链的方式 + 输出上限。"""
import base64
import json
from pathlib import Path

import httpx

BASE = "https://lanfengai.cn/v1"
KEY = "lfai_rhK4oH5NkHG2TsK-AZ_ikA3rOoeyLDJi-Bf2z4tzYgU"
s = httpx.Client(timeout=180, headers={"Authorization": f"Bearer {KEY}"})


def chat(payload):
    r = s.post(BASE + "/chat/completions", json={"model": "ox-alpha", **payload})
    d = r.json()
    if r.status_code != 200:
        return r.status_code, d.get("error", {}).get("message", str(d)[:80])
    msg = d["choices"][0]["message"]
    return 200, {
        "content": msg.get("content") or "",
        "reasoning": len(msg.get("reasoning_content") or ""),
        "finish": d["choices"][0].get("finish_reason"),
    }


# 1. thinking 参数（智谱风格）
code, out = chat({
    "messages": [{"role": "user", "content": '严格输出JSON：{"a":1}'}],
    "max_tokens": 200,
    "thinking": {"type": "disabled"},
})
print("[1] thinking:disabled →", code, out if isinstance(out, str) else
      f"content={out['content'][:50]} reasoning={out['reasoning']}字 finish={out['finish']}")

# 2. 大 max_tokens 看 JSON 能不能出全
code, out = chat({
    "messages": [{"role": "user", "content": '严格输出JSON不要其他文字：{"hook_type": "问题|冲突|结果展示", "reason": "分析这个洗面奶测评视频开头3秒"}'}],
    "max_tokens": 4000,
})
print("[2] max_tokens=4000 →", code, out if isinstance(out, str) else
      f"content={len(out['content'])}字 reasoning={out['reasoning']}字 finish={out['finish']}")
if isinstance(out, dict) and out["content"]:
    print("    content 前80字:", out["content"][:80])

# 3. 16图 + 大输出 + 关思维链的组合（贴近真实管线）
frames = sorted(Path("data/jobs/7380669569225985291/frames").glob("frame_*.jpg"))
content = []
for f in frames:
    b = base64.b64encode(f.read_bytes()).decode()
    content.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b}"}})
transcript = json.load(open("data/jobs/7380669569225985291/transcript.json", encoding="utf-8"))
speech = "\n".join(f"[{t['start']}-{t['end']}]{t['text']}" for t in transcript[:15])
content.append({"type": "text", "text": f"视频口播节选：\n{speech}\n\n严格输出紧凑JSON：{{\"hook\": {{\"type\": \"\", \"content\": \"\"}}, \"selling_points\": [\"\"]}}"})
code, out = chat({
    "messages": [{"role": "user", "content": content}],
    "max_tokens": 2000,
    "thinking": {"type": "disabled"},
})
print(f"[3] 16图+转录+关思维链 →", code, out if isinstance(out, str) else
      f"content={len(out['content'])}字 reasoning={out['reasoning']}字 finish={out['finish']}")
if isinstance(out, dict) and out["content"]:
    print("    输出预览:", out["content"][:150])
