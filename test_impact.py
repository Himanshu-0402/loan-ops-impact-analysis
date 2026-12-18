import pytest

from opsimpact.config import Assumptions
from opsimpact.impact import estimate_impact, value_per_breach
from opsimpact.stats import DiDResult


def test_value_per_breach():
    a = Assumptions(penalty_per_breach_inr=500, escalation_hours_per_breach=0.5, ops_cost_per_hour_inr=300)
    assert value_per_breach(a) == 650


def test_impact_arithmetic(cases):
    fake = DiDResult("within_sla", coef=0.10, ci_low=0.05, ci_high=0.15, p_value=0.001, n=1)
    a = Assumptions(penalty_per_breach_inr=1000, escalation_hours_per_breach=0, ops_cost_per_hour_inr=0)
    est = estimate_impact(cases, fake, a)
    assert est.breaches_avoided_per_month == pytest.approx(0.10 * est.pilot_cases_per_month)
    assert est.inr_per_month == pytest.approx(est.breaches_avoided_per_month * 1000)
    assert est.inr_per_month_low < est.inr_per_month < est.inr_per_month_high
