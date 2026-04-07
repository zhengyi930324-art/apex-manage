"""backend/import_parquet.py — 将 parquet 数据导入数据库"""
from __future__ import annotations

from sync.service import execute_sync


def main() -> None:
    print("[import] 开始读取 parquet 并导入数据库...")
    result = execute_sync(trigger_source="manual", force=True)
    print(f"[import] 导入完成：{result}")


if __name__ == "__main__":
    main()
