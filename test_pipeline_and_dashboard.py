import json

from streamlit.testing.v1 import AppTest

from opsimpact import pipeline


def test_pipeline_end_to_end(tmp_path):
    results = pipeline.main(["--out", str(tmp_path)])
    for f in ["cases.csv", "kyc_ops.db", "results.json", "weekly_mis_report.xlsx", "findings.md"]:
        assert (tmp_path / f).exists(), f
    assert json.loads((tmp_path / "results.json").read_text())["impact"]["inr_per_month"] > 0
    assert results["did_tat"]["pct_effect"] < 0


def test_inr_formatting():
    assert pipeline.inr(3214103) == "₹32,14,103"
    assert pipeline.inr(650) == "₹650"
    assert pipeline.inr(-123456) == "-₹1,23,456"


def test_dashboard_runs(tmp_path, monkeypatch):
    pipeline.main(["--out", str(tmp_path)])
    monkeypatch.setenv("OPS_DB", str(tmp_path / "kyc_ops.db"))  # point the app at the temp database
    at = AppTest.from_file("../app/dashboard.py", default_timeout=60)
    at.run()
    assert not at.exception
    assert len(at.metric) == 3
    at.radio[0].set_value("Control only").run()
    assert not at.exception
