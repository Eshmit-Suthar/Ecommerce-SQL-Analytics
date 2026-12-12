"""Interactive Streamlit BI dashboard for E-Commerce Sales & Customer Analytics."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.analytics import get_all_analytics, get_executive_kpis, load_named_queries
from src.seed_db import DEFAULT_DB_PATH, SCHEMA_PATH, seed_ecommerce_db

st.set_page_config(
    page_title="E-Commerce SQL & BI Analytics",
    page_icon=":material/storefront:",
    layout="wide",
)


@st.cache_data(ttl=300)
def load_dashboard_data() -> tuple[dict, dict[str, pd.DataFrame]]:
    """Load KPIs and all SQL view/CTE analytics once and cache."""
    if not DEFAULT_DB_PATH.exists():
        seed_ecommerce_db()
    return get_executive_kpis(), get_all_analytics()


kpis, data = load_dashboard_data()

st.title(":material/storefront: E-Commerce sales & customer retention analytics")
st.caption(
    "6-table normalized relational schema analyzed via SQL Views, CTEs, and Window Functions "
    "(LAG, DENSE_RANK, NTILE)."
)

view = st.segmented_control(
    "Dashboard section",
    options=["Executive overview", "Categories & products", "RFM & cohort retention", "SQL explorer"],
    default="Executive overview",
    label_visibility="collapsed",
)

if view == "Executive overview":
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Completed revenue", f"INR {kpis['total_net_revenue']:,.0f}")
    m2.metric("Gross margin", f"{kpis['gross_margin_pct']:.1f}%")
    m3.metric("Completed orders", f"{kpis['completed_orders']:,}")
    m4.metric("Cancel / return rate", f"{kpis['issue_rate_pct']:.2f}%")

    monthly_df = data["monthly_revenue_trends"]
    c_left, c_right = st.columns([1.35, 1.0], gap="large")
    with c_left:
        st.subheader("Monthly net revenue & gross profit")
        chart_df = monthly_df.set_index("order_month")[["net_revenue", "gross_profit"]]
        st.line_chart(
            chart_df,
            alt="Monthly net revenue and gross profit trend across 12 months",
            height=300,
        )
    with c_right:
        st.subheader("Payment method performance")
        pay_df = data["payment_method_breakdown"]
        st.dataframe(
            pay_df,
            width="stretch",
            hide_index=True,
            alt="Transaction share, volume, and cancellation rate by payment method",
        )

    st.subheader("Monthly revenue breakdown (LAG MoM growth & running total)")
    st.dataframe(
        monthly_df,
        width="stretch",
        hide_index=True,
        alt="Monthly revenue, average order value, MoM growth percentage, and cumulative revenue",
    )

elif view == "Categories & products":
    cat_df = data["category_performance"]
    c1, c2 = st.columns([1.05, 1.15], gap="large")
    with c1:
        st.subheader("Revenue by category")
        st.bar_chart(
            cat_df.set_index("category")[["completed_revenue"]],
            alt="Completed revenue across all six product categories",
            height=290,
        )
    with c2:
        st.subheader("Category KPI summary")
        st.dataframe(
            cat_df,
            width="stretch",
            hide_index=True,
            alt="Category orders, units sold, revenue, issue rate, and average product rating",
        )

    st.subheader("Top 3 products per category (DENSE_RANK window function)")
    top_prod_df = data["top_products_by_category"]
    selected_cat = st.selectbox(
        "Filter category",
        options=["All categories"] + sorted(top_prod_df["category"].unique().tolist()),
    )
    filtered_prod = (
        top_prod_df
        if selected_cat == "All categories"
        else top_prod_df[top_prod_df["category"] == selected_cat]
    )
    st.dataframe(
        filtered_prod,
        width="stretch",
        hide_index=True,
        alt="Top ranked products per category ordered by net revenue",
    )

elif view == "RFM & cohort retention":
    rfm_df = data["rfm_segmentation"]
    c1, c2 = st.columns([1.0, 1.2], gap="large")
    with c1:
        st.subheader("Revenue by RFM segment")
        st.bar_chart(
            rfm_df.set_index("rfm_segment")[["total_segment_revenue"]],
            alt="Total lifetime revenue contributed by each RFM customer segment",
            height=280,
        )
    with c2:
        st.subheader("RFM segment breakdown (NTILE quartiles)")
        st.dataframe(
            rfm_df,
            width="stretch",
            hide_index=True,
            alt="Customer counts, recency, frequency, and spend across RFM segments",
        )

    st.subheader("Monthly cohort retention (%)")
    cohort_raw = data["cohort_retention"]
    cohort_pivot = cohort_raw.pivot(
        index="cohort_month", columns="month_index", values="retention_pct"
    ).rename(columns=lambda m: f"M+{m}")
    st.dataframe(
        cohort_pivot,
        width="stretch",
        alt="Monthly customer retention percentages from cohort month M+0 through M+5",
    )

    st.subheader("Top 15 customers by lifetime spend")
    st.dataframe(
        data["top_customers"],
        width="stretch",
        hide_index=True,
        alt="Top 15 customers ranked by completed order monetary value",
    )

elif view == "SQL explorer":
    st.subheader("Normalized schema & reusable SQL queries")
    named_queries = load_named_queries()
    selected_sql = st.selectbox("Inspect analytical SQL query", options=list(named_queries.keys()))
    st.code(named_queries[selected_sql], language="sql")

    with st.expander("View 6-table DDL schema & reusable SQL views", on_change="rerun") as exp:
        if exp.open:
            st.code(SCHEMA_PATH.read_text(encoding="utf-8"), language="sql")
