"""Run the whole analysis end to end:  python -m opsimpact.pipeline

generate data -> SQLite -> SQL KPIs -> statistical tests -> rupee impact -> Excel MIS -> findings.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .config import ASSUMPTIONS
from .db import load_cases, run_sql
from .excel_report import build_workbook
from .generate import generate_cases
from .impact import estimate_impact
from .stats import diff_in_diff, parallel_trends_check, two_proportion_z_test, welch_t_test


def analyse(df):
    df = df.assign(within_sla=(df["tat_hours"] <= ASSUMPTIONS.sla_hours).astype(int))
    post = df[df["is_post_launch"] == 1]
    pilot, control = post[post["is_pilot_branch"] == 1], post[post["is_pilot_branch"] == 0]

    t = welch_t_test(pilot["tat_hours"], control["tat_hours"])
    z = two_proportion_z_test(pilot["within_sla"].sum(), len(pilot),
                              control["within_sla"].sum(), len(control))
    did_tat = diff_in_diff(df, "tat_hours", log_outcome=True)
    did_sla = diff_in_diff(df, "within_sla")
    impact = estimate_impact(df, did_sla)
    return {
        "t_test": t.as_dict(),
        "z_test": z.as_dict(),
        "did_tat": did_tat.as_dict(),
        "did_sla": did_sla.as_dict(),
        "parallel_trends_p": parallel_trends_check(df),
        "impact": impact.as_dict(),
    }


def inr(value: float) -> str:
    """Indian digit grouping: 3214103 -> '₹32,14,103'."""
    sign, n = ("-" if value < 0 else ""), f"{abs(value):.0f}"
    head, tail = n[:-3], n[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return f"{sign}₹" + ",".join(groups + [tail])


def fmt_p(p: float) -> str:
    return "< 0.001" if p < 0.001 else f"{p:.3f}"


def findings_markdown(results: dict, two_by_two) -> str:
    d, s, i = results["did_tat"], results["did_sla"], results["impact"]
    table = two_by_two.to_markdown(index=False) if hasattr(two_by_two, "to_markdown") else ""
    return f"""# Findings: KYC reminder pilot

**Headline:** the reminder pilot cut KYC turnaround time by **{-d['pct_effect']:.1%}**
(95% CI {-d['pct_ci_high']:.1%} to {-d['pct_ci_low']:.1%}) and raised the share of cases closed within
the {ASSUMPTIONS.sla_hours:.0f}-hour SLA by **{s['coef']*100:.1f} points**
(95% CI {s['ci_low']*100:.1f} to {s['ci_high']*100:.1f}). That is about
**{i['breaches_avoided_per_month']:,.0f} fewer SLA breaches a month**, worth roughly
**{inr(i['inr_per_month'])} a month** ({inr(i['inr_per_month_low'])} to {inr(i['inr_per_month_high'])}),
or {inr(i['inr_per_month'] * 12)} a year across the 6 pilot branches.

**Recommendation:** roll the reminders out to the 6 control branches, and keep tracking SLA weekly
for a month to confirm the gain holds.

## Before vs after, pilot vs control

{table}

## How sure are we?

* **Difference-in-differences** compares the change in pilot branches with the change in control
  branches over the same weeks, so seasonality and branch differences cancel out. p-value for TAT:
  {fmt_p(d['p_value'])}; for SLA rate: {fmt_p(s['p_value'])}. Standard errors are clustered by branch.
  With only 12 branches the cluster count is small, so treat the exact p-values as rough; the
  effect is still far from zero.
* **Parallel trends check:** before launch, pilot and control branches moved together
  (p = {results['parallel_trends_p']:.2f}; a high value means no evidence they diverged).
* **Simple tests after launch** (these ignore pre-existing branch differences, so they are a sanity
  check, not the main result): Welch t-test on TAT, difference {results['t_test']['estimate']:.1f} hours
  (p {fmt_p(results['t_test']['p_value'])}); z-test on SLA rate, difference
  {results['z_test']['estimate']*100:.1f} points (p {fmt_p(results['z_test']['p_value'])}).

## Assumptions behind the rupee figure

* SLA penalty {inr(ASSUMPTIONS.penalty_per_breach_inr)} per breached case, plus
  {ASSUMPTIONS.escalation_hours_per_breach} hours of manual escalation at {inr(ASSUMPTIONS.ops_cost_per_hour_inr)}/hour,
  so each avoided breach is worth {inr(i['inr_per_breach'])}.
* Pilot branches handle about {i['pilot_cases_per_month']:,.0f} cases a month.
* Change these in `opsimpact/config.py`, or in the yellow cells of the Impact sheet in the workbook.

*The data is synthetic (seeded, see `opsimpact/generate.py`), so the numbers show the method, not a real company.*
"""


def main(argv=None) -> dict:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="output", help="output folder")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    df = generate_cases(seed=args.seed)
    df.to_csv(out / "cases.csv", index=False)
    db_path = out / "kyc_ops.db"
    db_path.unlink(missing_ok=True)
    conn = load_cases(df, db_path)
    weekly = run_sql(conn, "weekly_branch_kpis")
    ranking = run_sql(conn, "branch_ranking")
    two_by_two = run_sql(conn, "pilot_vs_control")
    conn.close()

    results = analyse(df)
    (out / "results.json").write_text(json.dumps(results, indent=2, default=float))
    ranking.to_csv(out / "branch_ranking.csv", index=False)
    build_workbook(weekly, results, out / "weekly_mis_report.xlsx")
    (out / "findings.md").write_text(findings_markdown(results, two_by_two))
    print(f"Done. {len(df):,} cases analysed. Outputs in {out.resolve()}")
    print((out / "findings.md").read_text().split("\n\n")[1])
    return results


if __name__ == "__main__":
    main()
