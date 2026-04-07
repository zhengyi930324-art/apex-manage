"""backend/auth/feishu.py — 飞书 OAuth API 封装"""
from __future__ import annotations
import time
import httpx
from fastapi import HTTPException

# 简单内存缓存（避免频繁调飞书接口，TTL = 7000s）
_token_cache: dict = {"token": None, "expires_at": 0}


async def get_app_access_token(app_id: str, app_secret: str) -> str:
    """获取飞书 app_access_token，带内存缓存"""
    now = time.time()
    if _token_cache["token"] and now < _token_cache["expires_at"]:
        return _token_cache["token"]

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://open.feishu.cn/open-apis/auth/v3/app_access_token/internal",
            json={"app_id": app_id, "app_secret": app_secret},
            timeout=10,
        )
    data = resp.json()
    if data.get("code") != 0:
        raise HTTPException(502, f"飞书获取 app_access_token 失败: {data}")

    token = data["app_access_token"]
    expire = int(data.get("expire", 7200))
    _token_cache["token"] = token
    _token_cache["expires_at"] = now + expire - 200  # 提前 200s 刷新

    return token


async def exchange_code(code: str, app_id: str, app_secret: str) -> dict:
    """用授权码换取用户信息（open_id, name, avatar_url, en_name）"""
    app_token = await get_app_access_token(app_id, app_secret)

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://open.feishu.cn/open-apis/authen/v1/access_token",
            headers={"Authorization": f"Bearer {app_token}"},
            json={"grant_type": "authorization_code", "code": code},
            timeout=10,
        )
    data = resp.json()
    if data.get("code") != 0:
        raise HTTPException(401, f"飞书用户授权失败: {data}")

    return data["data"]
