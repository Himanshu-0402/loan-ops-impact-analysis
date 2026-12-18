"""Build the weekly MIS workbook in one command (what a manual refresh or an Excel macro would do).

Sheets:
  Data        - weekly KPIs per branch straight from SQL (an Excel Table, so formulas can filter it)
  Summary     - per-branch before/after SLA built with live SUMIFS formulas, conditional formatting, a chart
  Impact      - assumptions as input cells; the rupee impact is an Excel formula, so a manager can
                change the penalty and see the answer update without Python
  Statistics  - the test results from Python
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.formatting.rule import ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from .config import ASSUMPTIONS, Assumptions

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(bold=True, color="FFFFFF")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")


def _style_header(ws, row: int, n_cols: int) -> None:
    for c in range(1, n_cols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill, cell.font = HEADER_FILL, HEADER_FONT
        cell.alignment = Alignment(horizontal="center", wrap_text=True)


def _autofit(ws, width: int = 16) -> None:
    for col in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(col)].width = width


def _data_sheet(wb: Workbook, weekly: pd.DataFrame) -> int:
    ws = wb.active
    ws.title = "Data"
    ws.append(list(weekly.columns))
    for row in weekly.itertuples(index=False):
        ws.append([None if pd.isna(v) else v for v in row])
    _style_header(ws, 1, len(weekly.columns))
    ref = f"A1:{get_column_letter(len(weekly.columns))}{len(weekly) + 1}"
    table = Table(displayName="WeeklyKPIs", ref=ref)
    table.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(table)
    ws.freeze_panes = "A2"
    _autofit(ws)
    return len(weekly) + 1


def _summary_sheet(wb: Workbook, weekly: pd.DataFrame, last_row: int) -> None:
    ws = wb.create_sheet("Summary")
    cols = {name: get_column_letter(i + 1) for i, name in enumerate(weekly.columns)}

    def rng(col: str) -> str:
        return f"Data!${cols[col]}$2:${cols[col]}${last_row}"

    headers = ["Branch", "Pilot?", "Cases before", "Within SLA before", "SLA % before",
               "Cases after", "Within SLA after", "SLA % after", "Change (pts)"]
    ws.append(headers)
    _style_header(ws, 1, len(headers))
    branches = weekly[["branch", "is_pilot_branch"]].drop_duplicates().sort_values(
        ["is_pilot_branch", "branch"], ascending=[False, True])
    for r, (branch, pilot) in enumerate(branches.itertuples(index=False), start=2):
        crit = f'{rng("branch")},$A{r},{rng("is_post_launch")}'
        ws.append([
            branch, "Yes" if pilot else "No",
            f"=SUMIFS({rng('cases')},{crit},0)",
            f"=SUMIFS({rng('cases_within_sla')},{crit},0)",
            f"=D{r}/C{r}",
            f"=SUMIFS({rng('cases')},{crit},1)",
            f"=SUMIFS({rng('cases_within_sla')},{crit},1)",
            f"=G{r}/F{r}",
            f"=(H{r}-E{r})*100",
        ])
        for c in "EH":
            ws[f"{c}{r}"].number_format = "0.0%"
        ws[f"I{r}"].number_format = "+0.0;-0.0"
    end = len(branches) + 1
    ws.conditional_formatting.add(
        f"I2:I{end}", ColorScaleRule(start_type="min", start_color="F8696B",
                                     mid_type="num", mid_value=0, mid_color="FFFFFF",
                                     end_type="max", end_color="63BE7B"))
    chart = BarChart()
    chart.title = "SLA % before vs after launch"
    chart.y_axis.title = "Share of cases within SLA"
    chart.y_axis.numFmt = "0%"
    chart.add_data(Reference(ws, min_col=5, min_row=1, max_row=end), titles_from_data=True)
    chart.add_data(Reference(ws, min_col=8, min_row=1, max_row=end), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=end))
    chart.height, chart.width = 9, 22
    ws.add_chart(chart, f"K2")
    ws.freeze_panes = "B2"
    _autofit(ws, 14)
    ws.column_dimensions["A"].width = 18


def _impact_sheet(wb: Workbook, results: dict, a: Assumptions) -> None:
    ws = wb.create_sheet("Impact")
    ws.append(["Input (yellow cells can be edited)", "Value"])
    _style_header(ws, 1, 2)
    rows = [
        ("SLA penalty per breached case (INR)", a.penalty_per_breach_inr),
        ("Escalation hours per breached case", a.escalation_hours_per_breach),
        ("Ops cost per hour (INR)", a.ops_cost_per_hour_inr),
        ("Pilot-branch cases per month", round(results["impact"]["pilot_cases_per_month"], 1)),
        ("SLA rate change from regression (pts)", round(results["did_sla"]["coef"] * 100, 2)),
        ("SLA rate change, 95% CI low (pts)", round(results["did_sla"]["ci_low"] * 100, 2)),
        ("SLA rate change, 95% CI high (pts)", round(results["did_sla"]["ci_high"] * 100, 2)),
    ]
    for label, value in rows:
        ws.append([label, value])
        ws.cell(row=ws.max_row, column=2).fill = INPUT_FILL
    ws.append([])
    ws.append(["Output (formulas)", "Value"])
    _style_header(ws, ws.max_row, 2)
    ws.append(["Value of one avoided breach (INR)", "=B2+B3*B4"])
    ws.append(["Breaches avoided per month", "=B5*B6/100"])
    ws.append(["Impact per month (INR)", "=B12*B11"])
    ws.append(["Impact per month, low (INR)", "=B5*B7/100*B11"])
    ws.append(["Impact per month, high (INR)", "=B5*B8/100*B11"])
    ws.append(["Impact per year (INR)", "=B13*12"])
    for r in range(11, 17):
        ws[f"B{r}"].number_format = "#,##0"
    ws.column_dimensions["A"].width = 42
    ws.column_dimensions["B"].width = 16


def _stats_sheet(wb: Workbook, results: dict) -> None:
    ws = wb.create_sheet("Statistics")
    ws.append(["Test", "Estimate", "95% CI low", "95% CI high", "p-value", "Plain-English reading"])
    _style_header(ws, 1, 6)
    for key, reading in [
        ("t_test", "Avg TAT hours, pilot minus control, after launch"),
        ("z_test", "SLA rate, pilot minus control, after launch"),
        ("did_tat", "Pilot effect on log TAT (DiD); see % row below"),
        ("did_sla", "Pilot effect on SLA rate (DiD), as a share"),
    ]:
        r = results[key]
        ws.append([r.get("name", f"DiD: {r.get('outcome')}"), r.get("estimate", r.get("coef")),
                   r["ci_low"], r["ci_high"], r["p_value"], reading])
    d = results["did_tat"]
    ws.append(["DiD: TAT % change", d["pct_effect"], d["pct_ci_low"], d["pct_ci_high"], d["p_value"],
               "Proportional change in turnaround time caused by the pilot"])
    ws.append(["Parallel trends (pre-period)", None, None, None, results["parallel_trends_p"],
               "High p-value = no evidence pilot and control trended differently before launch"])
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=5):
        for cell in row:
            cell.number_format = "0.0000"
    _autofit(ws, 15)
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["F"].width = 70


def build_workbook(weekly: pd.DataFrame, results: dict, path: str | Path,
                   a: Assumptions = ASSUMPTIONS) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    last_row = _data_sheet(wb, weekly)
    _summary_sheet(wb, weekly, last_row)
    _impact_sheet(wb, results, a)
    _stats_sheet(wb, results)
    wb.move_sheet("Summary", offset=-1)
    wb.active = 0
    wb.save(path)
    return path
