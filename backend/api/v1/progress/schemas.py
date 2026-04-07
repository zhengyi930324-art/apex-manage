"""backend/api/v1/progress/schemas.py — 研发进展 API Pydantic 模型"""
from pydantic import BaseModel


class DrugItem(BaseModel):
    disease: str
    drug_name: str
    drug_name_en: str
    moa: str
    originator: str
    all_institutions: str
    nct_id: str
    stage_key: str
    status: str
    score: float
    latest_phase_date: str


class LaneItem(BaseModel):
    target: str
    drug_total: int
    drugs: list[DrugItem]


class ProgressResponse(BaseModel):
    lanes: list[LaneItem]
    page: int
    page_size: int
    total: int
    total_pages: int
    total_drugs: int


class TargetOption(BaseModel):
    value: str
    label: str
    index: str


class ProgressOptionsResponse(BaseModel):
    diseases: list[str]
    disease_groups: dict[str, list[str]]
    targets: list[TargetOption]
    index_letters: list[str]
