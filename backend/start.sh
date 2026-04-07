#!/bin/bash
# ── Apex 后端启动脚本 ───────────────────────────────────────────────────────────
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "未找到 backend/.env，请先基于 .env.example 创建并填写配置。"
  exit 1
fi

DATABASE_URL="$(grep '^DATABASE_URL=' .env | cut -d= -f2-)"

if [ ! -x .venv/bin/python ]; then
  echo "未找到 backend/.venv，请先安装后端依赖。"
  echo "示例：cd backend && python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt"
  exit 1
fi

if [[ "$DATABASE_URL" == sqlite:///./* ]]; then
  DB_FILE="${DATABASE_URL#sqlite:///./}"
  if [ ! -f "$DB_FILE" ]; then
    echo "未检测到数据库文件 $DB_FILE，将在服务启动后执行自动同步初始化。"
  fi
fi

echo "Apex 后端启动中 -> http://localhost:8000"
exec ./.venv/bin/python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
