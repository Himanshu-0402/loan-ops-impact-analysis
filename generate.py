"""Generate a realistic, seeded synthetic dataset of KYC cases.

Scenario: 12 branches, 16 weeks. In week 9 the 6 pilot branches switch on automatic
reminders for customers with pending KYC documents. Everything else keeps running as before.

The true pilot effect is built in (turnaround time x 0.82 in pilot branches after launch),
so the analysis can be checked: a good method should recover roughly an 18% reduction.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BRANCHES = {
    # branch: (region, is_pilot, base median TAT hours, weekly volume)
    "Gurugram-1": ("North", True, 34, 120),
    "Noida-1": ("North", True, 38, 110),
    "Delhi-CP": ("North", False, 33, 130),
    "Delhi-Dwarka": ("North", False, 40, 95),
    "Mumbai-Andheri": ("West", True, 36, 140),
    "Pune-1": ("West", False, 35, 100),
    "Mumbai-Thane": ("West", False, 39, 105),
    "Ahmedabad-1": ("West", True, 41, 80),
    "Bengaluru-1": ("South", True, 32, 150),
    "Chennai-1": ("South", False, 37, 115),
    "Hyderabad-1": ("South", True, 40, 90),
    "Kochi-1": ("South", False, 42, 70),
}
CASE_TYPES = {  # case type: (share of volume, TAT multiplier)
    "Personal": (0.45, 1.00),
    "Gold": (0.20, 0.70),
    "Home": (0.20, 1.35),
    "Business": (0.15, 1.50),
}
N_WEEKS = 16
LAUNCH_WEEK = 9          # first week the pilot is live (weeks are numbered 1..16)
TRUE_EFFECT = 0.82       # pilot multiplies TAT by this factor
START_DATE = pd.Timestamp("2026-06-01")  # a Monday


def generate_cases(seed: int = 42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    types = list(CASE_TYPES)
    shares = np.array([CASE_TYPES[t][0] for t in types])
    rows = []
    case_no = 0
    for week in range(1, N_WEEKS + 1):
        seasonal = 1 + 0.04 * np.sin(week / 2.5)   # common shock hitting every branch
        trend = 1 + 0.005 * week                    # slow drift in workload
        for branch, (region, is_pilot, base, volume) in BRANCHES.items():
            n = rng.poisson(volume)
            post = week >= LAUNCH_WEEK
            effect = TRUE_EFFECT if (is_pilot and post) else 1.0
            case_types = rng.choice(types, size=n, p=shares)
            mult = np.array([CASE_TYPES[t][1] for t in case_types])
            median = base * mult * seasonal * trend * effect
            tat = rng.lognormal(mean=np.log(median), sigma=0.45)
            day_offset = rng.integers(0, 7, size=n)
            for i in range(n):
                case_no += 1
                rows.append({
                    "case_id": f"KYC{case_no:06d}",
                    "branch": branch,
                    "region": region,
                    "is_pilot_branch": int(is_pilot),
                    "case_type": case_types[i],
                    "week": week,
                    "received_date": (START_DATE + pd.Timedelta(days=7 * (week - 1) + int(day_offset[i]))).date().isoformat(),
                    "tat_hours": round(float(tat[i]), 2),
                })
    df = pd.DataFrame(rows)
    df["is_post_launch"] = (df["week"] >= LAUNCH_WEEK).astype(int)
    return df


if __name__ == "__main__":
    out = generate_cases()
    print(out.head())
    print(f"{len(out):,} cases")
