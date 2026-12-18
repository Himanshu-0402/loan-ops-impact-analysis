"""Interactive KPI dashboard.  Run:  streamlit run app/dashboard.py
(run `python -m opsimpact.pipeline` first so output/kyc_ops.db exists)."""
import os
import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from opsimpact.db import run_sql  # noqa: E402

DB = Path(os.environ.get("OPS_DB", ROOT / "output" / "kyc_ops.db"))

st.set_page_config(page_title="KYC Ops Pilot Dashboard", layout="wide")
st.title("KYC operations: reminder pilot dashboard")

if not DB.exists():
    st.error("No database yet. Run `python -m opsimpact.pipeline` first.")
    st.stop()

conn = sqlite3.connect(DB)
weekly = run_sql(conn, "weekly_branch_kpis")
ranking = run_sql(conn, "branch_ranking")
conn.close()

with st.sidebar:
    regions = st.multiselect("Region", sorted(weekly["region"].unique()), default=sorted(weekly["region"].unique()))
    group = st.radio("Branches", ["All", "Pilot only", "Control only"])
f = weekly[weekly["region"].isin(regions)]
if group == "Pilot only":
    f = f[f["is_pilot_branch"] == 1]
elif group == "Control only":
    f = f[f["is_pilot_branch"] == 0]
if f.empty:
    st.warning("No branches match the filters.")
    st.stop()

def kpis(d):
    cases = d["cases"].sum()
    sla = d["cases_within_sla"].sum() / cases
    tat = (d["avg_tat_hours"] * d["cases"]).sum() / cases  # case-weighted mean
    return cases, sla, tat

pre_c, pre_sla, pre_tat = kpis(f[f["is_post_launch"] == 0])
post_c, post_sla, post_tat = kpis(f[f["is_post_launch"] == 1])
c1, c2, c3 = st.columns(3)
c1.metric("Cases after launch", f"{post_c:,}", f"{post_c - pre_c:+,} vs before")
c2.metric("Within SLA after launch", f"{post_sla:.1%}", f"{(post_sla - pre_sla) * 100:+.1f} pts")
c3.metric("Avg turnaround (hours)", f"{post_tat:.1f}", f"{post_tat - pre_tat:+.1f}", delta_color="inverse")

trend = (f.assign(grp=f["is_pilot_branch"].map({1: "Pilot", 0: "Control"}))
          .groupby(["week", "grp"])[["cases", "cases_within_sla"]].sum())
trend["sla_rate"] = trend["cases_within_sla"] / trend["cases"]
st.subheader("Weekly SLA rate (pilot launched in week 9)")
st.line_chart(trend["sla_rate"].unstack("grp"))

st.subheader("Branch ranking by SLA change")
st.dataframe(ranking[ranking["branch"].isin(f["branch"].unique())], use_container_width=True, hide_index=True)
