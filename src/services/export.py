"""导出工具（P6/N6）：关键词/报表导出为 xlsx（openpyxl 可选，缺则 CSV 回退）。"""
from __future__ import annotations

from typing import Any, Dict, List


def export_rows(rows: List[Dict[str, Any]], filename: str = "export") -> Dict[str, Any]:
    """将行数据导出为 xlsx；无 openpyxl 时回退 CSV 文本。返回 {format, content, filename}。"""
    headers = list(rows[0].keys()) if rows else ["col"]
    try:
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(headers)
        for r in rows:
            ws.append([r.get(h, "") for h in headers])
        import io

        buf = io.BytesIO()
        wb.save(buf)
        return {"format": "xlsx", "content": buf.getvalue(), "filename": f"{filename}.xlsx"}
    except Exception:
        # CSV 回退
        import csv
        import io

        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=headers)
        w.writeheader()
        for r in rows:
            w.writerow(r)
        return {"format": "csv", "content": buf.getvalue(), "filename": f"{filename}.csv"}
