"""All business assumptions live here, so a reviewer can see and change them in one place."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Assumptions:
    sla_hours: float = 48.0                 # a KYC case must be closed within 48 hours
    penalty_per_breach_inr: float = 500.0   # SLA penalty paid to the lending partner per breached case
    escalation_hours_per_breach: float = 0.5  # manual follow-up time a breached case costs the ops team
    ops_cost_per_hour_inr: float = 300.0    # loaded hourly cost of an ops executive
    weeks_per_month: float = 52 / 12


ASSUMPTIONS = Assumptions()
