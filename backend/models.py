"""backend/models.py — 数据库存储模型"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from db import Base


class ComboCellRecord(Base):
    __tablename__ = "combo_cells"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_a: Mapped[str] = mapped_column(String(128), nullable=False)
    target_b: Mapped[str] = mapped_column(String(128), nullable=False)
    indication: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    ta: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    stage_key: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    drug_name_cn: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    originator: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    all_institutions: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    nct_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    highest_stage_date: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    __table_args__ = (
        Index("uq_combo_business_key", "target_a", "target_b", "indication", unique=True),
        Index("ix_combo_filters", "ta", "indication", "stage_key"),
        Index("ix_combo_targets", "target_a", "target_b"),
        Index("ix_combo_score", "score"),
    )


class ProgressEntryRecord(Base):
    __tablename__ = "progress_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    target: Mapped[str] = mapped_column(String(128), nullable=False)
    disease: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    drug_name_en: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    moa: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    originator: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    all_institutions: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    nct_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    ta: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    stage_key: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    latest_phase_date: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    __table_args__ = (
        Index("uq_progress_business_key", "drug_id", "target", "disease", unique=True),
        Index("ix_progress_filters", "disease", "stage_key", "target"),
        Index("ix_progress_score", "score"),
    )


class ComboSingleTargetRecord(Base):
    __tablename__ = "combo_single_target_drugs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    drug_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    target: Mapped[str] = mapped_column(String(128), nullable=False)
    indication: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    ta: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    stage_key: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    drug_name_cn: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    originator: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    all_institutions: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    nct_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    highest_stage_date: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    __table_args__ = (
        Index("uq_combo_single_target_business_key", "drug_id", "target", "indication", unique=True),
        Index("ix_combo_single_target_filters", "indication", "target", "stage_key"),
        Index("ix_combo_single_target_ta", "ta", "target"),
        Index("ix_combo_single_target_score", "score"),
        Index("ix_combo_single_target_target_score_drug", "target", "score", "drug_name"),
    )


class SyncRunRecord(Base):
    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_type: Mapped[str] = mapped_column(String(32), nullable=False, default="local_full_snapshot")
    trigger_source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="running")
    snapshot_date: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    source_version_hash: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    source_file_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    archive_dir: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    ci_file_path: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    ci_file_mtime: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    ci_update_time: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    pipe_file_path: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    pipe_file_mtime: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    pipe_data_version: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    ci_row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pipeline_row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    third_file_row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    combo_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    files_changed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    snapshots_written: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False, default="")

    __table_args__ = (
        Index("ix_sync_run_status_finished", "status", "finished_at"),
        Index("ix_sync_run_snapshot_date", "snapshot_date", "started_at"),
    )


class SourceFileSnapshotRecord(Base):
    __tablename__ = "source_file_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sync_run_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("sync_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    file_name: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    source_path: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    object_key: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    etag: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    last_modified: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    file_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    local_archive_path: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_source_file_sync_run", "sync_run_id", "file_type"),
        Index("ix_source_file_content_hash", "file_type", "content_hash"),
    )


class ComboCellSnapshotRecord(Base):
    __tablename__ = "combo_cells_snapshot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sync_run_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("sync_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    target_a: Mapped[str] = mapped_column(String(128), nullable=False)
    target_b: Mapped[str] = mapped_column(String(128), nullable=False)
    indication: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    ta: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    stage_key: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    drug_name_cn: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    originator: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    all_institutions: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    nct_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    highest_stage_date: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    __table_args__ = (
        Index("ix_combo_snapshot_run", "sync_run_id"),
        Index("ix_combo_snapshot_filters", "indication", "target_a", "target_b"),
    )


class ProgressEntrySnapshotRecord(Base):
    __tablename__ = "progress_entries_snapshot"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sync_run_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("sync_runs.id", ondelete="CASCADE"),
        nullable=False,
    )
    snapshot_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    drug_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    target: Mapped[str] = mapped_column(String(128), nullable=False)
    disease: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    drug_name: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    drug_name_en: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    moa: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    originator: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    all_institutions: Mapped[str] = mapped_column(String(512), nullable=False, default="")
    nct_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    ta: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    stage_key: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    latest_phase_date: Mapped[str] = mapped_column(String(64), nullable=False, default="")

    __table_args__ = (
        Index("ix_progress_snapshot_run", "sync_run_id"),
        Index("ix_progress_snapshot_filters", "disease", "target"),
    )
