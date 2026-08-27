"""把 deploy/douyin_cookie.txt 注入参考项目的抖音 Web 配置（本地测试用，不入库）。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COOKIE_FILE = ROOT / "deploy" / "douyin_cookie.txt"
CONFIG = ROOT / ".reference" / "Douyin_TikTok_Download_API" / "crawlers" / "douyin" / "web" / "config.yaml"

cookie = COOKIE_FILE.read_text(encoding="utf-8").strip()
lines = CONFIG.read_text(encoding="utf-8").splitlines(keepends=True)
for i, line in enumerate(lines):
    if line.lstrip().startswith("Cookie:"):
        indent = line[: len(line) - len(line.lstrip())]
        lines[i] = f"{indent}Cookie: {cookie}\n"
        break
else:
    raise SystemExit("config.yaml 中未找到 Cookie 行")

CONFIG.write_text("".join(lines), encoding="utf-8")
print(f"已更新 {CONFIG} 的 Cookie（长度 {len(cookie)} 字符）")
