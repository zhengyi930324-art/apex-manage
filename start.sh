#!/bin/bash
# ── Apex 前后端一键启动脚本 ─────────────────────────────────────────────────────
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
FRONTEND_DIR="$ROOT_DIR/frontend"
BACKEND_DIR="$ROOT_DIR/backend"
NVM_DIR="${NVM_DIR:-$HOME/.nvm}"

BACKEND_PID=""
FRONTEND_PID=""

cleanup() {
  if [ -n "${BACKEND_PID:-}" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
    kill "$BACKEND_PID" 2>/dev/null || true
  fi
  if [ -n "${FRONTEND_PID:-}" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
    kill "$FRONTEND_PID" 2>/dev/null || true
  fi
}

trap cleanup EXIT INT TERM

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "未检测到 frontend/node_modules，请先在 frontend 目录安装依赖。"
  echo "示例：cd frontend && npm install"
  exit 1
fi

if [ ! -x "$BACKEND_DIR/.venv/bin/python" ]; then
  echo "未检测到 backend/.venv，请先在 backend 目录安装依赖。"
  echo "示例：cd backend && python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt"
  exit 1
fi

if [ ! -f "$BACKEND_DIR/.env" ]; then
  echo "未检测到 backend/.env，请先基于 backend/.env.example 创建配置。"
  exit 1
fi

ensure_node() {
  local major=""
  if command -v node >/dev/null 2>&1; then
    major="$(node -v | sed 's/^v//' | cut -d. -f1)"
  fi

  if [ -n "$major" ] && [ "$major" -ge 20 ]; then
    return 0
  fi

  if [ -s "$NVM_DIR/nvm.sh" ]; then
    # shellcheck disable=SC1090
    . "$NVM_DIR/nvm.sh"
    nvm use 22 >/dev/null
    major="$(node -v | sed 's/^v//' | cut -d. -f1)"
    if [ -n "$major" ] && [ "$major" -ge 20 ]; then
      return 0
    fi
  fi

  echo "当前 Node 版本过低，且未能自动切换到 Node 22。"
  echo "请先执行：nvm use 22"
  exit 1
}

ensure_node

echo "启动后端..."
"$BACKEND_DIR/start.sh" &
BACKEND_PID=$!

echo "启动前端..."
(
  cd "$FRONTEND_DIR"
  exec npm run dev -- --host 0.0.0.0
) &
FRONTEND_PID=$!

echo "前端：http://localhost:5173"
echo "后端：http://localhost:8000"

wait "$BACKEND_PID" "$FRONTEND_PID"
