# ===== Cloudflare Tunnel / 容器部署用 Dockerfile =====
# 适用: 本地 Docker 构建，或 Hugging Face Spaces(Docker 类型) 等免费容器平台自动构建。
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# 复制工程源码（含 pyproject.toml，setuptools 以 src 顶层包安装）
COPY . .

# 安装依赖 + 安装 src 包（提供 `src.*` 导入与 scripts/migrate.py）
RUN pip install --upgrade pip && pip install .

# 运行时可写目录（默认临时磁盘；重启即清空，符合试用方案）
RUN mkdir -p .chroma data

EXPOSE 8080

# 启动: 先引导数据库 schema，再启动 uvicorn；端口取 $PORT（Cloudflare/平台常见变量），默认 8080
CMD ["sh", "-c", "python scripts/migrate.py && uvicorn src.api.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
