"""backend/api/v1/query_utils.py — API query 参数辅助工具"""

from __future__ import annotations


def parse_multi_query(values: list[str] | None) -> list[str]:
    if not values:
        return []

    parsed: list[str] = []
    for value in values:
        if not value:
            continue
        parsed.extend(item.strip() for item in value.split(",") if item.strip())
    return parsed
