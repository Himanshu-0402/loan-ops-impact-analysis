# Interview walkthrough

How to explain this project in an interview, file by file, with the questions you are likely to get.

## The 60-second pitch

> "A lending ops team piloted automatic reminders for pending KYC cases in 6 of 12 branches. I was
> asked whether it worked and whether to roll it out. I loaded about 21,000 cases into SQLite,
> built the weekly branch KPIs in SQL, then used a difference-in-differences regression to separate
> the pilot's effect from seasonality and branch differences. The pilot cut turnaround time by 18%
> and raised on-time SLA by about 14 points, which is around 412 fewer breaches and ₹2.7 lakh a month.
> I automated the weekly MIS workbook so the refresh is one command, built a Streamlit dashboard,
> and wrote an SOP so anyone on the team can run it. It's covered by 31 tests running in CI."

Say early and plainly that the data is synthetic and why: *"I generated it with a known true effect,
so I could prove my method recovers the right answer: it was built with an 18% cut, and the model
found 18.1%."* Interviewers respect that more than a vague "I used a dataset."

## Resume bullet

> **KYC Pilot Impact Analysis** | Python, SQL, statsmodels, Excel (openpyxl), Streamlit
> - Measured a process pilot across 21K cases with difference-in-differences regression: 18% lower
>   turnaround, +13.7 pt SLA, about ₹2.7 lakh/month in avoided penalties; recommended full rollout.
> - Automated the weekly MIS workbook (live SUMIFS formulas, conditional formatting, editable
>   assumptions) and built a KPI dashboard; documented the refresh as an SOP; 31 tests in CI.

---

## Walk through the code in this order

### 1. `opsimpact/generate.py`: the data
- 12 branches (6 pilot), 16 weeks, launch in week 9. Each case gets a turnaround time (TAT) drawn
  from a **log-normal** distribution. Why log-normal? TAT can't be negative and has a long right tail
  (most cases close fast, a few drag on for days), which is what real ops data looks like.
- TAT depends on branch (some are slower), case type (Business loans take 1.5x longer than Personal),
  a seasonal wave that hits every branch, and a slow upward drift. These are the "confounders" a
  naive analysis would get wrong.
- `TRUE_EFFECT = 0.82`: pilot branches after launch get TAT x 0.82. This is the answer the analysis
  must find.
- `seed=42` makes it reproducible: same seed, same data, so tests are stable.

### 2. `sql/`: the KPIs
**`weekly_branch_kpis.sql`**
- A CTE (`WITH weekly AS (...)`) groups cases to one row per branch per week: case count, average TAT,
  cases within SLA (`SUM(CASE WHEN tat_hours <= :sla_hours THEN 1 ELSE 0 END)` is the standard
  conditional-count pattern).
- `AVG(...) OVER (PARTITION BY branch ORDER BY week ROWS BETWEEN 3 PRECEDING AND CURRENT ROW)` is a
  4-week rolling average. `PARTITION BY` restarts it for each branch, the frame limits it to 4 rows.
- `LAG(avg_tat_hours) OVER (PARTITION BY branch ORDER BY week)` gets last week's value for the
  week-over-week change. Week 1 has no previous week, so it's NULL (a test checks this).
- `:sla_hours` is a **bound parameter**, not pasted into the string, so the threshold lives in one
  place (`config.py`) and there's no SQL injection risk.

**`branch_ranking.sql`**: two CTEs (pre and post) joined on branch, then `RANK() OVER (ORDER BY ...)`
ranks branches before and after. Know the difference: `RANK` leaves gaps after ties (1, 1, 3),
`DENSE_RANK` doesn't (1, 1, 2), `ROW_NUMBER` never ties.

**`pilot_vs_control.sql`**: the 2x2 table (pilot/control x before/after). This table *is* the
intuition for difference-in-differences:
- Pilot TAT fell 46.2 to 36.7 hours (-9.4).
- Control TAT fell 47.4 to 46.2 (-1.2). That's what would have happened anyway.
- So the pilot's own effect is about -9.4 minus -1.2 = **-8.2 hours**. That's DiD in one line.

### 3. `opsimpact/stats.py`: is it real?
**`welch_t_test`**: compares two means. "Welch" means it doesn't assume both groups have the same
variance (safer default). Formula: difference / sqrt(var_a/n_a + var_b/n_b), with Welch-Satterthwaite
degrees of freedom. Written by hand so you can explain it, and a test checks it against `scipy`.

**`two_proportion_z_test`**: compares two rates (SLA hit rate). Uses the *pooled* rate for the test
(under the null hypothesis both groups share one rate) and the *unpooled* standard error for the
confidence interval. Checked against `statsmodels` in the tests.

**`diff_in_diff`**: the main result.
```
log(TAT) ~ treated_post + C(branch) + C(week) + C(case_type)
```
- `treated_post` = 1 only for pilot branches after launch. Its coefficient is the pilot effect.
- `C(branch)`: branch fixed effects, absorbing "Kochi is always slower".
- `C(week)`: week fixed effects, absorbing "every branch was slower in week 6".
- `C(case_type)`: controls for the mix of loan types.
- **Why log TAT?** The coefficient becomes a percentage: `exp(b) - 1`. b = -0.2 means 18% lower.
  It also tames the long right tail.
- **Clustered standard errors by branch:** cases within a branch share staff and processes, so they
  aren't independent. Ignoring that makes p-values too small.
- The same function runs on `within_sla` (0/1). A regression on a 0/1 outcome is a "linear
  probability model": the coefficient is directly the change in SLA rate (0.137 = 13.7 points).

**`parallel_trends_check`**: DiD's key assumption is that, without the pilot, both groups would have
moved in parallel. You can't test the "without" world, but you can check that they moved together
*before* launch. p = 0.19, so no evidence they diverged.

### 4. `opsimpact/impact.py`: what is it worth?
- Breaches avoided per month = SLA rate change x pilot cases per month = 0.137 x ~3,019 = **~412**.
- Value per breach = ₹500 penalty + 0.5 hours x ₹300 escalation = **₹650**.
- 412 x ₹650 = **₹2.68 lakh/month**. The range uses the confidence interval's ends, so the business
  number carries the statistical uncertainty instead of pretending to be exact.
- All assumptions sit in `config.py`. Say: "These are assumptions; I'd confirm them with finance."

### 5. `opsimpact/excel_report.py`: automating the MIS
- **Data** tab: weekly KPIs as a proper Excel Table (filterable, structured).
- **Summary** tab: every number is a live `SUMIFS` formula pointing at the Data tab, not a pasted
  value, so a manager can trace any number. Red-white-green colour scale on the change column, and a
  bar chart of SLA before vs after.
- **Impact** tab: assumptions in yellow input cells, outputs as formulas (`=B2+B3*B4`). Change the
  penalty and the rupee figure updates in Excel without touching Python.
- Why Python and not VBA macros? Same outcome (one-click refresh), but it's testable, version
  controlled and runs on a server. If asked, you can say the VBA version would loop over branches
  writing the same `SUMIFS`, and `Workbook.RefreshAll` would refresh pivots.

### 6. `app/dashboard.py`: the dashboard
Streamlit reads the SQLite database through the same SQL files (one source of truth). Sidebar
filters for region and pilot/control, three KPI tiles with change vs before, a weekly SLA trend line
showing the jump at week 9, and the branch ranking table. Note the average TAT tile is
**case-weighted** (a branch with 150 cases counts more than one with 70). A plain average of averages
would be wrong.

### 7. `opsimpact/scrape.py`: scraping financial documents
- `fetch_html`: `requests.get` with a timeout, an honest User-Agent, and retries with exponential
  backoff (waits 1s, 2s, ...). Be polite: check `robots.txt` and terms, and rate-limit.
- `parse_results_table`: BeautifulSoup finds the right `<table>` by its caption (pages often have
  several tables), reads quarters from the header and line items from rows, and returns a tidy
  "long" table.
- `parse_number` handles how financial statements write numbers: `1,250.0`, `(12.5)` for negative
  (accounting convention), `-` for nil.
- `key_ratios`: net margin, cost-to-income ratio, quarter-on-quarter income growth. These are the
  ratios an AlphaSense-type content analyst works with.

### 8. `tests/` and CI
- 31 tests. The best ones to mention:
  - `test_did_recovers_true_effect`: the model finds the 18% that was built in.
  - `test_did_finds_nothing_when_there_is_nothing`: a placebo with a fake launch date finds no effect.
    This guards against a method that always "finds" something.
  - `test_weekly_kpis_match_pandas`: the SQL results are re-computed in pandas and must match.
  - `test_welch_matches_scipy` / `test_z_test_matches_statsmodels`: hand-written maths verified
    against libraries.
  - Scraper tests use a saved HTML page, so they never depend on the internet; `fetch_html` retry is
    tested with a mocked network failure.
- `.github/workflows/tests.yml` runs every test and the full pipeline on each push.

### 9. `docs/SOP_weekly_mis_refresh.md`
Purpose, prerequisites, numbered steps, a quality checklist before sending, a troubleshooting table
and a change log. That's the standard SOP shape.

---

## Questions you'll probably get

**"What's a p-value?"** The probability of seeing a difference at least this big *if the pilot had
no effect*. Small p means "this would be very unlikely by chance". It is *not* the probability the
pilot works.

**"What's a 95% confidence interval?"** A range built so that, across many repeated samples, 95% of
such ranges would contain the true effect. Here, 15.8% to 20.4% lower TAT. It never crosses zero,
so the effect is clearly real, and it shows how big it could plausibly be.

**"Why not just compare pilot vs control after launch?"** Pilot branches were already slightly
better before launch (63.2% vs 61.2% SLA). A simple after-launch comparison gives the pilot credit
for that head start: the z-test says +16 points, but the honest DiD answer is +13.7.

**"What are the limitations?"**
- Branches weren't randomly chosen. If managers picked keen branches, part of the gain could be
  enthusiasm, not reminders. Next time: randomise which branches get the pilot.
- Only 12 branches means only 12 clusters, so p-values are approximate.
- 8 weeks after launch can't show whether the effect fades. Keep tracking.
- Rupee value rests on assumptions about penalties and cost.

**"How would you do this in Power BI or Tableau?"** Same SQL as the data source; a measure like
`SLA % = DIVIDE(SUM(within_sla), COUNT(case_id))`; slicers for region and pilot; a line chart by week
with a reference line at launch week. The stats stay in Python.

**"Regression: what do R-squared and the coefficients mean?"** R-squared is the share of variation
the model explains; here it doesn't matter much because the goal is one coefficient, not prediction.
Each coefficient is the change in the outcome for a one-unit change in that variable, holding the
others fixed.

**"What would you do with real data?"** Replace `generate_cases()` with a loader for the real
extract, keeping the same columns. Everything downstream (SQL, stats, Excel, dashboard) runs as is.
