#!/bin/bash
# 抖音 Cookie 更新脚本（Cookie 失效时用）
# 用法: 把新 Cookie 整串粘贴到 /tmp/new_cookie.txt（一行）, 然后 bash /www/wwwroot/refresh_cookie.sh
set -e

COOKIE_FILE=/tmp/new_cookie.txt
CONFIG=/www/wwwroot/douyin-api/crawlers/douyin/web/config.yaml

if [ ! -s "$COOKIE_FILE" ]; then
    echo "请先把新的抖音 Cookie 整串写入 $COOKIE_FILE"
    exit 1
fi

# 用 python 安全替换 yaml 里的 Cookie 行（避免 sed 特殊字符问题）
python3 - "$COOKIE_FILE" "$CONFIG" << 'PYEOF'
import sys

cookie = open(sys.argv[1], encoding="utf-8").read().strip()
config_path = sys.argv[2]
lines = open(config_path, encoding="utf-8").read().splitlines(keepends=True)
for i, line in enumerate(lines):
    if line.lstrip().startswith("Cookie:"):
        indent = line[: len(line) - len(line.lstrip())]
        lines[i] = f"{indent}Cookie: {cookie}\n"
        break
else:
    sys.exit("config.yaml 中未找到 Cookie 行")
open(config_path, "w", encoding="utf-8").write("".join(lines))
print(f"Cookie 已更新（长度 {len(cookie)} 字符）")
PYEOF

systemctl restart douyin-api
sleep 4

# 验证：拉一个视频详情
RESULT=$(curl -s -m 20 'http://127.0.0.1:8082/api/hybrid/video_data?url=https%3A%2F%2Fwww.douyin.com%2Fvideo%2F7372484719365098803&minimal=true')
if echo "$RESULT" | grep -q '"video_id"'; then
    echo "✅ Cookie 有效，数据源正常"
else
    echo "⚠️ 接口返回异常，请检查 Cookie: $RESULT" | head -c 200
fi
