"""
engine/report.py
Populate the provided report_template.xlsx with computed figures. The Source
column carries the graph path and the doc/page citation, so the spreadsheet
itself is traceable. Writes a fresh copy; never mutates the template.
"""
from __future__ import annotations

from pathlib import Path
import openpyxl

from .reconcile import FIGURE_TO_METRIC


def write_report(figures: list[dict], template_path: str | Path,
                 out_path: str | Path) -> Path:
    by_name = {f["figure"]: f for f in figures}
    wb = openpyxl.load_workbook(template_path)
    ws = wb.worksheets[0]

    # map metric label -> row index in the template
    metric_row = {}
    for i, row in enumerate(ws.iter_rows(values_only=True), start=1):
        if row and row[1] is not None and i > 1:
            metric_row[str(row[1])] = i

    for fig_name, metric in FIGURE_TO_METRIC:
        f = by_name.get(fig_name)
        r = metric_row.get(metric)
        if f is None or r is None:
            continue
        cit = f.get("citation") or {}
        source = ""
        if f.get("graph_path"):
            source = f"{f['graph_path']}  |  {cit.get('source_doc')} p{cit.get('page')} "\
                     f"({cit.get('chunk_id')})"
        ws.cell(row=r, column=3, value=f.get("value"))           # Value
        ws.cell(row=r, column=4, value=f.get("limit"))           # Limit
        ws.cell(row=r, column=5, value=f.get("utilization"))     # Utilization
        ws.cell(row=r, column=6, value=f.get("status"))          # Status
        ws.cell(row=r, column=7, value=source)                   # Source

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_path)
    return out_path
