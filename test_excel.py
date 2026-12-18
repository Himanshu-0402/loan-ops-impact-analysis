from openpyxl import load_workbook

from opsimpact.db import run_sql
from opsimpact.excel_report import build_workbook
from opsimpact.pipeline import analyse


def test_workbook_structure(tmp_path, conn, cases):
    weekly = run_sql(conn, "weekly_branch_kpis")
    path = build_workbook(weekly, analyse(cases), tmp_path / "mis.xlsx")
    wb = load_workbook(path)
    assert wb.sheetnames == ["Summary", "Data", "Impact", "Statistics"]

    data = wb["Data"]
    assert data.max_row == len(weekly) + 1
    assert "WeeklyKPIs" in data.tables

    summary = wb["Summary"]
    assert summary.max_row == 13            # header + 12 branches
    assert summary["C2"].value.startswith("=SUMIFS(")
    assert summary["E2"].value == "=D2/C2"
    assert len(summary._charts) == 1
    assert summary.conditional_formatting  # colour scale on the change column

    impact = wb["Impact"]
    assert impact["B11"].value == "=B2+B3*B4"
    assert impact["B13"].value == "=B12*B11"
