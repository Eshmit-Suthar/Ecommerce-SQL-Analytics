"""SQL analytics runner executing reusable views, CTEs, and window-function queries."""

from __future__ import annotations

from contextlib import closing
from pathlib import Path
import re
import sqlite3
import pandas as pd

from src.seed_db import DEFAULT_DB_PATH, PROJECT_ROOT, seed_ecommerce_db

QUERIES_PATH = PROJECT_ROOT / "sql" / "analytics_queries.sql"


def load_named_queries(queries_path: Path = QUERIES_PATH) -> dict[str, str]:
    """Parse `-- [QUERY: name]` blocks from analytics_queries.sql."""
    raw = queries_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*\[QUERY:\s*(\w+)\s*\]\s*$", re.MULTILINE)
    matches = list(pattern.finditer(raw))
    queries: dict[str, str] = {}
    for i, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        sql = raw[start:end].strip()
        if sql:
            queries[name] = sql
    return queries


def run_query(sql: str, db_path: Path = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Execute a read-only SQL query and return the result as a DataFrame."""
    if not db_path.exists():
        seed_ecommerce_db(db_path=db_path)
    with closing(sqlite3.connect(db_path)) as conn:
        return pd.read_sql_query(sql, conn)


def get_executive_kpis(db_path: Path = DEFAULT_DB_PATH) -> dict[str, float | int]:
    """Compute top-level e-commerce KPIs from reusable SQL views."""
    sql = """
    SELECT
        COUNT(*) AS total_orders,
        SUM(CASE WHEN status = 'Completed' THEN 1 ELSE 0 END) AS completed_orders,
        ROUND(SUM(CASE WHEN status = 'Completed' THEN net_revenue ELSE 0 END), 2) AS total_net_revenue,
        ROUND(SUM(CASE WHEN status = 'Completed' THEN gross_profit ELSE 0 END), 2) AS total_gross_profit,
        ROUND(AVG(CASE WHEN status = 'Completed' THEN net_revenue END), 2) AS avg_order_value,
        ROUND(100.0 * SUM(CASE WHEN status IN ('Cancelled', 'Returned') THEN 1 ELSE 0 END) / COUNT(*), 2) AS issue_rate_pct
    FROM vw_order_revenue;
    """
    df = run_query(sql, db_path=db_path)
    row = df.iloc[0]
    net_rev = float(row["total_net_revenue"] or 0.0)
    gross_profit = float(row["total_gross_profit"] or 0.0)
    margin_pct = round(100.0 * gross_profit / net_rev, 2) if net_rev else 0.0
    return {
        "total_orders": int(row["total_orders"]),
        "completed_orders": int(row["completed_orders"]),
        "total_net_revenue": net_rev,
        "total_gross_profit": gross_profit,
        "gross_margin_pct": margin_pct,
        "avg_order_value": float(row["avg_order_value"] or 0.0),
        "issue_rate_pct": float(row["issue_rate_pct"] or 0.0),
    }


def get_all_analytics(db_path: Path = DEFAULT_DB_PATH) -> dict[str, pd.DataFrame]:
    """Run all views and named analytical SQL queries against the database."""
    queries = load_named_queries()
    results = {name: run_query(sql, db_path=db_path) for name, sql in queries.items()}
    results["category_performance"] = run_query(
        "SELECT * FROM vw_category_performance ORDER BY completed_revenue DESC", db_path=db_path
    )
    results["top_customers"] = run_query(
        "SELECT customer_id, full_name, city, recency_days, frequency, monetary "
        "FROM vw_customer_rfm ORDER BY monetary DESC LIMIT 15",
        db_path=db_path,
    )
    return results


if __name__ == "__main__":
    if not DEFAULT_DB_PATH.exists():
        print("Database:", seed_ecommerce_db())
    kpis = get_executive_kpis()
    print("Executive KPIs:", kpis)
    analytics = get_all_analytics()
    for key, frame in analytics.items():
        print(f"\n--- {key} ({len(frame)} rows) ---")
        print(frame.head(6).to_string(index=False))
