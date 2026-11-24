"""
ShopScope Platform Upgrade - Database Migration
Adds currency_cache and analysis_history tables safely without touching existing 7 tables.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import get_db_cursor

def run_migration():
    print("[MIGRATION] Running ShopScope Platform Upgrade database migrations...")
    with get_db_cursor(commit=True) as cursor:
        # 1. Currency Cache Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS currency_cache (
                cache_id INT AUTO_INCREMENT PRIMARY KEY,
                base_currency VARCHAR(10) NOT NULL DEFAULT 'USD',
                target_currency VARCHAR(10) NOT NULL DEFAULT 'INR',
                rate DECIMAL(12, 6) NOT NULL DEFAULT 93.929192,
                last_updated DATETIME NOT NULL,
                source VARCHAR(100) DEFAULT 'open.er-api.com',
                is_outdated BOOLEAN DEFAULT FALSE
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'currency_cache' ready.")

        # 2. Analysis History Table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                history_id INT AUTO_INCREMENT PRIMARY KEY,
                customer_id INT NULL,
                session_id VARCHAR(100) NOT NULL,
                filename VARCHAR(255) NOT NULL,
                file_size_bytes INT NOT NULL DEFAULT 0,
                row_count INT NOT NULL DEFAULT 0,
                column_count INT NOT NULL DEFAULT 0,
                dataset_type VARCHAR(100) DEFAULT 'General',
                selected_analyses TEXT NULL,
                insights_json LONGTEXT NULL,
                summary_stats_json LONGTEXT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_analysis_history_customer
                    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
                    ON UPDATE CASCADE ON DELETE CASCADE
            ) ENGINE=InnoDB;
        """)
        print("[MIGRATION] Table 'analysis_history' ready.")

    print("[MIGRATION] All upgrade migrations completed successfully!")

if __name__ == '__main__':
    run_migration()
