"""backend/api/v1/combo/service.py — 组合矩阵业务逻辑"""
from __future__ import annotations
from sqlalchemy import func, select, union_all
from sqlalchemy.orm import Session

from models import ComboCellRecord, ComboSingleTargetRecord
from .schemas import (
    CellItem,
    MatrixResponse,
    TargetHighlightDrugItem,
    TargetHighlightItem,
    TargetItem,
)


def _build_matrix_filters(
    treatment_areas: list[str] | None = None,
    indications: list[str] | None = None,
    stage_keys: list[str] | None = None,
) -> tuple[list, list]:
    filters = []
    if treatment_areas:
        filters.append(ComboCellRecord.ta.in_(treatment_areas))
    if indications:
        filters.append(ComboCellRecord.indication.in_(indications))

    stage_filters = list(filters)
    if stage_keys:
        stage_filters.append(ComboCellRecord.stage_key.in_(stage_keys))

    return filters, stage_filters


def list_matrix_cells(
    db: Session,
    treatment_areas: list[str] | None = None,
    indications: list[str] | None = None,
    stage_keys: list[str] | None = None,
) -> list[ComboCellRecord]:
    _, stage_filters = _build_matrix_filters(treatment_areas, indications, stage_keys)
    return db.scalars(
        select(ComboCellRecord)
        .where(*stage_filters)
        .order_by(
            ComboCellRecord.score.desc(),
            ComboCellRecord.target_a.asc(),
            ComboCellRecord.target_b.asc(),
        )
    ).all()


def _build_target_highlight_filters(
    treatment_areas: list[str] | None = None,
    indications: list[str] | None = None,
    stage_keys: list[str] | None = None,
) -> list:
    filters = []
    if treatment_areas:
        filters.append(ComboSingleTargetRecord.ta.in_(treatment_areas))
    if indications:
        filters.append(ComboSingleTargetRecord.indication.in_(indications))
    if stage_keys:
        filters.append(ComboSingleTargetRecord.stage_key.in_(stage_keys))
    return filters


def _build_target_highest_score_map(cells: list[ComboCellRecord]) -> dict[str, float]:
    target_scores: dict[str, float] = {}
    for cell in cells:
        current_score_a = target_scores.get(cell.target_a, -1)
        current_score_b = target_scores.get(cell.target_b, -1)
        if cell.score > current_score_a:
            target_scores[cell.target_a] = cell.score
        if cell.score > current_score_b:
            target_scores[cell.target_b] = cell.score
    return target_scores


def _build_target_highlights(
    db: Session,
    ordered_targets: list[str],
    target_highest_scores: dict[str, float],
    treatment_areas: list[str] | None = None,
    indications: list[str] | None = None,
    stage_keys: list[str] | None = None,
) -> list[TargetHighlightItem]:
    if not ordered_targets:
        return []

    filters = _build_target_highlight_filters(treatment_areas, indications, stage_keys)
    highest_score_subquery = (
        select(
            ComboSingleTargetRecord.target.label("target"),
            func.max(ComboSingleTargetRecord.score).label("highest_score"),
        )
        .where(*filters, ComboSingleTargetRecord.target.in_(ordered_targets))
        .group_by(ComboSingleTargetRecord.target)
        .subquery()
    )
    single_target_rows = db.scalars(
        select(ComboSingleTargetRecord)
        .join(
            highest_score_subquery,
            (ComboSingleTargetRecord.target == highest_score_subquery.c.target)
            & (ComboSingleTargetRecord.score == highest_score_subquery.c.highest_score),
        )
        .where(*filters, ComboSingleTargetRecord.target.in_(ordered_targets))
        .order_by(
            ComboSingleTargetRecord.target.asc(),
            ComboSingleTargetRecord.drug_name.asc(),
        )
    ).all()

    rows_by_target: dict[str, list[ComboSingleTargetRecord]] = {}
    for row in single_target_rows:
        rows_by_target.setdefault(row.target, []).append(row)

    highlights: list[TargetHighlightItem] = []
    for target in ordered_targets:
        target_rows = rows_by_target.get(target, [])
        if not target_rows:
            continue

        combo_score = target_highest_scores.get(target)
        single_max_score = max(row.score for row in target_rows)

        # 仅当单靶点最高分严格大于组合最高分时，才认为该靶点的最高阶段来自单靶点药品
        if combo_score is not None and single_max_score <= combo_score:
            continue

        matched_rows = [
            row for row in target_rows
            if abs(row.score - single_max_score) < 1e-9
        ]
        if not matched_rows:
            continue

        highlights.append(
            TargetHighlightItem(
                target=target,
                score=single_max_score,
                drugs=[
                    TargetHighlightDrugItem(
                        drug_name_cn=row.drug_name_cn,
                        drug_name=row.drug_name,
                        stage_key=row.stage_key,
                        originator=row.originator,
                        all_institutions=row.all_institutions,
                        nct_id=row.nct_id,
                        highest_stage_date=row.highest_stage_date,
                        score=row.score,
                    )
                    for row in matched_rows
                ],
            )
        )

    return highlights


def get_matrix(
    db: Session,
    treatment_areas: list[str] | None = None,
    indications: list[str] | None = None,
    stage_keys: list[str] | None = None,
    hide_no_combo: bool = False,
) -> MatrixResponse:
    """
    按筛选条件过滤 ComboCell，返回矩阵数据：
      - targets: 所有出现过的靶点（行列共用，对称矩阵）
      - cells:   过滤后的 cell 列表
    """
    filters, stage_filters = _build_matrix_filters(treatment_areas, indications, stage_keys)

    target_source_filters = stage_filters if hide_no_combo else filters

    ordered_target_rows = union_all(
        select(
            ComboCellRecord.target_a.label("target"),
            ComboCellRecord.score.label("score"),
        )
        .where(*target_source_filters, ComboCellRecord.target_a != ""),
        select(
            ComboCellRecord.target_b.label("target"),
            ComboCellRecord.score.label("score"),
        )
        .where(*target_source_filters, ComboCellRecord.target_b != ""),
    ).subquery()

    ordered_targets = list(
        db.scalars(
            select(ordered_target_rows.c.target)
            .group_by(ordered_target_rows.c.target)
            .order_by(
                func.max(ordered_target_rows.c.score).desc(),
                ordered_target_rows.c.target.asc(),
            )
        )
    )

    if not ordered_targets:
        return MatrixResponse(
            targets=[],
            cells=[],
            target_highlights=[],
            total_targets=0,
        )

    cells = db.scalars(
        select(ComboCellRecord)
        .where(
            *stage_filters,
            ComboCellRecord.target_a.in_(ordered_targets),
            ComboCellRecord.target_b.in_(ordered_targets),
        )
        .order_by(
            ComboCellRecord.score.desc(),
            ComboCellRecord.target_a.asc(),
            ComboCellRecord.target_b.asc(),
        )
    ).all()
    target_highest_scores = _build_target_highest_score_map(cells)
    target_highlights = _build_target_highlights(
        db=db,
        ordered_targets=ordered_targets,
        target_highest_scores=target_highest_scores,
        treatment_areas=treatment_areas,
        indications=indications,
        stage_keys=stage_keys,
    )

    return MatrixResponse(
        targets=[TargetItem(key=t, label=t) for t in ordered_targets],
        cells=[
            CellItem(
                target_a=c.target_a,
                target_b=c.target_b,
                indication=c.indication,
                ta=c.ta,
                stage_key=c.stage_key,
                status=c.status,
                score=c.score,
                drug_name_cn=c.drug_name_cn,
                drug_name=c.drug_name,
                originator=c.originator,
                all_institutions=c.all_institutions,
                nct_id=c.nct_id,
                highest_stage_date=c.highest_stage_date,
            )
            for c in cells
        ],
        target_highlights=target_highlights,
        total_targets=len(ordered_targets),
    )
