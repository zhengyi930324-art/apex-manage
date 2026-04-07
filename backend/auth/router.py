"""backend/auth/router.py — 飞书 SSO 鉴权路由（含 DEV_MODE 开发绕过）"""
from typing import Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from config import settings
from .feishu import exchange_code

router = APIRouter(prefix="/auth", tags=["auth"])

# 开发模式使用的假用户
_DEV_USER = {
    "open_id": "dev_user_001",
    "name":    "DEV 开发者",
    "avatar":  "",
    "en_name": "Dev User",
}


def _is_dev_session_user(user: Optional[dict]) -> bool:
    if not user:
        return False
    return user.get("open_id", "").startswith("dev_user_")


def _build_feishu_auth_url(redirect_after: str = "") -> str:
    query = urlencode(
        {
            "redirect_uri": settings.feishu_redirect_uri,
            "app_id": settings.feishu_app_id,
            "state": redirect_after or settings.frontend_base_url,
            "response_type": "code",
        }
    )
    return f"https://open.feishu.cn/open-apis/authen/v1/index?{query}"


@router.get("/feishu/login")
async def feishu_login(request: Request, redirect: str = ""):
    """
    跳转飞书 OAuth 授权页。
    DEV_MODE=true 时直接写入假 session，跳过飞书授权。
    """
    redirect_target = redirect or settings.frontend_base_url
    if settings.dev_mode:
        request.session["user"] = _DEV_USER
        return RedirectResponse(redirect_target)
    return RedirectResponse(_build_feishu_auth_url(redirect_target))


@router.get("/feishu/callback")
async def feishu_callback_get(request: Request, code: str, state: str = ""):
    """飞书 OAuth GET 回调"""
    return await _do_exchange(request, code, state or settings.frontend_base_url)


@router.post("/feishu/callback")
async def feishu_callback_post(request: Request):
    """前端 JS POST 调用：body = { code }"""
    if settings.dev_mode:
        # Dev 模式直接返回假用户
        request.session["user"] = _DEV_USER
        return JSONResponse({"user": _DEV_USER})

    body = await request.json()
    code = body.get("code", "")
    if not code:
        raise HTTPException(400, "缺少 code 参数")
    return await _do_exchange(request, code, return_json=True)


async def _do_exchange(request: Request, code: str, redirect_to: str = "", return_json: bool = False):
    user_data = await exchange_code(code, settings.feishu_app_id, settings.feishu_app_secret)
    user = {
        "open_id": user_data.get("open_id", ""),
        "name":    user_data.get("name", ""),
        "avatar":  user_data.get("avatar_url", ""),
        "en_name": user_data.get("en_name", ""),
    }
    request.session["user"] = user

    if return_json:
        return JSONResponse({"user": user})
    return RedirectResponse(redirect_to or settings.frontend_base_url, status_code=302)


@router.get("/status")
async def auth_status(request: Request):
    """
    返回当前登录状态。
    DEV_MODE=true 时，若 session 里没有用户则自动注入假用户（使首次访问也能通过）。
    """
    if settings.dev_mode and not request.session.get("user"):
        request.session["user"] = _DEV_USER

    user = request.session.get("user")
    if not settings.dev_mode and _is_dev_session_user(user):
        request.session.clear()
        user = None

    if not user:
        return JSONResponse({"authenticated": False}, status_code=401)
    return {"authenticated": True, "user": user}


@router.get("/logout")
async def logout(request: Request):
    request.session.clear()
    return RedirectResponse(settings.frontend_base_url)
