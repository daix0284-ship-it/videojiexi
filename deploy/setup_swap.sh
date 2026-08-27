#!/bin/bash
# 扩容 swap：追加 2G swapfile2（保留已有 1G swap）
set -e
if [ ! -f /swapfile2 ]; then
    fallocate -l 2G /swapfile2
    chmod 600 /swapfile2
    mkswap /swapfile2 >/dev/null
    swapon /swapfile2
    grep -q '/swapfile2' /etc/fstab || echo '/swapfile2 none swap sw 0 0' >> /etc/fstab
fi
swapon --show
free -h | grep -iE 'mem|swap'
