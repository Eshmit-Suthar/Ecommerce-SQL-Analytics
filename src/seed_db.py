"""Deterministic e-commerce data generator and 6-table SQLite loader."""

from __future__ import annotations

from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
import sqlite3
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PROJECT_ROOT / "sql" / "schema.sql"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "ecommerce.db"

CITIES = ["Pune", "Mumbai", "Bengaluru", "Delhi", "Hyderabad", "Jaipur", "Ahmedabad", "Chennai"]
CHANNELS = ["Organic", "Social", "Referral", "Paid Search"]
CHANNEL_WEIGHTS = [0.38, 0.25, 0.17, 0.20]

PRODUCT_CATALOG: list[tuple[str, str, float, float]] = [
    ("Wireless Noise-Canceling Headphones", "Electronics", 3499.0, 2050.0),
    ("Mechanical Gaming Keyboard", "Electronics", 2899.0, 1650.0),
    ("USB-C 65W GaN Fast Charger", "Electronics", 1499.0, 780.0),
    ("27-inch IPS Monitor", "Electronics", 14999.0, 10800.0),
    ("Smart Fitness Band", "Electronics", 2299.0, 1250.0),
    ("Portable SSD 1TB", "Electronics", 6999.0, 4800.0),
    ("Webcam 1080p Autofocus", "Electronics", 1999.0, 1080.0),
    ("Bluetooth Desk Speaker", "Electronics", 2499.0, 1380.0),
    ("Cotton Crewneck T-Shirt", "Fashion", 699.0, 290.0),
    ("Slim Fit Chino Trousers", "Fashion", 1599.0, 720.0),
    ("Running Sneakers", "Fashion", 2799.0, 1450.0),
    ("Denim Casual Jacket", "Fashion", 2499.0, 1280.0),
    ("Polarized UV Sunglasses", "Fashion", 1199.0, 480.0),
    ("Leather Everyday Backpack", "Fashion", 2999.0, 1520.0),
    ("Formal Oxford Shirt", "Fashion", 1399.0, 620.0),
    ("Sports Track Pants", "Fashion", 999.0, 440.0),
    ("Stainless Steel Insulated Bottle", "Home & Kitchen", 799.0, 330.0),
    ("Ceramic Pour-Over Coffee Set", "Home & Kitchen", 1299.0, 580.0),
    ("Non-Stick Induction Frying Pan", "Home & Kitchen", 1499.0, 710.0),
    ("LED Adjustable Desk Lamp", "Home & Kitchen", 1199.0, 560.0),
    ("Air Fryer 4.5L Digital", "Home & Kitchen", 5499.0, 3450.0),
    ("Cotton Bed Sheet Queen Set", "Home & Kitchen", 1699.0, 820.0),
    ("Airtight Glass Storage Jars (6-Pack)", "Home & Kitchen", 949.0, 430.0),
    ("Memory Foam Ergonomic Pillow", "Home & Kitchen", 1399.0, 640.0),
    ("Designing Data-Intensive Applications", "Books", 1250.0, 680.0),
    ("Python for Data Analysis", "Books", 899.0, 460.0),
    ("Clean Code Handbook", "Books", 799.0, 410.0),
    ("SQL Performance Explained", "Books", 749.0, 380.0),
    ("Deep Learning Foundations", "Books", 1099.0, 590.0),
    ("Atomic Habits Paperback", "Books", 499.0, 230.0),
    ("System Design Interview Guide", "Books", 949.0, 490.0),
    ("Statistics for Experimenters", "Books", 849.0, 430.0),
    ("TPE Anti-Slip Yoga Mat", "Fitness", 1099.0, 490.0),
    ("Adjustable Dumbbell Pair 10kg", "Fitness", 2699.0, 1580.0),
    ("Resistance Bands Set (5 Levels)", "Fitness", 699.0, 280.0),
    ("Digital Jump Rope Counter", "Fitness", 599.0, 240.0),
    ("Foam Muscle Recovery Roller", "Fitness", 899.0, 390.0),
    ("Whey Protein Isolate 1kg", "Fitness", 2499.0, 1520.0),
    ("Vitamin C Brightening Serum", "Beauty", 649.0, 240.0),
    ("Broad Spectrum Sunscreen SPF 50", "Beauty", 549.0, 210.0),
    ("Hydrating Hyaluronic Gel Moisturizer", "Beauty", 599.0, 230.0),
    ("Argan Oil Hair Repair Mask", "Beauty", 699.0, 280.0),
    ("Charcoal Gentle Face Cleanser", "Beauty", 399.0, 150.0),
    ("Matte Lip & Cheek Tint", "Beauty", 499.0, 180.0),
]

PAYMENT_METHODS = ["UPI", "Credit Card", "Debit Card", "Net Banking", "COD"]
PAYMENT_WEIGHTS = [0.44, 0.24, 0.14, 0.08, 0.10]


def seed_ecommerce_db(
    db_path: Path = DEFAULT_DB_PATH,
    n_customers: int = 2000,
    n_orders: int = 6500,
    seed: int = 42,
) -> dict[str, int]:
    """Create schema and populate all 6 normalized tables in SQLite."""
    rng = np.random.default_rng(seed)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")

    start_date = date(2025, 12, 1)
    end_date = date(2026, 11, 30)
    total_days = (end_date - start_date).days

    # 1. Customers
    customers_rows: list[tuple[int, str, str, str, str, str]] = []
    signup_dates: list[date] = []
    for cid in range(1, n_customers + 1):
        signup_offset = int(rng.integers(0, max(1, total_days - 30)))
        sdate = start_date + timedelta(days=signup_offset)
        signup_dates.append(sdate)
        city = str(rng.choice(CITIES))
        channel = str(rng.choice(CHANNELS, p=CHANNEL_WEIGHTS))
        customers_rows.append(
            (cid, f"Customer {cid:04d}", f"customer{cid:04d}@example.com", city, channel, sdate.isoformat())
        )

    # 2. Products
    products_rows = [
        (pid, name, cat, price, cost)
        for pid, (name, cat, price, cost) in enumerate(PRODUCT_CATALOG, start=1)
    ]
    n_products = len(products_rows)

    # 3. Orders, Order Items, Payments, Reviews
    # Weight active customers with a pareto-like frequency distribution for realistic RFM tiers
    cust_weights = rng.pareto(1.8, size=n_customers) + 0.25
    cust_weights /= cust_weights.sum()

    orders_rows: list[tuple[int, int, str, str]] = []
    items_rows: list[tuple[int, int, int, int, float, float]] = []
    payments_rows: list[tuple[int, int, str, float, str]] = []
    reviews_rows: list[tuple[int, int, int, int, int, str]] = []

    item_id = 1
    review_id = 1

    for oid in range(1, n_orders + 1):
        cid = int(rng.choice(np.arange(1, n_customers + 1), p=cust_weights))
        sdate = signup_dates[cid - 1]
        max_span = max(1, (end_date - sdate).days)
        odate = sdate + timedelta(days=int(rng.integers(0, max_span + 1)))

        pay_method = str(rng.choice(PAYMENT_METHODS, p=PAYMENT_WEIGHTS))
        # COD has realistically higher cancellation/return rate than prepaid UPI/Card
        if pay_method == "COD":
            status = str(rng.choice(["Completed", "Cancelled", "Returned"], p=[0.74, 0.17, 0.09]))
        else:
            status = str(rng.choice(["Completed", "Cancelled", "Returned"], p=[0.89, 0.06, 0.05]))

        orders_rows.append((oid, cid, odate.isoformat(), status))

        n_items = int(rng.choice([1, 2, 3], p=[0.58, 0.30, 0.12]))
        chosen_pids = rng.choice(np.arange(1, n_products + 1), size=n_items, replace=False)

        order_net_total = 0.0
        for pid in chosen_pids:
            pid_int = int(pid)
            unit_price = products_rows[pid_int - 1][3]
            qty = int(rng.choice([1, 2, 3], p=[0.76, 0.18, 0.06]))
            disc = float(rng.choice([0.0, 0.05, 0.10, 0.15, 0.20], p=[0.48, 0.18, 0.18, 0.10, 0.06]))
            items_rows.append((item_id, oid, pid_int, qty, unit_price, disc))
            order_net_total += qty * unit_price * (1.0 - disc)
            item_id += 1

            # Completed orders often receive product ratings
            if status == "Completed" and rng.random() < 0.42:
                rating = int(rng.choice([1, 2, 3, 4, 5], p=[0.04, 0.06, 0.14, 0.34, 0.42]))
                rdate = min(end_date, odate + timedelta(days=int(rng.integers(2, 15))))
                reviews_rows.append((review_id, oid, cid, pid_int, rating, rdate.isoformat()))
                review_id += 1

        pay_status = "Paid" if status == "Completed" else ("Refunded" if status == "Returned" else "Failed")
        payments_rows.append((oid, oid, pay_method, round(order_net_total, 2), pay_status))

    with closing(sqlite3.connect(db_path)) as conn:
        conn.executescript(schema_sql)
        with conn:
            conn.executemany("INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?)", customers_rows)
            conn.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?)", products_rows)
            conn.executemany("INSERT INTO orders VALUES (?, ?, ?, ?)", orders_rows)
            conn.executemany("INSERT INTO order_items VALUES (?, ?, ?, ?, ?, ?)", items_rows)
            conn.executemany("INSERT INTO payments VALUES (?, ?, ?, ?, ?)", payments_rows)
            conn.executemany("INSERT INTO reviews VALUES (?, ?, ?, ?, ?, ?)", reviews_rows)

    return {
        "customers": len(customers_rows),
        "products": len(products_rows),
        "orders": len(orders_rows),
        "order_items": len(items_rows),
        "payments": len(payments_rows),
        "reviews": len(reviews_rows),
    }


if __name__ == "__main__":
    counts = seed_ecommerce_db()
    print("Seeded ecommerce.db:", counts)
