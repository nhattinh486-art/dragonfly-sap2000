"""Utilities to read engineering calculation files (Excel, CSV, Word, text)."""
from __future__ import annotations

import csv
import os
from typing import Any


def read_excel_file(path: str, sheet_name: str | None = None, max_rows: int = 500) -> dict[str, Any]:
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=True)
    sheet_names = wb.sheetnames
    targets = [sheet_name] if sheet_name and sheet_name in sheet_names else sheet_names

    sheets_data: dict[str, Any] = {}
    for name in targets:
        ws = wb[name]
        rows = []
        for idx, row in enumerate(ws.iter_rows(values_only=True)):
            if idx >= max_rows:
                break
            if any(cell is not None for cell in row):
                rows.append([_serialize(c) for c in row])
        sheets_data[name] = {
            "total_rows": ws.max_row,
            "total_cols": ws.max_column,
            "non_empty_rows_returned": len(rows),
            "rows": rows,
        }
    wb.close()
    return {
        "file": path,
        "type": "excel",
        "sheets": sheet_names,
        "data": sheets_data,
    }


def read_csv_file(path: str, max_rows: int = 500) -> dict[str, Any]:
    rows = []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        for idx, row in enumerate(reader):
            if idx >= max_rows:
                break
            if any(cell.strip() for cell in row):
                rows.append(row)
    return {
        "file": path,
        "type": "csv",
        "rows_returned": len(rows),
        "rows": rows,
    }


def read_docx_file(path: str) -> dict[str, Any]:
    import docx

    doc = docx.Document(path)
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    tables = []
    for t in doc.tables:
        t_rows = []
        for row in t.rows:
            t_rows.append([cell.text.strip() for cell in row.cells])
        tables.append(t_rows)
    return {
        "file": path,
        "type": "docx",
        "paragraphs": paragraphs,
        "tables": tables,
    }


def read_calculation_file(path: str, sheet_name: str | None = None, max_rows: int = 500) -> dict[str, Any]:
    if not os.path.exists(path):
        raise FileNotFoundError(f"File not found: {path}")
    ext = os.path.splitext(path)[1].lower()
    if ext in (".xlsx", ".xlsm", ".xltx"):
        return read_excel_file(path, sheet_name=sheet_name, max_rows=max_rows)
    if ext == ".csv":
        return read_csv_file(path, max_rows=max_rows)
    if ext == ".docx":
        return read_docx_file(path)
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        content = f.read(50000)
    return {
        "file": path,
        "type": "text",
        "content": content,
    }


def _serialize(val: Any) -> Any:
    if val is None or isinstance(val, (int, float, bool, str)):
        return val
    return str(val)
