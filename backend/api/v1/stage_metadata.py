"""backend/api/v1/stage_metadata.py — 研发阶段共享元数据"""

from __future__ import annotations

from typing import TypedDict


class StageDefinition(TypedDict):
    key: str
    filter_label: str
    combo_label: str
    progress_label: str
    status: str
    score: float


STAGE_DEFINITIONS: list[StageDefinition] = [
    {
        "key": "approved",
        "filter_label": "批准上市",
        "combo_label": "Approved",
        "progress_label": "Market",
        "status": "success",
        "score": 4.0,
    },
    {
        "key": "application",
        "filter_label": "申请上市",
        "combo_label": "BLA",
        "progress_label": "BLA",
        "status": "success",
        "score": 3.5,
    },
    {
        "key": "phase3",
        "filter_label": "III期临床",
        "combo_label": "Phase III",
        "progress_label": "Phase III",
        "status": "success",
        "score": 3.0,
    },
    {
        "key": "phase23",
        "filter_label": "II/III期临床",
        "combo_label": "Phase II/III",
        "progress_label": "Phase II",
        "status": "warning",
        "score": 2.5,
    },
    {
        "key": "phase2",
        "filter_label": "II期临床",
        "combo_label": "Phase II",
        "progress_label": "Phase II",
        "status": "warning",
        "score": 2.0,
    },
    {
        "key": "phase12",
        "filter_label": "I/II期临床",
        "combo_label": "Phase I/II",
        "progress_label": "Phase I",
        "status": "neutral",
        "score": 1.5,
    },
    {
        "key": "phase1",
        "filter_label": "I期临床",
        "combo_label": "Phase I",
        "progress_label": "Phase I",
        "status": "neutral",
        "score": 1.0,
    },
    {
        "key": "ind",
        "filter_label": "申报临床",
        "combo_label": "IND",
        "progress_label": "IND",
        "status": "danger",
        "score": 0.5,
    },
    {
        "key": "preclinical",
        "filter_label": "临床前",
        "combo_label": "PreClinical",
        "progress_label": "PreC",
        "status": "danger",
        "score": 0.1,
    },
]

FILTER_STAGE_OPTIONS = [
    {
        "key": item["key"],
        "label": item["filter_label"],
        "status": item["status"],
        "score": item["score"],
    }
    for item in STAGE_DEFINITIONS
]

COMBO_STAGE_LABEL_MAP = {item["key"]: item["combo_label"] for item in STAGE_DEFINITIONS}
PROGRESS_STAGE_LABEL_MAP = {item["key"]: item["progress_label"] for item in STAGE_DEFINITIONS}
