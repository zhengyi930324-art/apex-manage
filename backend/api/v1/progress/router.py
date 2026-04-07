"""backend/api/v1/progress/router.py — 研发进展路由"""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.v1.export_utils import build_excel_response
from api.v1.query_utils import parse_multi_query
from api.v1.stage_metadata import PROGRESS_STAGE_LABEL_MAP
from deps import get_db_session
from .service import get_landscape, get_progress_options, list_progress_entries
from .schemas import ProgressOptionsResponse, ProgressResponse

router = APIRouter(prefix="/progress", tags=["progress"])


@router.get("/landscape", response_model=ProgressResponse)
def landscape(
    db: Session = Depends(get_db_session),
    disease: Optional[str] = Query(default=None),
    ta: list[str] = Query(default=[], alias="ta"),
    target: list[str] = Query(default=[], alias="target"),
    stage: list[str] = Query(default=[], alias="stage"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    limit: int = Query(default=20, ge=1, le=200),
):
    """
    获取研发进展泳道数据。

    - **disease**: 疾病名称，空 = 全部
    - **ta**: 治疗领域（可多选），空 = 全部
    - **target**: 靶点名称（可多选，兼容历史逗号分隔字符串），空 = 全部
    - **stage**: 阶段枚举 key（可多选），空 = 全部
    - **page**: 当前页码（按靶点泳道分页）
    - **page_size**: 每页返回多少个靶点泳道
    - **limit**: 每个 lane 最多返回多少药物
    """
    target_list = parse_multi_query(target)
    stage_list = parse_multi_query(stage)

    return get_landscape(
        db=db,
        disease=disease,
        ta=ta or None,
        targets=target_list or None,
        stage_keys=stage_list or None,
        page=page,
        page_size=page_size,
        limit_per_lane=limit,
    )


@router.get("/options", response_model=ProgressOptionsResponse)
def options(
    db: Session = Depends(get_db_session),
    disease: Optional[str] = Query(default=None),
):
    return get_progress_options(db=db, disease=disease)


@router.get("/export")
def export_progress(
    db: Session = Depends(get_db_session),
    disease: Optional[str] = Query(default=None),
    ta: list[str] = Query(default=[], alias="ta"),
    target: list[str] = Query(default=[], alias="target"),
    stage: list[str] = Query(default=[], alias="stage"),
):
    target_list = parse_multi_query(target)
    stage_list = parse_multi_query(stage)
    rows = [
        [
            item.ta,
            item.disease,
            item.target,
            item.drug_name,
            item.drug_name_en,
            item.nct_id,
            item.originator,
            item.all_institutions,
            PROGRESS_STAGE_LABEL_MAP.get(item.stage_key, item.stage_key),
            item.score,
            item.latest_phase_date,
        ]
        for item in list_progress_entries(
            db=db,
            disease=disease,
            ta=ta or None,
            targets=target_list or None,
            stage_keys=stage_list or None,
        )
    ]

    return build_excel_response(
        sheet_name="靶点研发进展格局",
        headers=[
            "治疗领域",
            "疾病种类",
            "靶点",
            "药品中文名",
            "药品英文名",
            "nctId",
            "原研机构",
            "所有研究机构",
            "研发阶段",
            "阶段分值",
            "最高阶段日期",
        ],
        rows=rows,
    )
