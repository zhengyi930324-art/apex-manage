"""backend/api/v1/combo/router.py — 组合矩阵路由"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from api.v1.export_utils import build_excel_response
from api.v1.query_utils import parse_multi_query
from api.v1.stage_metadata import COMBO_STAGE_LABEL_MAP
from deps import get_db_session
from api.v1.filters.service import get_combo_filters
from .service import get_matrix, list_matrix_cells
from .schemas import MatrixResponse

router = APIRouter(prefix="/combo", tags=["combo"])


@router.get("/filters")
def combo_filters(db: Session = Depends(get_db_session)):
    """返回组合矩阵筛选元数据。"""
    return get_combo_filters(db)


@router.get("/matrix", response_model=MatrixResponse)
def matrix(
    db: Session = Depends(get_db_session),
    ta: list[str] = Query(default=[], alias="ta"),
    indication: list[str] = Query(default=[], alias="indication"),
    stage: list[str] = Query(default=[], alias="stage"),
    hide_no_combo: bool = Query(default=False, alias="hideNoCombo"),
):
    """
    获取组合矩阵数据。

    - **ta**: 治疗领域（可多选），空 = 全部
    - **indication**: 适应症（可多选，兼容历史逗号分隔字符串），空 = 全部
    - **stage**: 阶段枚举 key（可多选，兼容历史逗号分隔字符串），空 = 全部
    - **hideNoCombo**: true = 只保留有组合结果的靶点，false = 保留空白行列
    """
    indication_list = parse_multi_query(indication)
    stage_list = parse_multi_query(stage)

    return get_matrix(
        db=db,
        treatment_areas=ta or None,
        indications=indication_list or None,
        stage_keys=stage_list or None,
        hide_no_combo=hide_no_combo,
    )


@router.get("/export")
def export_matrix(
    db: Session = Depends(get_db_session),
    ta: list[str] = Query(default=[], alias="ta"),
    indication: list[str] = Query(default=[], alias="indication"),
    stage: list[str] = Query(default=[], alias="stage"),
):
    indication_list = parse_multi_query(indication)
    stage_list = parse_multi_query(stage)
    cells = list_matrix_cells(
        db=db,
        treatment_areas=ta or None,
        indications=indication_list or None,
        stage_keys=stage_list or None,
    )

    rows = [
        [
            cell.ta,
            cell.indication,
            cell.drug_name_cn,
            cell.drug_name,
            cell.nct_id,
            cell.originator,
            cell.all_institutions,
            f"{cell.target_a} + {cell.target_b}",
            COMBO_STAGE_LABEL_MAP.get(cell.stage_key, cell.stage_key),
            cell.highest_stage_date,
            cell.score,
            "是",
        ]
        for cell in cells
    ]

    return build_excel_response(
        sheet_name="靶点组合竞争格局",
        headers=[
            "治疗领域",
            "疾病种类",
            "药品中文名",
            "药品英文名",
            "nctId",
            "原研机构",
            "所有研究机构",
            "靶点组合",
            "最高阶段",
            "最高阶段日期",
            "最高阶段分值",
            "是否联用",
        ],
        rows=rows,
    )
