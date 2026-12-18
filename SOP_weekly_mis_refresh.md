# SOP: Weekly KYC MIS refresh

| | |
|---|---|
| **Owner** | Ops MIS analyst |
| **Frequency** | Every Monday, before 11:00 |
| **Time needed** | About 15 minutes |
| **Output** | `weekly_mis_report.xlsx` and `findings.md`, emailed to the Ops Manager |
| **Version** | 1.0 |

## 1. Purpose
Give the Ops Manager one workbook each week that shows turnaround time (TAT) and SLA performance by
branch, and whether the reminder pilot is still working.

## 2. Before you start
- Python 3.10+ installed, and this repository cloned.
- Dependencies installed once: `pip install -r requirements.txt`.
- Last week's case extract saved as `output/cases.csv` (in the demo, the pipeline creates it).

## 3. Steps
1. Open a terminal in the repository folder.
2. Run the checks: `python -m pytest -q`. **All tests must pass.** If any fail, stop and go to section 5.
3. Run the refresh: `python -m opsimpact.pipeline`.
4. Confirm the terminal prints `Done.` and the case count. Compare the count with last week:
   a change of more than 20% needs a note to the Ops Manager before sending.
5. Open `output/weekly_mis_report.xlsx`:
   - **Summary** tab: check no cell shows `#DIV/0!` or `#REF!`.
   - Any branch with a red **Change (pts)** cell has a worse SLA than before launch. List it in the email.
   - **Impact** tab: confirm the yellow input cells still match the agreed penalty and cost figures.
6. Read `output/findings.md` and check the headline numbers match the workbook.
7. Email both files to the Ops Manager with the subject `KYC MIS - week <n>`.
8. Save a copy of the workbook in the shared folder as `weekly_mis_report_<YYYY-MM-DD>.xlsx`.

## 4. Quality checks (tick before sending)
- [ ] Tests passed
- [ ] Case count within 20% of last week, or explained
- [ ] No Excel errors on any tab
- [ ] Headline in findings.md matches the Impact tab
- [ ] Assumptions in the Impact tab unchanged, or the change is noted in the email

## 5. If something goes wrong
| Problem | What to do |
|---|---|
| A test fails | Do not send. Note the failing test name and raise it with the analytics lead. |
| `ModuleNotFoundError` | Run `pip install -r requirements.txt` again. |
| Case count is 0 | The extract is empty. Ask the ops data owner to re-share it. |
| Dashboard shows "No database yet" | Run step 3 first. |

## 6. Change log
| Date | Version | Change |
|---|---|---|
| 2026-12-18 | 1.0 | First version |
