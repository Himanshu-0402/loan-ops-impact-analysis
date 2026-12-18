import numpy as np
import pytest
from scipy import stats as sps
from statsmodels.stats.proportion import proportions_ztest

from opsimpact.generate import TRUE_EFFECT
from opsimpact.stats import diff_in_diff, parallel_trends_check, two_proportion_z_test, welch_t_test


def test_welch_matches_scipy():
    rng = np.random.default_rng(0)
    a, b = rng.normal(10, 2, 200), rng.normal(10.6, 4, 150)
    mine = welch_t_test(a, b)
    ref = sps.ttest_ind(a, b, equal_var=False)
    assert mine.statistic == pytest.approx(ref.statistic)
    assert mine.p_value == pytest.approx(ref.pvalue)
    assert mine.ci_low < mine.estimate < mine.ci_high


def test_welch_known_answer():
    # hand-checkable: means 2 and 5, so difference is -3
    r = welch_t_test([1, 2, 3], [4, 5, 6])
    assert r.estimate == -3
    assert r.statistic == pytest.approx(-3.674, abs=1e-3)


def test_z_test_matches_statsmodels():
    mine = two_proportion_z_test(420, 600, 360, 600)
    z, p = proportions_ztest([420, 360], [600, 600])
    assert mine.statistic == pytest.approx(z)
    assert mine.p_value == pytest.approx(p)
    assert mine.estimate == pytest.approx(0.1)


def test_z_test_no_difference():
    r = two_proportion_z_test(50, 100, 50, 100)
    assert r.statistic == 0
    assert r.p_value == pytest.approx(1.0)


def test_did_recovers_true_effect(cases):
    """The data was built with TAT x 0.82 for pilot branches after launch. DiD should find it."""
    r = diff_in_diff(cases, "tat_hours", log_outcome=True)
    assert r.pct_ci_low < TRUE_EFFECT - 1 < r.pct_ci_high
    assert r.p_value < 0.01


def test_did_finds_nothing_when_there_is_nothing(cases):
    """Placebo: pretend the pilot launched in week 5 and use only pre-launch data."""
    pre = cases[cases["is_post_launch"] == 0].copy()
    pre["is_post_launch"] = (pre["week"] >= 5).astype(int)
    r = diff_in_diff(pre, "tat_hours", log_outcome=True)
    assert r.ci_low < 0 < r.ci_high


def test_parallel_trends_hold(cases):
    assert parallel_trends_check(cases) > 0.05
