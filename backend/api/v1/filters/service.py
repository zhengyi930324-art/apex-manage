"""backend/api/v1/filters/service.py — 组合筛选元数据查询"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.v1.stage_metadata import FILTER_STAGE_OPTIONS
from models import ComboCellRecord


def get_combo_filters(db: Session) -> dict:
    ta_rows = db.scalars(
        select(ComboCellRecord.ta)
        .where(ComboCellRecord.ta != "")
        .distinct()
        .order_by(ComboCellRecord.ta.asc())
    ).all()

    indication_rows = db.execute(
        select(ComboCellRecord.ta, ComboCellRecord.indication)
        .where(ComboCellRecord.ta != "", ComboCellRecord.indication != "")
        .distinct()
        .order_by(ComboCellRecord.ta.asc(), ComboCellRecord.indication.asc())
    ).all()

    indications: dict[str, list[str]] = {}
    for ta, indication in indication_rows:
        indications.setdefault(ta, []).append(indication)

    return {
        "treatment_areas": ta_rows,
        "indications": indications,
        "stages": FILTER_STAGE_OPTIONS,
    }
