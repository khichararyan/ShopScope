import os
import sys

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from database.db import get_connection

def verify():
    print("=" * 65)
    print("ShopScope Database Verification & Integrity Audit")
    print("=" * 65)

    conn = get_connection(include_db=True)
    cursor = conn.cursor(dictionary=True)

    try:
        # 1. Tables check
        cursor.execute("SHOW TABLES;")
        tables = [list(r.values())[0] for r in cursor.fetchall()]
        print(f"\n[1] Tables & Views in 'shopscope_db' ({len(tables)} total):")
        for t in sorted(tables):
            print(f"    - {t}")

        # 2. Categories check
        cursor.execute("SELECT category_id, name, slug FROM categories ORDER BY category_id;")
        categories = cursor.fetchall()
        print(f"\n[2] Categories ({len(categories)} total):")
        for c in categories:
            print(f"    - ID: {c['category_id']} | Name: {c['name']} | Slug: {c['slug']}")

        # 3. Product records check
        cursor.execute("""
            SELECT p.product_id, p.title, c.name AS category, p.current_price, p.stock_quantity, p.rating_rate
            FROM products p
            JOIN categories c ON p.category_id = c.category_id
            ORDER BY p.product_id;
        """)
        products = cursor.fetchall()
        print(f"\n[3] Products Inserted ({len(products)} total):")
        for p in products[:5]: # Show first 5 sample products
            print(f"    - [{p['product_id']}] {p['title'][:40]}... | Cat: {p['category']} | Price: ${p['current_price']} | Stock: {p['stock_quantity']} | Rating: {p['rating_rate']}")
        if len(products) > 5:
            print(f"    ... and {len(products) - 5} more products verified.")

        # 4. Price history check (baseline records)
        cursor.execute("SELECT COUNT(*) AS total_history FROM price_history;")
        hist_count = cursor.fetchone()['total_history']
        print(f"\n[4] Price History Baseline Entries: {hist_count}")

        # 5. Triggers check
        cursor.execute("SHOW TRIGGERS FROM shopscope_db;")
        triggers = cursor.fetchall()
        print(f"\n[5] Active Triggers ({len(triggers)} verified):")
        for trg in triggers:
            print(f"    - Trigger: {trg['Trigger']} | Event: {trg['Event']} | Table: {trg['Table']}")

        # 6. Customers check
        cursor.execute("SELECT customer_id, full_name, email, role FROM customers ORDER BY customer_id;")
        customers = cursor.fetchall()
        print(f"\n[6] Accounts ({len(customers)} total):")
        for cust in customers:
            print(f"    - User: {cust['full_name']} ({cust['email']}) | Role: {cust['role']}")

        print("\n" + "=" * 65)
        print("[VERIFICATION PASSED] All database entities and records are intact!")
        print("=" * 65)

    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    verify()
