import os

print("=== OS 环境变量检查 ===")
for k in sorted(os.environ):
    if any(x in k.upper() for x in ("DOUYIN", "ZHIPU", "GLM", "FFMPEG")):
        print(f"  {k} = {os.environ[k][:50]}")
print("  （上面没输出=OS层无相关变量）")

import sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, root)

from config import Settings

print()
print("=== 实验1: _env_file=None（纯默认值+OS环境变量）===")
s1 = Settings(_env_file=None)
print("douyin_api_base =", s1.douyin_api_base)
print("zhipu_api_key =", repr(s1.zhipu_api_key[:15]))

print()
print("=== 实验2: 指向一个只有2行的干净env文件 ===")
tmp = os.path.join(root, "deploy", "env_probe.env")
with open(tmp, "w", encoding="utf-8", newline="\n") as f:
    f.write("ZHIPU_API_KEY=testkey123\nGLM_VISION_MODEL=testvision\n")
s2 = Settings(_env_file=tmp)
print("zhipu_api_key =", repr(s2.zhipu_api_key))
print("glm_vision_model =", repr(s2.glm_vision_model))
os.remove(tmp)

print()
print("=== 实验3: 主 .env 再试一次 ===")
s3 = Settings(_env_file=os.path.join(root, ".env"))
print("zhipu_api_key =", repr(s3.zhipu_api_key[:15]))
print("glm_vision_model =", repr(s3.glm_vision_model))
