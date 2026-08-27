#!/bin/bash
# videojiexi 一键更新部署脚本
# 用法: bash /www/wwwroot/deploy.sh
set -e

cd /www/wwwroot/videojiexi

echo "===== 1. 拉取最新代码 ====="
# 优先 dev 分支（日常开发都在 dev 验证过再合 main）
git -c http.proxy=http://127.0.0.1:7890 fetch origin 2>&1 | grep -v '^$' || true
CURRENT=$(git rev-parse --short HEAD)
LATEST=$(git rev-parse origin/dev)
if [ "$CURRENT" = "$LATEST" ]; then
    echo "已是最新版本 ($CURRENT)，无需更新"
    exit 0
fi
git -c http.proxy=http://127.0.0.1:7890 pull origin dev 2>&1 | tail -3

echo "===== 2. 检查依赖变更 ====="
if git diff --name-only "$CURRENT"..HEAD | grep -q "requirements.txt"; then
    echo "requirements.txt 有变更，安装依赖（CPU torch 走官方源）..."
    grep -vE '^(torch|torchaudio)' requirements.txt > /tmp/req_notorch.txt
    .venv/bin/pip install -q -i https://mirrors.aliyun.com/pypi/simple/ -r /tmp/req_notorch.txt
    .venv/bin/pip install -q torch torchaudio --index-url https://download.pytorch.org/whl/cpu
    echo "依赖更新完成"
else
    echo "依赖无变更，跳过"
fi

echo "===== 3. 重启服务 ====="
systemctl restart videojiexi
sleep 4

echo "===== 4. 健康检查 ====="
if systemctl is-active --quiet videojiexi && curl -s -m 5 http://127.0.0.1:8000/jobs > /dev/null; then
    echo "✅ 更新部署成功: $CURRENT -> $(git rev-parse --short HEAD)"
    echo "   站点: https://shuhong.farmplanets.com"
else
    echo "❌ 健康检查失败！查看日志: journalctl -u videojiexi -n 30"
    exit 1
fi
