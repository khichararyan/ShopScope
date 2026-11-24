"""
ShopScope Platform Upgrade - Additive Multi-Retailer Schema Migration
Creates subcategories, retailers, retailer_products, retailer_price_history,
price_alerts, and notifications tables. Enriches products with brand, model,
and subcategory attributes without disturbing existing tables or records.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import get_db_cursor

def run_migration():
    print("[MIGRATION] Running ShopScope Multi-Retailer additive database migrations...")
    with get_db_cursor(commit=True) as cursor:
        # 1. Subcategories Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS subcategories (
                subcategory_id INT AUTO_INCREMENT PRIMARY KEY,
                category_id INT NOT NULL,
                name VARCHAR(100) NOT NULL,
                slug VARCHAR(100) NOT NULL UNIQUE,
                description TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_subcat_category FOREIGN KEY (category_id) 
                    REFERENCES categories(category_id) ON UPDATE CASCADE ON DELETE RESTRICT
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'subcategories' ready.")

        # 2. Additive columns on products table (checked one by one safely)
        cursor.execute("DESCRIBE products;")
        desc_rows = cursor.fetchall()
        existing_cols = [row.get('Field', row.get(0)) for row in desc_rows]

        if 'subcategory_id' not in existing_cols:
            cursor.execute("ALTER TABLE products ADD COLUMN subcategory_id INT NULL AFTER category_id;")
            cursor.execute("""
                ALTER TABLE products 
                ADD CONSTRAINT fk_products_subcat 
                FOREIGN KEY (subcategory_id) REFERENCES subcategories(subcategory_id) 
                ON UPDATE CASCADE ON DELETE SET NULL;
            """)
            print("[MIGRATION] Column 'subcategory_id' added to 'products'.")

        if 'brand' not in existing_cols:
            cursor.execute("ALTER TABLE products ADD COLUMN brand VARCHAR(100) NULL AFTER title;")
            cursor.execute("CREATE INDEX idx_products_brand ON products(brand);")
            print("[MIGRATION] Column 'brand' added to 'products'.")

        if 'model_number' not in existing_cols:
            cursor.execute("ALTER TABLE products ADD COLUMN model_number VARCHAR(100) NULL AFTER brand;")
            print("[MIGRATION] Column 'model_number' added to 'products'.")

        if 'variant_details' not in existing_cols:
            cursor.execute("ALTER TABLE products ADD COLUMN variant_details VARCHAR(255) NULL AFTER model_number;")
            print("[MIGRATION] Column 'variant_details' added to 'products'.")

        if 'gtin_ean' not in existing_cols:
            cursor.execute("ALTER TABLE products ADD COLUMN gtin_ean VARCHAR(50) NULL AFTER variant_details;")
            print("[MIGRATION] Column 'gtin_ean' added to 'products'.")

        if 'mrp_inr' not in existing_cols:
            cursor.execute("ALTER TABLE products ADD COLUMN mrp_inr DECIMAL(10, 2) NULL AFTER current_price;")
            print("[MIGRATION] Column 'mrp_inr' added to 'products'.")

        if 'is_demo' not in existing_cols:
            cursor.execute("ALTER TABLE products ADD COLUMN is_demo BOOLEAN NOT NULL DEFAULT FALSE AFTER rating_count;")
            print("[MIGRATION] Column 'is_demo' added to 'products'.")

        # 3. Retailers Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS retailers (
                retailer_id INT AUTO_INCREMENT PRIMARY KEY,
                retailer_code VARCHAR(50) NOT NULL UNIQUE,
                name VARCHAR(100) NOT NULL,
                slug VARCHAR(100) NOT NULL UNIQUE,
                website_url VARCHAR(255) NOT NULL,
                logo_url VARCHAR(500) NULL,
                status ENUM('active', 'awaiting_credentials', 'rate_limited', 'demo_sample', 'disabled') NOT NULL DEFAULT 'awaiting_credentials',
                rate_limit_per_minute INT NOT NULL DEFAULT 60,
                sync_interval_minutes INT NOT NULL DEFAULT 360,
                last_sync_at DATETIME NULL,
                last_error_message TEXT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'retailers' ready.")

        # 4. Retailer Products Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS retailer_products (
                retailer_product_id INT AUTO_INCREMENT PRIMARY KEY,
                product_id INT NOT NULL,
                retailer_id INT NOT NULL,
                retailer_sku VARCHAR(100) NOT NULL,
                product_url VARCHAR(1000) NOT NULL,
                affiliate_url VARCHAR(1000) NULL,
                brand VARCHAR(100) NULL,
                model_number VARCHAR(100) NULL,
                gtin_ean VARCHAR(50) NULL,
                mrp DECIMAL(10, 2) NULL,
                selling_price DECIMAL(10, 2) NOT NULL,
                currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                discount_percent DECIMAL(5, 2) DEFAULT 0.00,
                in_stock BOOLEAN NOT NULL DEFAULT TRUE,
                stock_status VARCHAR(50) DEFAULT 'In Stock',
                rating_rate DECIMAL(3, 2) NULL DEFAULT 0.00,
                rating_count INT NULL DEFAULT 0,
                last_checked_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                data_source ENUM('verified_api', 'authorised_feed', 'demo_sample') NOT NULL DEFAULT 'verified_api',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                CONSTRAINT fk_rp_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON UPDATE CASCADE ON DELETE CASCADE,
                CONSTRAINT fk_rp_retailer FOREIGN KEY (retailer_id) REFERENCES retailers(retailer_id) ON UPDATE CASCADE ON DELETE RESTRICT,
                CONSTRAINT uk_retailer_sku UNIQUE (retailer_id, retailer_sku)
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'retailer_products' ready.")

        # 5. Retailer Price History Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS retailer_price_history (
                retailer_history_id INT AUTO_INCREMENT PRIMARY KEY,
                retailer_product_id INT NOT NULL,
                product_id INT NOT NULL,
                retailer_id INT NOT NULL,
                observed_price DECIMAL(10, 2) NOT NULL,
                mrp DECIMAL(10, 2) NULL,
                currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                in_stock BOOLEAN NOT NULL DEFAULT TRUE,
                data_source ENUM('verified_api', 'authorised_feed', 'demo_sample') NOT NULL DEFAULT 'verified_api',
                observed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_rph_retailer_product FOREIGN KEY (retailer_product_id) REFERENCES retailer_products(retailer_product_id) ON UPDATE CASCADE ON DELETE CASCADE,
                CONSTRAINT fk_rph_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON UPDATE CASCADE ON DELETE CASCADE,
                CONSTRAINT fk_rph_retailer FOREIGN KEY (retailer_id) REFERENCES retailers(retailer_id) ON UPDATE CASCADE ON DELETE CASCADE
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'retailer_price_history' ready.")

        # 6. Price Alerts Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS price_alerts (
                alert_id INT AUTO_INCREMENT PRIMARY KEY,
                customer_id INT NOT NULL,
                product_id INT NOT NULL,
                retailer_id INT NULL,
                target_price DECIMAL(10, 2) NOT NULL,
                currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                initial_price DECIMAL(10, 2) NOT NULL,
                is_active BOOLEAN NOT NULL DEFAULT TRUE,
                last_triggered_at DATETIME NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                CONSTRAINT fk_pa_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON UPDATE CASCADE ON DELETE CASCADE,
                CONSTRAINT fk_pa_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON UPDATE CASCADE ON DELETE CASCADE,
                CONSTRAINT fk_pa_retailer FOREIGN KEY (retailer_id) REFERENCES retailers(retailer_id) ON UPDATE CASCADE ON DELETE SET NULL,
                CONSTRAINT chk_target_price CHECK (target_price > 0)
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'price_alerts' ready.")

        # 7. Notifications Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                notification_id INT AUTO_INCREMENT PRIMARY KEY,
                customer_id INT NOT NULL,
                alert_id INT NULL,
                product_id INT NOT NULL,
                retailer_id INT NULL,
                title VARCHAR(255) NOT NULL,
                message TEXT NOT NULL,
                trigger_price DECIMAL(10, 2) NOT NULL,
                target_price DECIMAL(10, 2) NOT NULL,
                product_url VARCHAR(1000) NULL,
                is_read BOOLEAN NOT NULL DEFAULT FALSE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_notif_customer FOREIGN KEY (customer_id) REFERENCES customers(customer_id) ON UPDATE CASCADE ON DELETE CASCADE,
                CONSTRAINT fk_notif_alert FOREIGN KEY (alert_id) REFERENCES price_alerts(alert_id) ON UPDATE CASCADE ON DELETE SET NULL,
                CONSTRAINT fk_notif_product FOREIGN KEY (product_id) REFERENCES products(product_id) ON UPDATE CASCADE ON DELETE CASCADE,
                CONSTRAINT fk_notif_retailer FOREIGN KEY (retailer_id) REFERENCES retailers(retailer_id) ON UPDATE CASCADE ON DELETE SET NULL
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'notifications' ready.")

    print("[MIGRATION] All multi-retailer additive tables and columns created successfully!")

if __name__ == '__main__':
    run_migration()
