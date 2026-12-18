import pandas as pd

from opsimpact.config import ASSUMPTIONS
from opsimpact.db import run_sql


def test_weekly_kpis_match_pandas(conn, cases):
    weekly = run_sql(conn, "weekly_branch_kpis")
    assert len(weekly) == cases.groupby(["branch", "week"]).ngroups
    assert weekly["cases"].sum() == len(cases)

    # recompute one branch-week in pandas and compare
    row = weekly.iloc[5]
    sub = cases[(cases["branch"] == row["branch"]) & (cases["week"] == row["week"])]
    assert row["cases"] == len(sub)
    assert row["cases_within_sla"] == (sub["tat_hours"] <= ASSUMPTIONS.sla_hours).sum()
    assert abs(row["avg_tat_hours"] - sub["tat_hours"].mean()) < 0.01


def test_rolling_average_and_lag(conn):
    weekly = run_sql(conn, "weekly_branch_kpis")
    b = weekly[weekly["branch"] == "Noida-1"].sort_values("week").reset_index(drop=True)
    expected = b["sla_rate"].rolling(4, min_periods=1).mean()
    assert ((b["sla_rate_4wk_avg"] - expected).abs() < 1e-3).all()
    assert pd.isna(b.loc[0, "tat_change_vs_last_week"])  # no previous week for week 1
    assert abs(b.loc[1, "tat_change_vs_last_week"] - (b.loc[1, "avg_tat_hours"] - b.loc[0, "avg_tat_hours"])) < 0.011


def test_branch_ranking(conn):
    ranking = run_sql(conn, "branch_ranking")
    assert len(ranking) == 12
    assert ranking["sla_rate_change"].is_monotonic_decreasing
    assert ranking["rank_pre"].min() == 1 and ranking["rank_pre"].max() <= 12
    assert ranking["rank_post"].min() == 1
    # pilot branches should dominate the top of the "most improved" list
    assert ranking.head(6)["is_pilot_branch"].sum() >= 5


def test_two_by_two_covers_all_cases(conn, cases):
    t = run_sql(conn, "pilot_vs_control")
    assert len(t) == 4
    assert t["cases"].sum() == len(cases)
