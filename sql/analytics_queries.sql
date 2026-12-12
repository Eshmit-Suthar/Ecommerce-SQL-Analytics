-- Analytical SQL Queries using CTEs, Window Functions, and Views

-- [QUERY: monthly_revenue_trends]
WITH monthly AS (
    SELECT
        order_month,
        COUNT(*) AS completed_orders,
        ROUND(SUM(net_revenue), 2) AS net_revenue,
        ROUND(SUM(gross_profit), 2) AS gross_profit,
        ROUND(AVG(net_revenue), 2) AS avg_order_value
    FROM vw_order_revenue
    WHERE status = 'Completed'
    GROUP BY order_month
)
SELECT
    order_month,
    completed_orders,
    net_revenue,
    gross_profit,
    avg_order_value,
    ROUND(
        100.0 * (net_revenue - LAG(net_revenue) OVER (ORDER BY order_month))
        / NULLIF(LAG(net_revenue) OVER (ORDER BY order_month), 0),
        2
    ) AS mom_growth_pct,
    ROUND(SUM(net_revenue) OVER (ORDER BY order_month), 2) AS cumulative_revenue
FROM monthly
ORDER BY order_month;

-- [QUERY: top_products_by_category]
WITH product_sales AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        SUM(oi.quantity) AS units_sold,
        ROUND(SUM(oi.quantity * oi.unit_price * (1.0 - oi.discount_pct)), 2) AS net_revenue,
        ROUND(AVG(r.rating), 2) AS avg_rating
    FROM products p
    JOIN order_items oi ON oi.product_id = p.product_id
    JOIN orders o ON o.order_id = oi.order_id
    LEFT JOIN reviews r ON r.product_id = p.product_id AND r.order_id = o.order_id
    WHERE o.status = 'Completed'
    GROUP BY p.product_id, p.product_name, p.category
),
ranked AS (
    SELECT
        *,
        DENSE_RANK() OVER (PARTITION BY category ORDER BY net_revenue DESC) AS category_rank
    FROM product_sales
)
SELECT
    category,
    category_rank,
    product_name,
    units_sold,
    net_revenue,
    COALESCE(avg_rating, 0.0) AS avg_rating
FROM ranked
WHERE category_rank <= 3
ORDER BY category, category_rank;

-- [QUERY: rfm_segmentation]
WITH scored AS (
    SELECT
        customer_id,
        full_name,
        city,
        recency_days,
        frequency,
        monetary,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(4) OVER (ORDER BY frequency ASC) AS f_score,
        NTILE(4) OVER (ORDER BY monetary ASC) AS m_score
    FROM vw_customer_rfm
),
labeled AS (
    SELECT
        *,
        (r_score + f_score + m_score) AS rfm_total,
        CASE
            WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Champions'
            WHEN f_score >= 3 AND m_score >= 2 THEN 'Loyal Customers'
            WHEN r_score <= 2 AND m_score >= 3 THEN 'At Risk (High Value)'
            WHEN r_score >= 3 AND frequency = 1 THEN 'New / Promising'
            ELSE 'Needs Attention'
        END AS rfm_segment
    FROM scored
)
SELECT
    rfm_segment,
    COUNT(*) AS customer_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS share_pct,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(frequency), 2) AS avg_orders,
    ROUND(AVG(monetary), 2) AS avg_lifetime_spend,
    ROUND(SUM(monetary), 2) AS total_segment_revenue
FROM labeled
GROUP BY rfm_segment
ORDER BY total_segment_revenue DESC;

-- [QUERY: cohort_retention]
WITH first_orders AS (
    SELECT
        customer_id,
        substr(MIN(order_date), 1, 7) AS cohort_month
    FROM orders
    WHERE status = 'Completed'
    GROUP BY customer_id
),
activity AS (
    SELECT
        fo.cohort_month,
        substr(o.order_date, 1, 7) AS activity_month,
        ((CAST(substr(o.order_date, 1, 4) AS INTEGER) - CAST(substr(fo.cohort_month, 1, 4) AS INTEGER)) * 12
         + (CAST(substr(o.order_date, 6, 2) AS INTEGER) - CAST(substr(fo.cohort_month, 6, 2) AS INTEGER))) AS month_index,
        COUNT(DISTINCT o.customer_id) AS active_customers
    FROM first_orders fo
    JOIN orders o ON o.customer_id = fo.customer_id
    WHERE o.status = 'Completed'
    GROUP BY fo.cohort_month, activity_month, month_index
),
cohort_sizes AS (
    SELECT cohort_month, active_customers AS cohort_size
    FROM activity
    WHERE month_index = 0
)
SELECT
    a.cohort_month,
    cs.cohort_size,
    a.month_index,
    a.active_customers,
    ROUND(100.0 * a.active_customers / cs.cohort_size, 1) AS retention_pct
FROM activity a
JOIN cohort_sizes cs ON cs.cohort_month = a.cohort_month
WHERE a.month_index BETWEEN 0 AND 5
ORDER BY a.cohort_month, a.month_index;

-- [QUERY: payment_method_breakdown]
SELECT
    p.payment_method,
    COUNT(*) AS total_transactions,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS usage_share_pct,
    ROUND(SUM(CASE WHEN o.status = 'Completed' THEN p.amount ELSE 0 END), 2) AS completed_volume,
    ROUND(100.0 * SUM(CASE WHEN o.status IN ('Cancelled', 'Returned') THEN 1 ELSE 0 END) / COUNT(*), 2) AS cancel_return_rate_pct
FROM payments p
JOIN orders o ON o.order_id = p.order_id
GROUP BY p.payment_method
ORDER BY completed_volume DESC;
