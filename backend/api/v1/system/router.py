"""backend/api/v1/system/router.py — 系统状态与同步信息"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from deps import get_db_session
from models import SyncRunRecord

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/status")
def get_system_status(request: Request, db: Session = Depends(get_db_session)):
    latest_sync = db.scalar(
        select(SyncRunRecord)
        .where(SyncRunRecord.status == "success")
        .order_by(SyncRunRecord.finished_at.desc(), SyncRunRecord.id.desc())
        .limit(1)
    )
    latest_runs = db.scalars(
        select(SyncRunRecord)
        .order_by(SyncRunRecord.started_at.desc(), SyncRunRecord.id.desc())
        .limit(10)
    ).all()
    scheduler = getattr(request.app.state, "sync_scheduler", None)

    return {
        "latest_sync": None if latest_sync is None else {
            "id": latest_sync.id,
            "run_type": latest_sync.run_type,
            "trigger_source": latest_sync.trigger_source,
            "status": latest_sync.status,
            "snapshot_date": latest_sync.snapshot_date,
            "started_at": latest_sync.started_at.isoformat() if latest_sync.started_at else None,
            "finished_at": latest_sync.finished_at.isoformat() if latest_sync.finished_at else None,
            "source_version_hash": latest_sync.source_version_hash,
            "source_file_count": latest_sync.source_file_count,
            "archive_dir": latest_sync.archive_dir,
            "ci_update_time": latest_sync.ci_update_time,
            "pipe_data_version": latest_sync.pipe_data_version,
            "ci_row_count": latest_sync.ci_row_count,
            "pipeline_row_count": latest_sync.pipeline_row_count,
            "third_file_row_count": latest_sync.third_file_row_count,
            "combo_count": latest_sync.combo_count,
            "progress_count": latest_sync.progress_count,
            "files_changed": latest_sync.files_changed,
            "snapshots_written": latest_sync.snapshots_written,
        },
        "next_run_at": scheduler.next_run_at.isoformat() if scheduler and scheduler.next_run_at else None,
        "recent_runs": [
            {
                "id": item.id,
                "run_type": item.run_type,
                "trigger_source": item.trigger_source,
                "status": item.status,
                "snapshot_date": item.snapshot_date,
                "started_at": item.started_at.isoformat() if item.started_at else None,
                "finished_at": item.finished_at.isoformat() if item.finished_at else None,
                "source_version_hash": item.source_version_hash,
                "source_file_count": item.source_file_count,
                "combo_count": item.combo_count,
                "progress_count": item.progress_count,
                "files_changed": item.files_changed,
                "snapshots_written": item.snapshots_written,
                "error_message": item.error_message,
            }
            for item in latest_runs
        ],
    }


@router.post("/sync")
async def trigger_sync(request: Request):
    scheduler = getattr(request.app.state, "sync_scheduler", None)
    if scheduler is None:
        raise HTTPException(status_code=503, detail="自动同步任务未启用")

    result = await scheduler.trigger_manual(force=True)
    return result
