"""backend/api/v1/filters/router.py — 筛选元数据路由"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from deps import get_db_session
from .service import get_combo_filters

router = APIRouter(prefix="/filters", tags=["filters"])


@router.get("/")
def get_filters(db: Session = Depends(get_db_session)):
    """兼容旧路径，返回组合矩阵筛选元数据。"""
    return get_combo_filters(db)
