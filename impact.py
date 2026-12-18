"""Turn the statistical effect into rupees per month."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .config import ASSUMPTIONS, Assumptions
from .stats import DiDResult


@dataclass
class ImpactEstimate:
    pilot_cases_per_month: float
    breaches_avoided_per_month: float
    breaches_avoided_low: float
    breaches_avoided_high: float
    inr_per_month: float
    inr_per_month_low: float
    inr_per_month_high: float
    inr_per_breach: float

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def value_per_breach(a: Assumptions = ASSUMPTIONS) -> float:
    return a.penalty_per_breach_inr + a.escalation_hours_per_breach * a.ops_cost_per_hour_inr


def estimate_impact(df: pd.DataFrame, sla_did: DiDResult, a: Assumptions = ASSUMPTIONS) -> ImpactEstimate:
    """sla_did is the DiD on the 0/1 'within SLA' outcome, so its coefficient is the change in SLA rate.

    Breaches avoided = change in SLA rate x pilot-branch cases per month.
    The low/high range comes straight from the regression's 95% confidence interval.
    """
    post_pilot = df[(df["is_pilot_branch"] == 1) & (df["is_post_launch"] == 1)]
    weeks = post_pilot["week"].nunique()
    cases_per_month = len(post_pilot) / weeks * a.weeks_per_month
    per_breach = value_per_breach(a)
    avoided = sla_did.coef * cases_per_month
    lo = sla_did.ci_low * cases_per_month
    hi = sla_did.ci_high * cases_per_month
    return ImpactEstimate(cases_per_month, avoided, lo, hi,
                          avoided * per_breach, lo * per_breach, hi * per_breach, per_breach)
