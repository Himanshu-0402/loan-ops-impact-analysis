# Loan Ops Impact Analysis: did the KYC reminder pilot work?

![tests](https://github.com/<your-username>/loan-ops-impact-analysis/actions/workflows/tests.yml/badge.svg)

A lending company's operations team switched on automatic reminders for customers with pending
KYC documents in 6 of its 12 branches. This project answers the questions a manager would ask:

1. **Did turnaround time (TAT) actually fall, or did it just look that way?**
2. **Did more cases close within the 48-hour SLA?**
3. **What is that worth in rupees, and should we roll it out everywhere?**

## Result

> The pilot cut KYC turnaround time by **18.1%** (95% CI 15.8% to 20.4%) and raised on-time SLA by
> **13.7 points** (95% CI 11.4 to 15.9). That is about **412 fewer SLA breaches a month**, worth roughly
> **₹2.68 lakh a month** (₹2.24 to ₹3.11 lakh), or **₹32 lakh a year**. Recommendation: roll out to
> the other 6 branches.

The full write-up is generated at `output/findings.md` each time the pipeline runs.

| | Pilot before | Pilot after | Control before | Control after |
|---|---|---|---|---|
| Avg TAT (hours) | 46.2 | 36.7 | 47.4 | 46.2 |
| Within SLA | 63.2% | 77.5% | 61.2% | 61.5% |

## What it shows

| Skill | Where |
|---|---|
| **SQL** (CTEs, window functions, `RANK`, `LAG`, rolling averages, parameters) | [`sql/`](sql) |
| **Statistics** (Welch t-test, two-proportion z-test, difference-in-differences regression, confidence intervals, placebo and parallel-trends checks) | [`opsimpact/stats.py`](opsimpact/stats.py) |
| **Business impact** (effect turned into ₹ per month with a range) | [`opsimpact/impact.py`](opsimpact/impact.py) |
| **Excel automation** (one command builds the MIS workbook: live `SUMIFS` formulas, an Excel Table, conditional formatting, chart, editable assumptions) | [`opsimpact/excel_report.py`](opsimpact/excel_report.py) |
| **Dashboard** (Streamlit: KPI tiles, filters, weekly trend, branch ranking) | [`app/dashboard.py`](app/dashboard.py) |
| **Web scraping + financial documents** (quarterly results table to clean data and analyst ratios, with retries) | [`opsimpact/scrape.py`](opsimpact/scrape.py) |
| **SOP writing** | [`docs/SOP_weekly_mis_refresh.md`](docs/SOP_weekly_mis_refresh.md) |
| **Testing + CI** (31 pytest tests, GitHub Actions) | [`tests/`](tests), [`.github/workflows`](.github/workflows) |

## Run it

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m pytest -q                # 31 tests, about 5 seconds
python -m opsimpact.pipeline       # writes everything to output/
streamlit run app/dashboard.py     # opens the dashboard in your browser
```

Outputs in `output/`:

| File | What it is |
|---|---|
| `weekly_mis_report.xlsx` | The MIS workbook (Summary, Data, Impact, Statistics tabs) |
| `findings.md` | One-page result for a manager |
| `kyc_ops.db` | SQLite database the SQL and dashboard read from |
| `results.json` | Every test statistic, for anyone who wants to check |
| `branch_ranking.csv`, `cases.csv` | Branch league table and raw cases |

## How the analysis works

```
generate.py ──> SQLite ──> sql/*.sql ──> weekly KPIs ──┬──> excel_report.py ──> weekly_mis_report.xlsx
                   │                                    └──> app/dashboard.py
                   └──> stats.py (t-test, z-test, DiD) ──> impact.py (₹) ──> findings.md
```

**Why difference-in-differences and not just "before vs after"?** A plain before/after comparison
can't tell the pilot apart from anything else that changed at the same time (a festival season, a
new hire). DiD compares the *change* in pilot branches with the *change* in control branches over the
same weeks, so shared shocks cancel out. The regression adds fixed effects for branch, week and case
type, and clusters standard errors by branch.

**Checks that the method is honest:**
- *Parallel trends:* before launch, pilot and control branches moved together (p = 0.19).
- *Placebo test:* pretending the pilot launched in week 5 (when nothing happened) finds no effect.
- *Recovery test:* the data was built with a true 18% reduction, and the model finds 18.1%.

**Assumptions** (all in [`opsimpact/config.py`](opsimpact/config.py), and editable in the yellow
cells of the Impact tab): ₹500 SLA penalty per breached case, 0.5 hours of manual escalation per
breach at ₹300/hour, 48-hour SLA.

## About the data

The data is **synthetic**: about 21,000 KYC cases across 12 branches and 16 weeks, generated with a
fixed seed in [`opsimpact/generate.py`](opsimpact/generate.py) with realistic features (log-normal
turnaround times, branch and case-type differences, seasonality, a slow upward drift). Using
synthetic data with a known true effect means the analysis can be *checked*, which real data
cannot offer. To use real data, replace `generate_cases()` with a loader that returns the same
columns. The scraper's test page is a saved page for a fictional company.

## Project layout

```
opsimpact/       config, data generator, SQLite loader, stats, impact, Excel report, scraper, pipeline
sql/             weekly_branch_kpis.sql, branch_ranking.sql, pilot_vs_control.sql
app/             Streamlit dashboard
docs/            SOP and interview walkthrough
tests/           pytest suite + saved HTML fixture
```
