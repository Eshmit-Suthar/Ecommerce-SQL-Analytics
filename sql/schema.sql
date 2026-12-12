-- 6-Table Normalized E-Commerce Relational Schema (3NF)
PRAGMA foreign_keys = ON;

DROP VIEW IF EXISTS vw_customer_rfm;
DROP VIEW IF EXISTS vw_category_performance;
DROP VIEW IF EXISTS vw_order_revenue;

DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS payments;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    city TEXT NOT NULL,
    acquisition_channel TEXT NOT NULL CHECK (acquisition_channel IN ('Organic', 'Social', 'Referral', 'Paid Search')),
    signup_date TEXT NOT NULL
);

CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    cost_price REAL NOT NULL CHECK (cost_price >= 0)
);

CREATE TABLE orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    order_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Completed', 'Cancelled', 'Returned')),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    discount_pct REAL NOT NULL DEFAULT 0.0 CHECK (discount_pct >= 0.0 AND discount_pct <= 0.5),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

CREATE TABLE payments (
    payment_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL UNIQUE,
    payment_method TEXT NOT NULL CHECK (payment_method IN ('UPI', 'Credit Card', 'Debit Card', 'Net Banking', 'COD')),
    amount REAL NOT NULL CHECK (amount >= 0),
    payment_status TEXT NOT NULL CHECK (payment_status IN ('Paid', 'Refunded', 'Failed')),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

CREATE TABLE reviews (
    review_id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    review_date TEXT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- Indexes for analytical join & time-series performance
CREATE INDEX idx_orders_customer_date ON orders(customer_id, order_date);
CREATE INDEX idx_orders_status ON orders(status);
CREATE INDEX idx_order_items_order_prod ON order_items(order_id, product_id);
CREATE INDEX idx_reviews_product ON reviews(product_id);

-- Reusable View 1: Order-level net revenue & gross profit
CREATE VIEW vw_order_revenue AS
SELECT
    o.order_id,
    o.customer_id,
    o.order_date,
    substr(o.order_date, 1, 7) AS order_month,
    o.status,
    ROUND(SUM(oi.quantity * oi.unit_price), 2) AS gross_amount,
    ROUND(SUM(oi.quantity * oi.unit_price * (1.0 - oi.discount_pct)), 2) AS net_revenue,
    ROUND(SUM(oi.quantity * p.cost_price), 2) AS total_cost,
    ROUND(SUM(oi.quantity * (oi.unit_price * (1.0 - oi.discount_pct) - p.cost_price)), 2) AS gross_profit
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p ON p.product_id = oi.product_id
GROUP BY o.order_id, o.customer_id, o.order_date, o.status;

-- Reusable View 2: Category revenue, units, cancellation rate, and average rating
CREATE VIEW vw_category_performance AS
WITH item_agg AS (
    SELECT
        p.category,
        COUNT(DISTINCT o.order_id) AS total_orders,
        SUM(CASE WHEN o.status = 'Completed' THEN oi.quantity ELSE 0 END) AS units_sold,
        ROUND(SUM(CASE WHEN o.status = 'Completed' THEN oi.quantity * oi.unit_price * (1.0 - oi.discount_pct) ELSE 0 END), 2) AS completed_revenue,
        ROUND(100.0 * COUNT(DISTINCT CASE WHEN o.status IN ('Cancelled', 'Returned') THEN o.order_id END) / NULLIF(COUNT(DISTINCT o.order_id), 0), 2) AS issue_rate_pct
    FROM products p
    JOIN order_items oi ON oi.product_id = p.product_id
    JOIN orders o ON o.order_id = oi.order_id
    GROUP BY p.category
),
rating_agg AS (
    SELECT
        p.category,
        ROUND(AVG(r.rating), 2) AS avg_rating,
        COUNT(r.review_id) AS review_count
    FROM products p
    LEFT JOIN reviews r ON r.product_id = p.product_id
    GROUP BY p.category
)
SELECT
    i.category,
    i.total_orders,
    i.units_sold,
    i.completed_revenue,
    i.issue_rate_pct,
    COALESCE(r.avg_rating, 0.0) AS avg_rating,
    COALESCE(r.review_count, 0) AS review_count
FROM item_agg i
LEFT JOIN rating_agg r ON r.category = i.category;

-- Reusable View 3: Customer RFM metrics (completed orders only)
CREATE VIEW vw_customer_rfm AS
WITH ref_date AS (
    SELECT MAX(order_date) AS max_date FROM orders
),
cust_orders AS (
    SELECT
        c.customer_id,
        c.full_name,
        c.city,
        MAX(CASE WHEN o.status = 'Completed' THEN o.order_date END) AS last_order_date,
        COUNT(DISTINCT CASE WHEN o.status = 'Completed' THEN o.order_id END) AS frequency,
        ROUND(COALESCE(SUM(CASE WHEN vor.status = 'Completed' THEN vor.net_revenue ELSE 0 END), 0), 2) AS monetary
    FROM customers c
    LEFT JOIN orders o ON o.customer_id = c.customer_id
    LEFT JOIN vw_order_revenue vor ON vor.order_id = o.order_id
    GROUP BY c.customer_id, c.full_name, c.city
)
SELECT
    co.customer_id,
    co.full_name,
    co.city,
    CAST(COALESCE(julianday(rd.max_date) - julianday(co.last_order_date), 999) AS INTEGER) AS recency_days,
    co.frequency,
    co.monetary
FROM cust_orders co
CROSS JOIN ref_date rd
WHERE co.frequency > 0;
