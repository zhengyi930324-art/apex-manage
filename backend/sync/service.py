"""backend/sync/service.py — parquet 自动同步服务"""
from __future__ import annotations

import errno
import fcntl
import hashlib
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

import pyarrow.parquet as pq
from sqlalchemy import select

from config import settings
from data.loader import load_all
from db import engine, init_db, session_scope
from models import (
    ComboCellRecord,
    ComboCellSnapshotRecord,
    ComboSingleTargetRecord,
    ProgressEntryRecord,
    ProgressEntrySnapshotRecord,
    SourceFileSnapshotRecord,
    SyncRunRecord,
)

LOCK_FILE_PATH = Path(__file__).resolve().parent.parent / "tmp_sync.lock"
STALE_RUN_ERROR_MESSAGE = "同步任务在进程重启或热更新期间中断"
SOURCE_FILE_TYPE_MAP = {
    "pharmcube2harbour_ci_tracking_info_0.parquet": "ci_tracking",
    "pharmcube2harbour_drug_pipeline_info_0.parquet": "drug_pipeline",
    "pharmcube2harbour_clinical_trial_detail_info_0.parquet": "clinical_trial_detail",
}


def _archive_root_dir() -> Path:
    root = Path(settings.sync_archive_dir)
    if root.is_absolute():
        return root
    return (Path(__file__).resolve().parent.parent / root).resolve()


def _file_type_from_name(file_name: str) -> str:
    return SOURCE_FILE_TYPE_MAP.get(file_name, Path(file_name).stem)


def _read_latest_value(file_path: Path, column_name: str) -> str:
    if not file_path.exists():
        return ""

    try:
        table = pq.read_table(file_path, columns=[column_name])
    except Exception:
        return ""

    values = [
        str(value).strip()
        for value in table.column(column_name).to_pylist()
        if str(value or "").strip()
    ]
    return max(values) if values else ""


def _read_first_available_value(file_path: Path, column_names: list[str]) -> str:
    for column_name in column_names:
        value = _read_latest_value(file_path, column_name)
        if value:
            return value
    return ""


def _read_row_count(file_path: Path) -> int:
    if not file_path.exists():
        return 0

    try:
        return pq.ParquetFile(file_path).metadata.num_rows
    except Exception:
        return 0


def _hash_file(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as file_obj:
        while True:
            chunk = file_obj.read(1024 * 1024)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def _discover_source_files() -> list[dict[str, Any]]:
    data_dir = Path(settings.data_dir)
    files: list[dict[str, Any]] = []

    for file_path in sorted(data_dir.glob("*.parquet")):
        files.append(
            {
                "file_type": _file_type_from_name(file_path.name),
                "file_name": file_path.name,
                "source_path": str(file_path.resolve()),
                "object_key": file_path.name,
                "etag": "",
                "last_modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
                "file_size": file_path.stat().st_size,
                "row_count": _read_row_count(file_path),
                "content_hash": _hash_file(file_path),
                "local_archive_path": "",
            }
        )

    return files


def _source_version_hash(files: list[dict[str, Any]]) -> str:
    digest_source = "|".join(
        f"{item['file_type']}:{item['content_hash']}"
        for item in sorted(files, key=lambda value: value["file_type"])
    )
    return hashlib.sha256(digest_source.encode("utf-8")).hexdigest() if digest_source else ""


def _build_sync_snapshot() -> dict[str, Any]:
    data_dir = Path(settings.data_dir)
    files = _discover_source_files()
    ci_path = data_dir / "pharmcube2harbour_ci_tracking_info_0.parquet"
    pipe_path = data_dir / "pharmcube2harbour_drug_pipeline_info_0.parquet"
    third_path = data_dir / "pharmcube2harbour_clinical_trial_detail_info_0.parquet"

    return {
        "snapshot_date": datetime.utcnow().date().isoformat(),
        "source_version_hash": _source_version_hash(files),
        "source_file_count": len(files),
        "files": files,
        "ci_file_path": str(ci_path.resolve()) if ci_path.exists() else "",
        "ci_file_mtime": datetime.fromtimestamp(ci_path.stat().st_mtime).isoformat() if ci_path.exists() else "",
        "ci_update_time": _read_latest_value(ci_path, "update_time"),
        "pipe_file_path": str(pipe_path.resolve()) if pipe_path.exists() else "",
        "pipe_file_mtime": datetime.fromtimestamp(pipe_path.stat().st_mtime).isoformat() if pipe_path.exists() else "",
        "pipe_data_version": _read_first_available_value(pipe_path, ["data_version", "update_time"]),
        "ci_row_count": _read_row_count(ci_path),
        "pipeline_row_count": _read_row_count(pipe_path),
        "third_file_row_count": _read_row_count(third_path),
    }


def build_sync_snapshot() -> dict[str, Any]:
    return _build_sync_snapshot()


def _latest_finished_sync() -> Optional[dict[str, Any]]:
    with session_scope() as session:
        latest_sync = session.scalar(
            select(SyncRunRecord)
            .where(SyncRunRecord.status.in_(("success", "skipped")))
            .order_by(SyncRunRecord.finished_at.desc(), SyncRunRecord.id.desc())
            .limit(1)
        )
        if latest_sync is None:
            return None

        return {
            "source_version_hash": latest_sync.source_version_hash,
            "ci_file_mtime": latest_sync.ci_file_mtime,
            "ci_update_time": latest_sync.ci_update_time,
        }


def _mark_stale_running_runs() -> None:
    stale_before = datetime.utcnow() - timedelta(
        seconds=max(settings.auto_sync_stale_seconds, 30)
    )
    finished_at = datetime.utcnow()
    with session_scope() as session:
        stale_runs = session.scalars(
            select(SyncRunRecord).where(
                SyncRunRecord.status == "running",
                SyncRunRecord.started_at < stale_before,
            )
        )
        for sync_run in stale_runs:
            sync_run.status = "failed"
            sync_run.finished_at = finished_at
            sync_run.error_message = STALE_RUN_ERROR_MESSAGE


def _try_acquire_file_lock():
    LOCK_FILE_PATH.touch(exist_ok=True)
    lock_file = LOCK_FILE_PATH.open("r+")

    try:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock_file
    except OSError as error:
        lock_file.close()
        if error.errno in {errno.EACCES, errno.EAGAIN}:
            return None
        raise


def has_snapshot_changed(snapshot: dict[str, Any]) -> bool:
    latest_sync = _latest_finished_sync()
    if latest_sync is None:
        return True

    return latest_sync["source_version_hash"] != snapshot["source_version_hash"]


def needs_initial_sync() -> bool:
    init_db()
    if _latest_finished_sync() is None:
        return True

    with session_scope() as session:
        has_combo = session.scalar(select(ComboCellRecord.id).limit(1)) is not None
        has_progress = session.scalar(select(ProgressEntryRecord.id).limit(1)) is not None
        return not has_combo or not has_progress


def _archive_source_files(sync_run_id: int, files: list[dict[str, Any]]) -> str:
    archive_root = _archive_root_dir()
    archive_root.mkdir(parents=True, exist_ok=True)
    run_dir = archive_root / f"{datetime.utcnow().strftime('%Y%m%dT%H%M%S')}_run_{sync_run_id}"
    run_dir.mkdir(parents=True, exist_ok=True)

    for item in files:
        source_path = Path(item["source_path"])
        target_path = run_dir / item["file_name"]
        shutil.copy2(source_path, target_path)
        item["local_archive_path"] = str(target_path.resolve())

    return str(run_dir.resolve())


def _build_source_file_payload(sync_run_id: int, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    created_at = datetime.utcnow()
    return [
        {
            "sync_run_id": sync_run_id,
            "file_type": item["file_type"],
            "file_name": item["file_name"],
            "source_path": item["source_path"],
            "object_key": item["object_key"],
            "etag": item["etag"],
            "last_modified": item["last_modified"],
            "file_size": item["file_size"],
            "row_count": item["row_count"],
            "content_hash": item["content_hash"],
            "local_archive_path": item["local_archive_path"],
            "created_at": created_at,
        }
        for item in files
    ]


def _build_combo_payload(dataset) -> list[dict[str, Any]]:
    return [
        {
            "target_a": item.target_a,
            "target_b": item.target_b,
            "indication": item.indication,
            "ta": item.ta,
            "stage_key": item.stage_key,
            "status": item.status,
            "score": item.score,
            "drug_name_cn": item.drug_name_cn,
            "drug_name": item.drug_name,
            "originator": item.originator,
            "all_institutions": item.all_institutions,
            "nct_id": item.nct_id,
            "highest_stage_date": item.highest_stage_date,
        }
        for item in dataset.combo_cells
    ]


def _build_progress_payload(dataset) -> list[dict[str, Any]]:
    progress_payload: list[dict[str, Any]] = []
    for item in dataset.progress_rows:
        targets = item.targets or [""]
        diseases = item.diseases or [""]
        ta_value = ",".join(item.ta_list)

        for target in targets:
            for disease in diseases:
                progress_payload.append(
                    {
                        "drug_id": item.drug_id,
                        "target": target,
                        "disease": disease,
                        "drug_name": item.drug_name,
                        "drug_name_en": item.drug_name_en,
                        "moa": item.moa,
                        "originator": item.originator,
                        "all_institutions": item.all_institutions,
                        "nct_id": item.nct_ids_by_disease.get(disease, ""),
                        "ta": ta_value,
                        "stage_key": item.stage_key,
                        "status": item.status,
                        "score": item.score,
                        "latest_phase_date": item.latest_phase_date,
                    }
                )
    return progress_payload


def _build_combo_single_target_payload(dataset) -> list[dict[str, Any]]:
    return [
        {
            "drug_id": item.drug_id,
            "target": item.target,
            "indication": item.indication,
            "ta": item.ta,
            "stage_key": item.stage_key,
            "status": item.status,
            "score": item.score,
            "drug_name_cn": item.drug_name_cn,
            "drug_name": item.drug_name,
            "originator": item.originator,
            "all_institutions": item.all_institutions,
            "nct_id": item.nct_id,
            "highest_stage_date": item.highest_stage_date,
        }
        for item in dataset.combo_single_target_drugs
    ]


def _build_snapshot_payload(
    sync_run_id: int,
    snapshot_at: datetime,
    payload: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    return [
        {
            **item,
            "sync_run_id": sync_run_id,
            "snapshot_at": snapshot_at,
        }
        for item in payload
    ]


def _sync_run_base_fields(snapshot: dict[str, Any]) -> dict[str, Any]:
    return {
        "run_type": "local_full_snapshot",
        "snapshot_date": snapshot["snapshot_date"],
        "source_version_hash": snapshot["source_version_hash"],
        "source_file_count": snapshot["source_file_count"],
        "ci_file_path": snapshot["ci_file_path"],
        "ci_file_mtime": snapshot["ci_file_mtime"],
        "ci_update_time": snapshot["ci_update_time"],
        "pipe_file_path": snapshot["pipe_file_path"],
        "pipe_file_mtime": snapshot["pipe_file_mtime"],
        "pipe_data_version": snapshot["pipe_data_version"],
        "ci_row_count": snapshot["ci_row_count"],
        "pipeline_row_count": snapshot["pipeline_row_count"],
        "third_file_row_count": snapshot["third_file_row_count"],
    }


def execute_sync(trigger_source: str = "manual", force: bool = False) -> dict[str, object]:
    init_db()
    _mark_stale_running_runs()
    snapshot = _build_sync_snapshot()
    files_changed = has_snapshot_changed(snapshot)
    lock_file = _try_acquire_file_lock()

    if lock_file is None:
        with session_scope() as session:
            sync_run = SyncRunRecord(
                trigger_source=trigger_source,
                status="skipped",
                started_at=datetime.utcnow(),
                finished_at=datetime.utcnow(),
                error_message="已有同步任务在运行，当前任务已跳过",
                files_changed=False,
                snapshots_written=False,
                **_sync_run_base_fields(snapshot),
            )
            session.add(sync_run)
            session.flush()
            run_id = sync_run.id
            return {
                "run_id": run_id,
                "status": "skipped",
                "combo_count": 0,
                "progress_count": 0,
                "files_changed": False,
            }

    sync_run_id: Optional[int] = None
    try:
        with session_scope() as session:
            sync_run = SyncRunRecord(
                trigger_source=trigger_source,
                status="running",
                started_at=datetime.utcnow(),
                files_changed=files_changed,
                snapshots_written=False,
                **_sync_run_base_fields(snapshot),
            )
            session.add(sync_run)
            session.flush()
            sync_run_id = sync_run.id

        archive_dir = _archive_source_files(sync_run_id, snapshot["files"])
        source_file_payload = _build_source_file_payload(sync_run_id, snapshot["files"])

        if not force and not files_changed:
            with session_scope() as session:
                if source_file_payload:
                    session.bulk_insert_mappings(SourceFileSnapshotRecord, source_file_payload)

                sync_run = session.get(SyncRunRecord, sync_run_id)
                if sync_run:
                    sync_run.status = "skipped"
                    sync_run.finished_at = datetime.utcnow()
                    sync_run.archive_dir = archive_dir
                    sync_run.snapshots_written = False

            return {
                "run_id": sync_run_id,
                "status": "skipped",
                "combo_count": 0,
                "progress_count": 0,
                "files_changed": False,
            }

        dataset = load_all(settings.data_dir)
        combo_payload = _build_combo_payload(dataset)
        progress_payload = _build_progress_payload(dataset)
        combo_single_target_payload = _build_combo_single_target_payload(dataset)
        snapshot_at = datetime.utcnow()
        combo_snapshot_payload = _build_snapshot_payload(sync_run_id, snapshot_at, combo_payload)
        progress_snapshot_payload = _build_snapshot_payload(sync_run_id, snapshot_at, progress_payload)

        ComboCellRecord.__table__.drop(bind=engine, checkfirst=True)
        ComboSingleTargetRecord.__table__.drop(bind=engine, checkfirst=True)
        ProgressEntryRecord.__table__.drop(bind=engine, checkfirst=True)
        ComboCellRecord.__table__.create(bind=engine, checkfirst=True)
        ComboSingleTargetRecord.__table__.create(bind=engine, checkfirst=True)
        ProgressEntryRecord.__table__.create(bind=engine, checkfirst=True)

        with session_scope() as session:
            if combo_payload:
                session.bulk_insert_mappings(ComboCellRecord, combo_payload)
            if combo_single_target_payload:
                session.bulk_insert_mappings(ComboSingleTargetRecord, combo_single_target_payload)
            if progress_payload:
                session.bulk_insert_mappings(ProgressEntryRecord, progress_payload)
            if combo_snapshot_payload:
                session.bulk_insert_mappings(ComboCellSnapshotRecord, combo_snapshot_payload)
            if progress_snapshot_payload:
                session.bulk_insert_mappings(ProgressEntrySnapshotRecord, progress_snapshot_payload)
            if source_file_payload:
                session.bulk_insert_mappings(SourceFileSnapshotRecord, source_file_payload)

            sync_run = session.get(SyncRunRecord, sync_run_id)
            if sync_run:
                sync_run.status = "success"
                sync_run.finished_at = snapshot_at
                sync_run.archive_dir = archive_dir
                sync_run.combo_count = len(combo_payload)
                sync_run.progress_count = len(progress_payload)
                sync_run.snapshots_written = True

        return {
            "run_id": sync_run_id,
            "status": "success",
            "combo_count": len(combo_payload),
            "progress_count": len(progress_payload),
            "files_changed": files_changed,
        }
    except Exception as error:
        with session_scope() as session:
            sync_run = session.get(SyncRunRecord, sync_run_id)
            if sync_run:
                sync_run.status = "failed"
                sync_run.finished_at = datetime.utcnow()
                sync_run.error_message = str(error)
        raise
    finally:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
        lock_file.close()
