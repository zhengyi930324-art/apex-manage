"""backend/api/v1/progress/service.py — 研发进展业务逻辑"""
from __future__ import annotations
from collections import defaultdict
import string

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import ProgressEntryRecord
from .schemas import ProgressOptionsResponse, ProgressResponse, LaneItem, DrugItem, TargetOption


def _target_index(target: str) -> str:
    if not target:
        return "#"
    first = target[0].upper()
    return first if first in string.ascii_uppercase else "#"


def _build_progress_filters(
    disease: str | None = None,
    ta: list[str] | None = None,
    targets: list[str] | None = None,
    stage_keys: list[str] | None = None,
) -> list:
    filters = []
    if disease:
        filters.append(ProgressEntryRecord.disease == disease)
    if ta:
        filters.append(ProgressEntryRecord.ta.in_(ta))
    if stage_keys:
        filters.append(ProgressEntryRecord.stage_key.in_(stage_keys))
    if targets:
        filters.append(ProgressEntryRecord.target.in_(targets))
    return filters


def list_progress_entries(
    db: Session,
    disease: str | None = None,
    ta: list[str] | None = None,
    targets: list[str] | None = None,
    stage_keys: list[str] | None = None,
) -> list[ProgressEntryRecord]:
    filters = _build_progress_filters(disease, ta, targets, stage_keys)
    return db.scalars(
        select(ProgressEntryRecord)
        .where(*filters)
        .order_by(
            ProgressEntryRecord.target.asc(),
            ProgressEntryRecord.score.desc(),
            ProgressEntryRecord.drug_name.asc(),
        )
    ).all()


def get_landscape(
    db: Session,
    disease: str | None = None,
    ta: list[str] | None = None,
    targets: list[str] | None = None,
    stage_keys: list[str] | None = None,
    page: int = 1,
    page_size: int = 10,
    limit_per_lane: int = 50,
) -> ProgressResponse:
    """
    按治疗领域 / 靶点 / 阶段筛选，返回按靶点分组的泳道视图。
    每条 lane 对应一个靶点，内部药物按最高分值降序排列。
    """
    filters = _build_progress_filters(disease, ta, targets, stage_keys)

    total_lanes = db.scalar(
        select(func.count(func.distinct(ProgressEntryRecord.target))).where(*filters)
    ) or 0
    total_drugs = db.scalar(
        select(func.count(ProgressEntryRecord.id)).where(*filters)
    ) or 0

    if total_lanes == 0:
        return ProgressResponse(
            lanes=[],
            page=page,
            page_size=page_size,
            total=0,
            total_pages=0,
            total_drugs=0,
        )

    total_pages = (total_lanes + page_size - 1) // page_size
    current_page = min(page, total_pages)
    offset = (current_page - 1) * page_size

    page_targets = list(
        db.scalars(
            select(ProgressEntryRecord.target)
            .where(*filters)
            .group_by(ProgressEntryRecord.target)
            .order_by(ProgressEntryRecord.target.asc())
            .offset(offset)
            .limit(page_size)
        )
    )

    if not page_targets:
        return ProgressResponse(
            lanes=[],
            page=current_page,
            page_size=page_size,
            total=total_lanes,
            total_pages=total_pages,
            total_drugs=total_drugs,
        )

    page_rows = db.scalars(
        select(ProgressEntryRecord)
        .where(*filters, ProgressEntryRecord.target.in_(page_targets))
        .order_by(
            ProgressEntryRecord.target.asc(),
            ProgressEntryRecord.score.desc(),
            ProgressEntryRecord.drug_name.asc(),
        )
    ).all()

    drug_totals = {
        target: count
        for target, count in db.execute(
            select(ProgressEntryRecord.target, func.count(ProgressEntryRecord.id))
            .where(*filters, ProgressEntryRecord.target.in_(page_targets))
            .group_by(ProgressEntryRecord.target)
        ).all()
    }

    lanes_map: dict[str, list[ProgressEntryRecord]] = defaultdict(list)
    for row in page_rows:
        lanes_map[row.target].append(row)

    lanes: list[LaneItem] = []
    for target_label in page_targets:
        drug_rows = lanes_map.get(target_label, [])
        sorted_drugs = drug_rows[:limit_per_lane]
        lanes.append(LaneItem(
            target=target_label,
            drug_total=drug_totals.get(target_label, 0),
            drugs=[
                DrugItem(
                    disease=r.disease,
                    drug_name=r.drug_name,
                    drug_name_en=r.drug_name_en,
                    moa=r.moa,
                    originator=r.originator,
                    all_institutions=r.all_institutions,
                    nct_id=r.nct_id,
                    stage_key=r.stage_key,
                    status=r.status,
                    score=r.score,
                    latest_phase_date=r.latest_phase_date,
                )
                for r in sorted_drugs
            ],
        ))

    return ProgressResponse(
        lanes=lanes,
        page=current_page,
        page_size=page_size,
        total=total_lanes,
        total_pages=total_pages,
        total_drugs=total_drugs,
    )


def get_progress_options(
    db: Session,
    disease: str | None = None,
) -> ProgressOptionsResponse:
    diseases = db.scalars(
        select(ProgressEntryRecord.disease)
        .where(ProgressEntryRecord.disease != "")
        .distinct()
        .order_by(ProgressEntryRecord.disease.asc())
    ).all()

    disease_group_rows = db.execute(
        select(ProgressEntryRecord.ta, ProgressEntryRecord.disease)
        .where(
            ProgressEntryRecord.ta != "",
            ProgressEntryRecord.disease != "",
        )
        .distinct()
        .order_by(ProgressEntryRecord.ta.asc(), ProgressEntryRecord.disease.asc())
    ).all()

    disease_groups: dict[str, list[str]] = {}
    for treatment_area, disease_name in disease_group_rows:
        disease_groups.setdefault(treatment_area, []).append(disease_name)

    target_filters = [ProgressEntryRecord.target != ""]
    if disease:
        target_filters.append(ProgressEntryRecord.disease == disease)

    targets = db.scalars(
        select(ProgressEntryRecord.target)
        .where(*target_filters)
        .distinct()
        .order_by(ProgressEntryRecord.target.asc())
    ).all()

    target_options = [
        TargetOption(value=target, label=target, index=_target_index(target))
        for target in targets
    ]
    index_letters = sorted({_target_index(target.label) for target in target_options})

    return ProgressOptionsResponse(
        diseases=diseases,
        disease_groups=disease_groups,
        targets=target_options,
        index_letters=index_letters,
    )
