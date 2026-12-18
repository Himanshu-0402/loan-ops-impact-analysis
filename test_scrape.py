from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from opsimpact.scrape import fetch_html, key_ratios, parse_number, parse_results_table

HTML = (Path(__file__).parent / "fixtures" / "quarterly_results.html").read_text()


@pytest.mark.parametrize("raw,expected", [
    ("1,250.0", 1250.0), ("(12.5)", -12.5), ("-", None), ("", None), ("₹ 300", 300.0), ("abc", None),
])
def test_parse_number(raw, expected):
    assert parse_number(raw) == expected


def test_parse_results_table_finds_right_table():
    df = parse_results_table(HTML)
    assert list(df.columns) == ["line_item", "quarter", "value_inr_cr"]
    assert df["quarter"].unique().tolist() == ["Q2 FY27", "Q1 FY27", "Q4 FY26", "Q3 FY26"]
    assert "Operating expenses" in df["line_item"].values      # extra spaces cleaned
    pat = df[(df["line_item"] == "Profit after tax") & (df["quarter"] == "Q3 FY26")]
    assert pat["value_inr_cr"].iloc[0] == -35.0                 # bracket = loss


def test_missing_table_raises():
    with pytest.raises(ValueError):
        parse_results_table("<html><table><caption>Other</caption></table></html>")


def test_key_ratios():
    r = key_ratios(parse_results_table(HTML)).set_index("quarter")
    assert r.loc["Q2 FY27", "net_margin_pct"] == 25.0
    assert r.loc["Q2 FY27", "cost_to_income_pct"] == 40.0
    assert r.loc["Q2 FY27", "income_qoq_growth_pct"] == pytest.approx(5.89, abs=0.01)
    assert r["income_qoq_growth_pct"].isna().sum() == 1         # oldest quarter has no prior


def test_fetch_retries_then_succeeds():
    ok = MagicMock(text="<html/>")
    ok.raise_for_status.return_value = None
    with patch("opsimpact.scrape.requests.get", side_effect=[requests.ConnectionError(), ok]) as get, \
         patch("opsimpact.scrape.time.sleep"):
        assert fetch_html("https://example.com") == "<html/>"
    assert get.call_count == 2
