"""backend/api/v1/combo/schemas.py — 组合矩阵 API 的 Pydantic 模型"""
from pydantic import BaseModel


class TargetItem(BaseModel):
    key: str    # 与 label 相同，前端用于双向 map
    label: str


class CellItem(BaseModel):
    target_a: str
    target_b: str
    indication: str
    ta: str
    stage_key: str
    status: str   # "success" | "warning" | "neutral" | "danger"
    score: float
    drug_name_cn: str
    drug_name: str
    originator: str
    all_institutions: str
    nct_id: str
    highest_stage_date: str


class TargetHighlightDrugItem(BaseModel):
    drug_name_cn: str
    drug_name: str
    stage_key: str
    originator: str
    all_institutions: str
    nct_id: str
    highest_stage_date: str
    score: float


class TargetHighlightItem(BaseModel):
    target: str
    score: float
    drugs: list[TargetHighlightDrugItem]


class MatrixResponse(BaseModel):
    targets: list[TargetItem]
    cells: list[CellItem]
    target_highlights: list[TargetHighlightItem]
    total_targets: int
