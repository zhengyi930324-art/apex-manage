"""backend/db.py — SQLAlchemy 数据库连接与 Session 管理"""
from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import settings


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""


def _is_sqlite() -> bool:
    return settings.database_url.startswith("sqlite")


def _create_engine():
    connect_args = {}
    if _is_sqlite():
        connect_args["check_same_thread"] = False

    db_engine = create_engine(
        settings.database_url,
        future=True,
        pool_pre_ping=True,
        connect_args=connect_args,
    )

    if _is_sqlite():
        @event.listens_for(db_engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return db_engine


engine = _create_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def _ensure_sync_run_columns() -> None:
    inspector = inspect(engine)
    if "sync_runs" not in inspector.get_table_names():
        return

    existing_columns = {column["name"] for column in inspector.get_columns("sync_runs")}
    required_columns = {
        "run_type": "VARCHAR(32) NOT NULL DEFAULT 'local_full_snapshot'",
        "snapshot_date": "VARCHAR(32) NOT NULL DEFAULT ''",
        "source_version_hash": "VARCHAR(128) NOT NULL DEFAULT ''",
        "source_file_count": "INTEGER NOT NULL DEFAULT 0",
        "archive_dir": "VARCHAR(512) NOT NULL DEFAULT ''",
        "ci_row_count": "INTEGER NOT NULL DEFAULT 0",
        "pipeline_row_count": "INTEGER NOT NULL DEFAULT 0",
        "third_file_row_count": "INTEGER NOT NULL DEFAULT 0",
        "files_changed": "BOOLEAN NOT NULL DEFAULT 0",
        "snapshots_written": "BOOLEAN NOT NULL DEFAULT 0",
    }

    with engine.begin() as connection:
        for column_name, column_sql in required_columns.items():
            if column_name in existing_columns:
                continue
            connection.execute(
                text(f"ALTER TABLE sync_runs ADD COLUMN {column_name} {column_sql}")
            )


def _ensure_performance_indexes() -> None:
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_combo_single_target_target_score_drug
            ON combo_single_target_drugs (target, score, drug_name)
        """))


def _ensure_data_integrity_indexes() -> None:
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_combo_business_key
            ON combo_cells (target_a, target_b, indication)
        """))
        connection.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_progress_business_key
            ON progress_entries (drug_id, target, disease)
        """))
        connection.execute(text("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_combo_single_target_business_key
            ON combo_single_target_drugs (drug_id, target, indication)
        """))


def _has_sync_run_foreign_key(table_name: str) -> bool:
    inspector = inspect(engine)
    foreign_keys = inspector.get_foreign_keys(table_name)
    return any(
        foreign_key.get("referred_table") == "sync_runs"
        and foreign_key.get("constrained_columns") == ["sync_run_id"]
        for foreign_key in foreign_keys
    )


def _rebuild_table_with_sync_run_fk(model) -> None:
    table = model.__table__
    sync_runs_table = Base.metadata.tables["sync_runs"]
    columns = [column.name for column in table.columns]

    with engine.begin() as connection:
        rows = connection.execute(
            select(*(table.c[column] for column in columns)).where(
                table.c.sync_run_id.in_(select(sync_runs_table.c.id))
            )
        ).mappings().all()
        table.drop(bind=connection, checkfirst=True)
        table.create(bind=connection, checkfirst=True)
        for index in table.indexes:
            index.create(bind=connection, checkfirst=True)
        if rows:
            connection.execute(table.insert(), [dict(row) for row in rows])


def _ensure_snapshot_foreign_keys(*models) -> None:
    if not _is_sqlite():
        return

    for model in models:
        if _has_sync_run_foreign_key(model.__tablename__):
            continue
        _rebuild_table_with_sync_run_fk(model)


def init_db() -> None:
    """创建缺失表结构。"""
    from models import (  # noqa: F401
        ComboCellRecord,
        ComboCellSnapshotRecord,
        ComboSingleTargetRecord,
        ProgressEntryRecord,
        ProgressEntrySnapshotRecord,
        SourceFileSnapshotRecord,
        SyncRunRecord,
    )

    Base.metadata.create_all(bind=engine)
    _ensure_sync_run_columns()
    _ensure_snapshot_foreign_keys(
        SourceFileSnapshotRecord,
        ComboCellSnapshotRecord,
        ProgressEntrySnapshotRecord,
    )
    _ensure_data_integrity_indexes()
    _ensure_performance_indexes()


def get_db_session():
    """FastAPI request-scoped session dependency."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def session_scope():
    """Script-friendly session context manager."""
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
