"""
backend/data/loader.py
────────────────────────────────────────────────────────────────
FastAPI 启动时调用 load_all()，将三个 parquet 文件读入内存并
构建好索引，供 API 直接查询，无需 PostgreSQL。

使用 pyarrow 读取（不依赖 pandas）。
"""
from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Any, Optional

import pyarrow.parquet as pq

# ── 研发阶段标准化映射 ──────────────────────────────────────────────────────────
PHASE_MAP: dict[str, tuple[str, str, float]] = {
    "批准上市":     ("approved",    "success", 4.0),
    "申请上市":     ("application", "success", 3.5),
    "III期临床":    ("phase3",      "success", 3.0),
    "II/III期临床": ("phase23",     "warning", 2.5),
    "II期临床":     ("phase2",      "warning", 2.0),
    "I/II期临床":   ("phase12",     "neutral", 1.5),
    "I期临床":      ("phase1",      "neutral", 1.0),
    "申报临床":     ("ind",         "danger",  0.5),
    "临床前":       ("preclinical", "danger",  0.1),
}


def _phase_key(raw: Any) -> tuple[str, str, int]:
    return PHASE_MAP.get(str(raw or "").strip(), ("preclinical", "danger", 0.1))


# ── 数据类 ─────────────────────────────────────────────────────────────────────

@dataclass
class ComboCell:
    target_a: str
    target_b: str
    indication: str
    ta: str
    stage_key: str
    status: str
    score: int
    drug_name_cn: str
    drug_name: str
    originator: str
    all_institutions: str
    nct_id: str
    highest_stage_date: str


@dataclass
class ProgressRow:
    drug_id: str
    drug_name: str
    drug_name_en: str
    targets: list[str]
    moa: str
    originator: str
    all_institutions: str
    nct_ids_by_disease: dict[str, str]
    diseases: list[str]
    ta_list: list[str]
    stage_key: str
    status: str
    score: int
    latest_phase_date: str


@dataclass
class ComboSingleTargetDrug:
    drug_id: str
    target: str
    indication: str
    ta: str
    stage_key: str
    status: str
    score: int
    drug_name_cn: str
    drug_name: str
    originator: str
    all_institutions: str
    nct_id: str
    highest_stage_date: str


@dataclass
class AppData:
    combo_cells: list[ComboCell] = field(default_factory=list)
    progress_rows: list[ProgressRow] = field(default_factory=list)
    combo_single_target_drugs: list[ComboSingleTargetDrug] = field(default_factory=list)
    filter_meta: dict = field(default_factory=dict)


_app_data: Optional[AppData] = None


def get_data() -> AppData:
    if _app_data is None:
        raise RuntimeError("数据尚未加载，请先调用 load_all()")
    return _app_data


# ── ETL 主入口 ─────────────────────────────────────────────────────────────────

def load_all(data_dir: str | Path = "..") -> AppData:
    global _app_data
    data_dir = Path(data_dir)

    t0 = time.time()
    ci_tbl = pq.read_table(data_dir / "pharmcube2harbour_ci_tracking_info_0.parquet")

    combo_cells = _build_combo_cells(ci_tbl)
    progress_rows = _build_progress_rows(ci_tbl)
    combo_single_target_drugs = _build_combo_single_target_drugs(ci_tbl)
    filter_meta = _build_filter_meta(ci_tbl)

    _app_data = AppData(
        combo_cells=combo_cells,
        progress_rows=progress_rows,
        combo_single_target_drugs=combo_single_target_drugs,
        filter_meta=filter_meta,
    )
    print(
        "[loader] 完成 "
        f"({time.time()-t0:.1f}s)：combo_cells={len(combo_cells)}，"
        f"progress_rows={len(progress_rows)}，"
        f"combo_single_target_drugs={len(combo_single_target_drugs)}"
    )
    return _app_data


# ── 工具：pyarrow Table → dict 列表 ───────────────────────────────────────────

def _col(tbl, name: str) -> list:
    """安全获取列数据，缺失列返回全 None 列表"""
    if name in tbl.schema.names:
        return tbl.column(name).to_pylist()
    return [None] * tbl.num_rows


def _split_multi_value(raw: Any) -> list[str]:
    return [item.strip() for item in str(raw or "").split(",") if item and item.strip()]


# ── 组合矩阵 ETL ────────────────────────────────────────────────────────────────

def _build_combo_cells(tbl) -> list[ComboCell]:
    """
    is_combo='Yes' 的行按 (nct_id × indication) 分组，
    提取靶点对，对同一靶点对取最高阶段记录。
    """
    is_combo_col   = _col(tbl, "is_combo")
    nct_col        = _col(tbl, "nct_id")
    indication_col = _col(tbl, "harbour_indication_name")
    ta_col         = _col(tbl, "ta")
    targets_col    = _col(tbl, "targets")
    phase_col      = _col(tbl, "global_highest_phase")
    drug_cn_col    = _col(tbl, "drug_name_cn")
    drug_col       = _col(tbl, "drug_name_en")
    originator_col = _col(tbl, "originator")
    institute_col  = _col(tbl, "research_institute")
    date_col       = _col(tbl, "highest_trial_date")

    # 分组: (nct_id, indication) → 行索引列表
    groups: dict[tuple, list[int]] = defaultdict(list)
    for i, combo in enumerate(is_combo_col):
        if combo != "Yes":
            continue
        nct  = nct_col[i] or ""
        ind  = indication_col[i] or ""
        if nct and ind:
            groups[(nct, ind)].append(i)

    # (target_a, target_b, indication) → (score, idx)
    best: dict[tuple, tuple[int, int]] = {}

    for (nct, ind), idxs in groups.items():
        # 收集该组所有靶点
        all_targets: list[str] = []
        for i in idxs:
            for t in str(targets_col[i] or "").split(","):
                t = t.strip()
                if t:
                    all_targets.append(t)
        all_targets = list(dict.fromkeys(all_targets))

        if len(all_targets) < 2:
            continue

        best_idx = max(
            idxs,
            key=lambda item_idx: (_phase_key(phase_col[item_idx])[2], str(date_col[item_idx] or "")),
        )
        _, _, best_score = _phase_key(phase_col[best_idx])

        for t_a, t_b in combinations(sorted(all_targets), 2):
            key = (t_a, t_b, ind)
            if key not in best or best_score > best[key][0]:
                best[key] = (best_score, best_idx)

    cells: list[ComboCell] = []
    for (t_a, t_b, ind), (score, idx) in best.items():
        stage_key, status, _ = _phase_key(phase_col[idx])
        cells.append(ComboCell(
            target_a=t_a,
            target_b=t_b,
            indication=ind,
            ta=str(ta_col[idx] or ""),
            stage_key=stage_key,
            status=status,
            score=score,
            drug_name_cn=str(drug_cn_col[idx] or ""),
            drug_name=str(drug_col[idx] or ""),
            originator=str(originator_col[idx] or ""),
            all_institutions=str(institute_col[idx] or ""),
            nct_id=str(nct_col[idx] or ""),
            highest_stage_date=str(date_col[idx] or ""),
        ))
    return cells


# ── 研发进展 ETL ────────────────────────────────────────────────────────────────

def _build_progress_rows(
    tbl,
) -> list[ProgressRow]:
    drug_id_col = _col(tbl, "drug_id")
    drug_name_cn_col = _col(tbl, "drug_name_cn")
    drug_name_en_col = _col(tbl, "drug_name_en")
    targets_col = _col(tbl, "targets")
    moa_col = _col(tbl, "moa")
    originator_col = _col(tbl, "originator")
    institute_col = _col(tbl, "research_institute")
    disease_col = _col(tbl, "harbour_indication_name")
    ta_col = _col(tbl, "ta")
    phase_col = _col(tbl, "indication_top_global_latest_stage")
    date_col = _col(tbl, "highest_trial_date")
    nct_id_col = _col(tbl, "nct_id")

    grouped_rows: dict[tuple[str, str], dict[str, Any]] = {}

    for i in range(tbl.num_rows):
        drug_id = str(drug_id_col[i] or "").strip()
        disease = str(disease_col[i] or "").strip()
        raw_phase = str(phase_col[i] or "").strip()
        if not drug_id or not disease or not raw_phase:
            continue

        targets = _split_multi_value(targets_col[i])
        if not targets:
            continue

        stage_key, status, score = _phase_key(raw_phase)
        date_value = str(date_col[i] or "").strip()
        nct_value = str(nct_id_col[i] or "").strip()
        group_key = (drug_id, disease)
        sort_key = (score, date_value, nct_value)

        group = grouped_rows.get(group_key)
        if group is None:
            grouped_rows[group_key] = {
                "sort_key": sort_key,
                "drug_id": drug_id,
                "drug_name": str(drug_name_cn_col[i] or ""),
                "drug_name_en": str(drug_name_en_col[i] or ""),
                "targets": list(dict.fromkeys(targets)),
                "moa": str(moa_col[i] or ""),
                "originator": str(originator_col[i] or ""),
                "all_institutions": str(institute_col[i] or ""),
                "disease": disease,
                "ta_list": _split_multi_value(ta_col[i]),
                "stage_key": stage_key,
                "status": status,
                "score": score,
                "latest_phase_date": date_value,
                "nct_id": nct_value,
            }
            continue

        group["targets"] = list(dict.fromkeys([*group["targets"], *targets]))
        group["ta_list"] = list(dict.fromkeys([*group["ta_list"], *_split_multi_value(ta_col[i])]))

        if sort_key > group["sort_key"]:
            group.update({
                "sort_key": sort_key,
                "drug_name": str(drug_name_cn_col[i] or ""),
                "drug_name_en": str(drug_name_en_col[i] or ""),
                "moa": str(moa_col[i] or ""),
                "originator": str(originator_col[i] or ""),
                "all_institutions": str(institute_col[i] or ""),
                "stage_key": stage_key,
                "status": status,
                "score": score,
                "latest_phase_date": date_value,
                "nct_id": nct_value,
            })

    return [
        ProgressRow(
            drug_id=item["drug_id"],
            drug_name=item["drug_name"],
            drug_name_en=item["drug_name_en"],
            targets=item["targets"],
            moa=item["moa"],
            originator=item["originator"],
            all_institutions=item["all_institutions"],
            nct_ids_by_disease={item["disease"]: item["nct_id"]},
            diseases=[item["disease"]],
            ta_list=item["ta_list"],
            stage_key=item["stage_key"],
            status=item["status"],
            score=item["score"],
            latest_phase_date=item["latest_phase_date"],
        )
        for item in grouped_rows.values()
    ]


def _build_combo_single_target_drugs(tbl) -> list[ComboSingleTargetDrug]:
    drug_id_col = _col(tbl, "drug_id")
    drug_name_cn_col = _col(tbl, "drug_name_cn")
    drug_name_en_col = _col(tbl, "drug_name_en")
    targets_col = _col(tbl, "targets")
    indication_col = _col(tbl, "harbour_indication_name")
    ta_col = _col(tbl, "ta")
    phase_col = _col(tbl, "indication_top_global_latest_stage")
    originator_col = _col(tbl, "originator")
    institute_col = _col(tbl, "research_institute")
    nct_id_col = _col(tbl, "nct_id")
    date_col = _col(tbl, "highest_trial_date")

    grouped_rows: dict[tuple[str, str, str], dict[str, Any]] = {}

    for i in range(tbl.num_rows):
        drug_id = str(drug_id_col[i] or "").strip()
        indication = str(indication_col[i] or "").strip()
        raw_phase = str(phase_col[i] or "").strip()
        targets = _split_multi_value(targets_col[i])

        if not drug_id or not indication or not raw_phase or len(targets) != 1:
            continue

        target = targets[0]
        stage_key, status, score = _phase_key(raw_phase)
        nct_value = str(nct_id_col[i] or "").strip()
        date_value = str(date_col[i] or "").strip()
        group_key = (drug_id, indication, target)
        sort_key = (score, date_value, nct_value)

        existing = grouped_rows.get(group_key)
        if existing and sort_key <= existing["sort_key"]:
            continue

        grouped_rows[group_key] = {
            "sort_key": sort_key,
            "drug_id": drug_id,
            "target": target,
            "indication": indication,
            "ta": str(ta_col[i] or ""),
            "stage_key": stage_key,
            "status": status,
            "score": score,
            "drug_name_cn": str(drug_name_cn_col[i] or ""),
            "drug_name": str(drug_name_en_col[i] or ""),
            "originator": str(originator_col[i] or ""),
            "all_institutions": str(institute_col[i] or ""),
            "nct_id": nct_value,
            "highest_stage_date": date_value,
        }

    return [
        ComboSingleTargetDrug(
            drug_id=item["drug_id"],
            target=item["target"],
            indication=item["indication"],
            ta=item["ta"],
            stage_key=item["stage_key"],
            status=item["status"],
            score=item["score"],
            drug_name_cn=item["drug_name_cn"],
            drug_name=item["drug_name"],
            originator=item["originator"],
            all_institutions=item["all_institutions"],
            nct_id=item["nct_id"],
            highest_stage_date=item["highest_stage_date"],
        )
        for item in grouped_rows.values()
    ]


# ── 筛选元数据 ─────────────────────────────────────────────────────────────────

def _build_filter_meta(ci_tbl) -> dict:
    ta_list = sorted(set(v for v in _col(ci_tbl, "ta") if v))

    indications: dict[str, list[str]] = {}
    ta_col  = _col(ci_tbl, "ta")
    ind_col = _col(ci_tbl, "harbour_indication_name")
    for ta, ind in zip(ta_col, ind_col):
        if ta and ind:
            indications.setdefault(ta, set()).add(ind)
    indications = {k: sorted(v) for k, v in indications.items()}

    stages = [
        {"key": "approved",    "label": "批准上市",      "status": "success", "score": 4.0},
        {"key": "application", "label": "申请上市",      "status": "success", "score": 3.5},
        {"key": "phase3",      "label": "III期临床",     "status": "success", "score": 3.0},
        {"key": "phase23",     "label": "II/III期临床",  "status": "warning", "score": 2.5},
        {"key": "phase2",      "label": "II期临床",      "status": "warning", "score": 2.0},
        {"key": "phase12",     "label": "I/II期临床",    "status": "neutral", "score": 1.5},
        {"key": "phase1",      "label": "I期临床",       "status": "neutral", "score": 1.0},
        {"key": "ind",         "label": "申报临床",      "status": "danger",  "score": 0.5},
        {"key": "preclinical", "label": "临床前",        "status": "danger",  "score": 0.1},
    ]

    return {
        "treatment_areas": ta_list,
        "indications": indications,
        "stages": stages,
    }
