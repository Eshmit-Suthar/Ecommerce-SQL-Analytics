# E-Commerce Sales & Customer Retention Analytics (SQL + BI Dashboard)

An end-to-end relational SQL analytics and Business Intelligence dashboard built on a **6-table normalized (3NF) e-commerce schema** (`customers`, `products`, `orders`, `order_items`, `payments`, `reviews`), using **reusable SQL Views, CTEs, and Window Functions** (`LAG`, `DENSE_RANK`, `NTILE`, running `SUM() OVER`) visualized in **Streamlit**.

---

## Database Schema (6 Normalized Tables + 3 Views)

- **`customers`**: `customer_id`, `full_name`, `email`, `city`, `acquisition_channel`, `signup_date`
- **`products`**: `product_id`, `product_name`, `category` (6 categories, 44 SKUs), `unit_price`, `cost_price`
- **`orders`**: `order_id`, `customer_id` (FK), `order_date`, `status` (`Completed`, `Cancelled`, `Returned`)
- **`order_items`**: `order_item_id`, `order_id` (FK), `product_id` (FK), `quantity`, `unit_price`, `discount_pct`
- **`payments`**: `payment_id`, `order_id` (FK), `payment_method`, `amount`, `payment_status`
- **`reviews`**: `review_id`, `order_id` (FK), `customer_id` (FK), `product_id` (FK), `rating`, `review_date`

**Reusable SQL Views (`sql/schema.sql`):**
- `vw_order_revenue` — Order-level gross amount, discount-adjusted net revenue, and gross profit
- `vw_category_performance` — Category revenue, units sold, issue rate, and average ratings
- `vw_customer_rfm` — Customer-level Recency, Frequency, and Monetary metrics

---

## Key Analytical Findings (6,500 Orders / 2,000 Customers)

- **Revenue & Margin:** `5,670` completed orders generating **INR 20,362,819** net revenue at a **40.52% gross margin** (`INR 3,591` AOV; `12.77%` overall cancel/return rate).
- **Payment Risk Insight:** **UPI** accounts for **44.7%** of all transactions (`11.01%` issue rate), while **Cash on Delivery (COD)** exhibits a **28.59%** cancel/return rate—over **2.5×** higher than prepaid methods.
- **RFM Segmentation (`NTILE(4)`):** **Champions** (`30.7%` of active buyers, `8.1` avg orders) generate **INR 13.92M** (~68.3% of total completed revenue).
- **Category Leaders (`DENSE_RANK`):** Top-3 ranked products per category across Electronics, Home & Kitchen, Fashion, Fitness, Books, and Beauty.

---

## Project Structure

```text
Ecommerce-SQL-Analytics/
├── app.py                     # Streamlit 4-view BI dashboard
├── requirements.txt           # Python dependencies
├── sql/
│   ├── schema.sql             # 6-table 3NF DDL, indexes, and 3 reusable SQL views
│   └── analytics_queries.sql  # Named CTE + window-function analytical queries
├── src/
│   ├── seed_db.py             # Deterministic data generator & SQLite loader
│   └── analytics.py           # Query runner and executive KPI calculations
├── tests/
│   └── test_analytics.py      # SQL schema, query, and Streamlit AppTest suite
└── data/
    └── ecommerce.db           # Generated SQLite database
```

---

## Setup & Execution

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Seed the 6-table SQLite database
python -m src.seed_db

# 3. Print CLI SQL analytics report
python -m src.analytics

# 4. Run automated SQL + Streamlit AppTest suite
python -m unittest discover -s tests -v

# 5. Launch the interactive BI dashboard
streamlit run app.py
```
