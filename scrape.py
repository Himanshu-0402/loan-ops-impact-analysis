"""Scrape a quarterly results table from a company's financial results web page.

Many listed lenders publish quarterly results as an HTML table (rows = line items like
"Total income" or "Profit after tax", columns = quarters, values in INR crore, losses in brackets).
This module fetches such a page politely and turns the table into a clean DataFrame.

Tests run against a saved page in tests/fixtures, so they never depend on the network.
"""
from __future__ import annotations

import re
import time

import pandas as pd
import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "loan-ops-impact-analysis/1.0 (portfolio project; research use)"}


def fetch_html(url: str, retries: int = 3, backoff: float = 2.0, timeout: float = 20) -> str:
    """GET a page with a timeout and simple exponential backoff on failure."""
    for attempt in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
            resp.raise_for_status()
            return resp.text
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(backoff ** attempt)
    raise RuntimeError("unreachable")


def parse_number(text: str) -> float | None:
    """'1,234.5' -> 1234.5, '(56.0)' -> -56.0, '-' or '' -> None."""
    t = text.replace(",", "").replace("₹", "").strip()
    if t in {"", "-", "—", "NA", "N/A"}:
        return None
    negative = t.startswith("(") and t.endswith(")")
    t = t.strip("()")
    if not re.fullmatch(r"-?\d+(\.\d+)?", t):
        return None
    value = float(t)
    return -value if negative else value


def parse_results_table(html: str, caption_contains: str = "quarterly") -> pd.DataFrame:
    """Find the results table by caption text and return it long-format:
    columns = line_item, quarter, value_inr_cr."""
    soup = BeautifulSoup(html, "html.parser")
    table = None
    for t in soup.find_all("table"):
        cap = t.find("caption")
        if cap and caption_contains.lower() in cap.get_text().lower():
            table = t
            break
    if table is None:
        raise ValueError(f"No table with caption containing {caption_contains!r}")
    header_cells = table.find("thead").find_all("th")
    quarters = [th.get_text(strip=True) for th in header_cells[1:]]
    records = []
    for tr in table.find("tbody").find_all("tr"):
        cells = [c.get_text(strip=True) for c in tr.find_all(["th", "td"])]
        item = re.sub(r"\s+", " ", cells[0])
        for q, raw in zip(quarters, cells[1:]):
            records.append({"line_item": item, "quarter": q, "value_inr_cr": parse_number(raw)})
    return pd.DataFrame(records)


def key_ratios(long_df: pd.DataFrame) -> pd.DataFrame:
    """Pivot to one row per quarter and add a few analyst ratios."""
    wide = long_df.pivot(index="quarter", columns="line_item", values="value_inr_cr")
    wide = wide.loc[[q for q in long_df["quarter"].unique()]]  # keep page order
    out = pd.DataFrame(index=wide.index)
    out["total_income"] = wide["Total income"]
    out["profit_after_tax"] = wide["Profit after tax"]
    out["net_margin_pct"] = (wide["Profit after tax"] / wide["Total income"] * 100).round(2)
    out["cost_to_income_pct"] = (wide["Operating expenses"] / wide["Total income"] * 100).round(2)
    # page lists newest quarter first, so growth compares each row with the next one down
    out["income_qoq_growth_pct"] = ((out["total_income"] / out["total_income"].shift(-1) - 1) * 100).round(2)
    return out.reset_index()
