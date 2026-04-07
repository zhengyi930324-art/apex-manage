"""backend/api/v1/export_utils.py — Excel 导出通用工具"""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from urllib.parse import quote

from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font


def build_excel_response(
    *,
    sheet_name: str,
    headers: list[str],
    rows: list[list[str | int | float]],
    filename_prefix: str = "Apex靶点分析",
) -> StreamingResponse:
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet_name
    worksheet.freeze_panes = "A2"

    worksheet.append(headers)
    for cell in worksheet[1]:
        cell.font = Font(bold=True)

    for row in rows:
        worksheet.append(row)

    for column_cells in worksheet.columns:
        values = [len(str(cell.value or "")) for cell in column_cells]
        worksheet.column_dimensions[column_cells[0].column_letter].width = min(max(values, default=12) + 2, 40)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{filename_prefix}_{timestamp}.xlsx"
    encoded_filename = quote(filename)

    headers_map = {
        "Content-Disposition": (
            f"attachment; filename=apex_export_{timestamp}.xlsx; "
            f"filename*=UTF-8''{encoded_filename}"
        ),
    }
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers_map,
    )
