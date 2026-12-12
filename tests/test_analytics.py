"""Automated SQL integrity, analytics query, and Streamlit AppTest suite."""

from __future__ import annotations

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

from src.analytics import get_all_analytics, get_executive_kpis, load_named_queries
from src.seed_db import DEFAULT_DB_PATH, seed_ecommerce_db


class TestEcommerceAnalytics(unittest.TestCase):
    """Verify normalized SQL schema, CTE/window queries, and Streamlit dashboard."""

    @classmethod
    def setUpClass(cls) -> None:
        if not DEFAULT_DB_PATH.exists():
            seed_ecommerce_db(db_path=DEFAULT_DB_PATH)

    def test_schema_foreign_keys_and_row_counts(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = Path(tmpdir) / "test_ecom.db"
            counts = seed_ecommerce_db(db_path=db_path, n_customers=100, n_orders=250, seed=7)
            self.assertEqual(counts["customers"], 100)
            self.assertEqual(counts["orders"], 250)
            self.assertEqual(counts["payments"], 250)
            self.assertGreaterEqual(counts["order_items"], 250)

            with closing(sqlite3.connect(db_path)) as conn:
                tables = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                self.assertTrue(
                    {"customers", "products", "orders", "order_items", "payments", "reviews"}.issubset(
                        tables
                    )
                )
                views = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='view'"
                    ).fetchall()
                }
                self.assertEqual(
                    views, {"vw_order_revenue", "vw_category_performance", "vw_customer_rfm"}
                )

    def test_all_analytical_queries_and_kpis(self) -> None:
        named = load_named_queries()
        self.assertEqual(
            set(named.keys()),
            {
                "monthly_revenue_trends",
                "top_products_by_category",
                "rfm_segmentation",
                "cohort_retention",
                "payment_method_breakdown",
            },
        )
        kpis = get_executive_kpis(DEFAULT_DB_PATH)
        self.assertEqual(kpis["total_orders"], 6500)
        self.assertGreater(kpis["total_net_revenue"], 0.0)
        self.assertGreater(kpis["gross_margin_pct"], 0.0)

        results = get_all_analytics(DEFAULT_DB_PATH)
        self.assertEqual(len(results["monthly_revenue_trends"]), 12)
        self.assertEqual(len(results["category_performance"]), 6)
        self.assertEqual(len(results["top_products_by_category"]), 18)
        self.assertEqual(len(results["payment_method_breakdown"]), 5)
        self.assertGreaterEqual(len(results["rfm_segmentation"]), 3)
        self.assertGreaterEqual(len(results["cohort_retention"]), 12)

    def test_streamlit_apptest_views(self) -> None:
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        at = AppTest.from_file(str(app_path), default_timeout=15).run()
        self.assertFalse(at.exception)
        self.assertGreaterEqual(len(at.metric), 4)

        for label in ["Categories & products", "RFM & cohort retention", "SQL explorer"]:
            at.segmented_control[0].set_value(label).run()
            self.assertFalse(at.exception)


if __name__ == "__main__":
    unittest.main()
