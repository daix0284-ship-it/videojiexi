"""枚举常见 GLM 模型名，找出该 Key 可用的模型。"""
import httpx

KEY = "a0cef96889c646f0a341da7e8f0f1a53.AVZss6QAwrolcRTc"
MODELS = [
    "glm-4.6-flash", "glm-4.6v-flash", "glm-4.5-flash", "glm-4.5v",
    "glm-4-flash", "glm-4v-flash", "glm-4v-plus", "glm-4-plus",
    "glm-4-air", "glm-4-long", "glm-4-flashx", "glm-zero-preview",
    "glm-4.5v-flash", "glm-4.6", "glm-4.6v", "glm-4.5-air",
]
ok = []
for m in MODELS:
    try:
        r = httpx.post(
            "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            headers={"Authorization": f"Bearer {KEY}"},
            json={"model": m, "messages": [{"role": "user", "content": "hi"}], "max_tokens": 5},
            timeout=30,
        )
        if r.status_code == 200:
            ok.append(m)
            print(f"[OK]  {m}")
        else:
            msg = r.json().get("error", {}).get("message", "")[:40]
            print(f"[--]  {m}: {r.status_code} {msg}")
    except Exception as e:
        print(f"[ERR] {m}: {e}")
print("\n可用模型:", ok)
