"""backend/deps.py — FastAPI 依赖"""
from db import get_db_session

__all__ = ["get_db_session"]
