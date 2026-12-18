"""Load cases into SQLite and run the SQL files in /sql."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .config import ASSUMPTIONS

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def load_cases(df: pd.DataFrame, db_path: str | Path = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    df.to_sql("cases", conn, if_exists="replace", index=False)
    conn.execute("CREATE INDEX IF NOT EXISTS ix_cases_branch_week ON cases(branch, week)")
    conn.commit()
    return conn


def run_sql(conn: sqlite3.Connection, name: str) -> pd.DataFrame:
    """Run sql/<name>.sql. The SLA threshold is passed as a parameter, never pasted into the SQL."""
    query = (SQL_DIR / f"{name}.sql").read_text()
    return pd.read_sql_query(query, conn, params={"sla_hours": ASSUMPTIONS.sla_hours})
