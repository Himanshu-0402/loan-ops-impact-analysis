"""Statistical tests used to judge the pilot.

Welch's t-test and the two-proportion z-test are written out by hand (a few lines each)
so the maths can be explained in an interview; the tests check them against scipy/statsmodels.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats as sps


@dataclass
class TestResult:
    name: str
    estimate: float      # difference (group A minus group B)
    ci_low: float
    ci_high: float
    statistic: float
    p_value: float

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def welch_t_test(a, b, alpha: float = 0.05) -> TestResult:
    """Compare two means without assuming equal variances."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
    se = np.sqrt(va + vb)
    diff = a.mean() - b.mean()
    t = diff / se
    # Welch-Satterthwaite degrees of freedom
    df = (va + vb) ** 2 / (va**2 / (len(a) - 1) + vb**2 / (len(b) - 1))
    p = 2 * sps.t.sf(abs(t), df)
    crit = sps.t.ppf(1 - alpha / 2, df)
    return TestResult("Welch t-test", diff, diff - crit * se, diff + crit * se, t, p)


def two_proportion_z_test(success_a: int, n_a: int, success_b: int, n_b: int,
                          alpha: float = 0.05) -> TestResult:
    """Compare two rates (e.g. SLA hit rate). Pooled SE for the test, unpooled SE for the CI."""
    pa, pb = success_a / n_a, success_b / n_b
    pooled = (success_a + success_b) / (n_a + n_b)
    se_pooled = np.sqrt(pooled * (1 - pooled) * (1 / n_a + 1 / n_b))
    z = (pa - pb) / se_pooled
    p = 2 * sps.norm.sf(abs(z))
    se_ci = np.sqrt(pa * (1 - pa) / n_a + pb * (1 - pb) / n_b)
    crit = sps.norm.ppf(1 - alpha / 2)
    diff = pa - pb
    return TestResult("Two-proportion z-test", diff, diff - crit * se_ci, diff + crit * se_ci, z, p)


@dataclass
class DiDResult:
    outcome: str
    coef: float
    ci_low: float
    ci_high: float
    p_value: float
    n: int
    pct_effect: float | None = None      # only for log outcomes
    pct_ci_low: float | None = None
    pct_ci_high: float | None = None

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def diff_in_diff(df: pd.DataFrame, outcome: str, log_outcome: bool = False) -> DiDResult:
    """Difference-in-differences regression with branch, week and case-type fixed effects.

    outcome ~ treated_post + C(branch) + C(week) + C(case_type)

    * Branch fixed effects absorb permanent differences between branches (pilot or not).
    * Week fixed effects absorb anything that hits every branch in the same week (seasonality).
    * treated_post = 1 only for pilot branches after launch, so its coefficient is the pilot effect.
    Standard errors are clustered by branch because cases in the same branch are not independent.
    """
    data = df.copy()
    data["treated_post"] = data["is_pilot_branch"] * data["is_post_launch"]
    y = outcome
    if log_outcome:
        data["log_y"] = np.log(data[outcome])
        y = "log_y"
    model = smf.ols(f"{y} ~ treated_post + C(branch) + C(week) + C(case_type)", data=data)
    fit = model.fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(data["branch"])[0]})
    coef = fit.params["treated_post"]
    lo, hi = fit.conf_int().loc["treated_post"]
    res = DiDResult(outcome, coef, lo, hi, fit.pvalues["treated_post"], int(fit.nobs))
    if log_outcome:  # a log-point change of b means a (e^b - 1) proportional change
        res.pct_effect, res.pct_ci_low, res.pct_ci_high = (np.expm1(v) for v in (coef, lo, hi))
    return res


def parallel_trends_check(df: pd.DataFrame) -> float:
    """Before launch, did pilot and control branches trend the same way?

    Regress weekly avg log TAT on week x pilot in the pre-period only.
    Returns the p-value of the interaction: a large p-value means no evidence of different trends.
    """
    pre = df[df["is_post_launch"] == 0].assign(log_tat=lambda d: np.log(d["tat_hours"]))
    fit = smf.ols("log_tat ~ week * is_pilot_branch + C(case_type)", data=pre).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(pre["branch"])[0]})
    return float(fit.pvalues["week:is_pilot_branch"])
