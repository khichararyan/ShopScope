"""
ShopScope Database Migration: Catalog Segregation & Search Indexing
Flags sample/demo products (IDs 1-20 from FakeStore baseline) as is_demo = TRUE,
ensures verified retailer tech products remain is_demo = FALSE,
and adds indexing on retailer_products and products for performant search.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import get_db_cursor

def run_migration():
    print("[MIGRATION] Starting catalog segregation and indexing...")
    with get_db_cursor(commit=True, dictionary=True) as cursor:
        # 1. Update is_demo flag for baseline sample items (IDs 1-20)
        cursor.execute("""
            UPDATE products
            SET is_demo = TRUE
            WHERE product_id <= 20;
        """)
        print(f"[MIGRATION] Flagged {cursor.rowcount} baseline products as is_demo = TRUE.")

        # 2. Ensure flagship tech products (IDs > 20) are marked as verified (is_demo = FALSE)
        cursor.execute("""
            UPDATE products
            SET is_demo = FALSE
            WHERE product_id > 20;
        """)
        print("[MIGRATION] Verified tech products marked as is_demo = FALSE.")

        # 3. Add index on products.is_demo if not exists
        cursor.execute("SHOW INDEX FROM products WHERE Key_name = 'idx_products_is_demo';")
        if not cursor.fetchall():
            cursor.execute("ALTER TABLE products ADD INDEX idx_products_is_demo (is_demo);")
            print("[MIGRATION] Index 'idx_products_is_demo' created.")

        # 4. Add composite search index on retailer_products
        cursor.execute("SHOW INDEX FROM retailer_products WHERE Key_name = 'idx_rp_search';")
        if not cursor.fetchall():
            cursor.execute("ALTER TABLE retailer_products ADD INDEX idx_rp_search (retailer_id, in_stock, selling_price);")
            print("[MIGRATION] Index 'idx_rp_search' created on 'retailer_products'.")

    print("[MIGRATION] Catalog segregation migration completed successfully!")

if __name__ == '__main__':
    run_migration()
