"""
Apex — FastAPI 主应用
────────────────────────────────────────────────────────────────
启动方式：
  cd backend
  cp .env.example .env         # 填入飞书凭证
  pip install -r requirements.txt
  uvicorn main:app --reload --port 8000
"""
import asyncio
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from starlette.middleware.sessions import SessionMiddleware

# 把 backend/ 加入 sys.path，使所有模块可以直接 import
sys.path.insert(0, str(Path(__file__).parent))

from config import settings
from db import init_db

from auth.router import router as auth_router
from api.v1.combo.router import router as combo_router
from api.v1.progress.router import router as progress_router
from api.v1.filters.router import router as filters_router
from api.v1.system.router import router as system_router
from sync.scheduler import SyncScheduler


# ── 启动时加载 Parquet 数据 ────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"[apex] 正在初始化数据库连接：{settings.database_url}")
    init_db()
    print("[apex] 数据库已就绪。")
    scheduler = SyncScheduler(
        enabled=settings.auto_sync_enabled,
        startup_sync=settings.auto_sync_startup,
        schedule_hour=settings.auto_sync_hour,
        schedule_minute=settings.auto_sync_minute,
        retry_count=settings.auto_sync_retry_count,
        retry_delay_seconds=settings.auto_sync_retry_delay_seconds,
    )
    app.state.sync_scheduler = scheduler
    await scheduler.start()
    yield
    await scheduler.stop()


# ── 应用初始化 ─────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Apex API",
    description="靶点组合竞争格局分析平台后端服务",
    version="1.0.0",
    lifespan=lifespan,
)

# Session（签名 Cookie）
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret,
    session_cookie="apex_session",
    max_age=86400,
    same_site="lax",
    https_only=settings.app_base_url.startswith("https"),
)

# CORS（开发期 Vite dev server 需要）
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",   # Vite dev server
        settings.frontend_base_url,
        settings.app_base_url,
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 挂载路由 ───────────────────────────────────────────────────────────────────
app.include_router(auth_router)

api_prefix = "/api/v1"
app.include_router(combo_router,   prefix=api_prefix)
app.include_router(progress_router, prefix=api_prefix)
app.include_router(filters_router,  prefix=api_prefix)
app.include_router(system_router,   prefix=api_prefix)


# ── 根路由 ─────────────────────────────────────────────────────────────────────
@app.get("/", include_in_schema=False)
async def root(request: Request, code: Optional[str] = None):
    """
    入口：
    - 携带 code → 飞书工作台跳入，直接完成鉴权
    - 已登录  → 跳转前端主页
    - 未登录  → 跳飞书 OAuth
    """
    if code:
        from auth.router import _do_exchange
        return await _do_exchange(request, code, redirect_to=settings.frontend_base_url)

    session_user = request.session.get("user")
    if session_user:
        from auth.router import _is_dev_session_user

        if not settings.dev_mode and _is_dev_session_user(session_user):
            request.session.clear()
        else:
            return RedirectResponse(settings.frontend_base_url)

    query = urlencode({"redirect": settings.frontend_base_url})
    return RedirectResponse(f"/auth/feishu/login?{query}")
