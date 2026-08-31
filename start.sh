#!/usr/bin/env bash
# 纯文件上传部署：把整个工程目录上传到服务器后，运行本脚本即可启动平台。
# 用法： bash start.sh
set -e

echo "[geo] 安装依赖..."
pip install -e . >/dev/null 2>&1 || pip install .

echo "[geo] 初始化数据库 schema..."
python scripts/migrate.py

export PORT="${PORT:-8080}"
echo "[geo] 启动服务 http://0.0.0.0:${PORT}  (Ctrl+C 停止)"
exec uvicorn src.api.main:app --host 0.0.0.0 --port "${PORT}"
