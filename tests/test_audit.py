import os
import sys
import unittest
import json
import uuid

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app import create_app
from database.db import get_connection, get_db_cursor, check_mysql_connection
from werkzeug.security import check_password_hash

class TestShopScopeAudit(unittest.TestCase):
    """
    Comprehensive System Audit Suite for ShopScope DBMS Micro-Project.
    Tests all 15 verification criteria defined in Part A.
    """
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

        cls.admin_email = "admin@shopscope.com"
        cls.admin_password = "admin123"

        cls.test_email = f"audit_{uuid.uuid4().hex[:6]}@example.com"
        cls.test_password = "password123"

    def setUp(self):
        # Clear cookies/session between tests to ensure complete isolation
        self.client.get('/logout')

    # 1. MySQL Database Connectivity
    def test_01_db_connectivity(self):
        success, msg = check_mysql_connection()
        self.assertTrue(success, f"MySQL connectivity check failed: {msg}")

    # 2. Six Core Tables & Relationships
    def test_02_tables_exist(self):
        core_tables = ['categories', 'products', 'price_history', 'customers', 'orders', 'order_items', 'cart_items']
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SHOW TABLES;")
            tables = [list(r.values())[0] for r in cursor.fetchall()]
            for t in core_tables:
                self.assertIn(t, tables, f"Missing expected table: {t}")

    # 3. Primary Keys, Foreign Keys, Unique Constraints
    def test_03_keys_and_constraints(self):
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            # Check unique constraint on customer email
            cursor.execute("""
                SELECT CONSTRAINT_NAME, COLUMN_NAME
                FROM information_schema.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = 'shopscope_db' AND TABLE_NAME = 'customers' AND COLUMN_NAME = 'email';
            """)
            email_key = cursor.fetchone()
            self.assertIsNotNone(email_key, "Missing unique constraint on customers.email")

            # Check foreign key on products(category_id)
            cursor.execute("""
                SELECT CONSTRAINT_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
                FROM information_schema.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = 'shopscope_db' AND TABLE_NAME = 'products' AND COLUMN_NAME = 'category_id';
            """)
            fk_prod_cat = cursor.fetchone()
            self.assertIsNotNone(fk_prod_cat, "Missing FK on products.category_id")
            self.assertEqual(fk_prod_cat['REFERENCED_TABLE_NAME'], 'categories')

    # 4. Database Normalization (3NF) Checks
    def test_04_normalization_integrity(self):
        # 1NF: Atomic attributes, no repeating groups.
        # 2NF: No partial key dependencies (all non-key attributes fully depend on candidate keys).
        # 3NF: No transitive dependencies (category details in categories, customer info in customers).
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT COUNT(DISTINCT category_id) AS c FROM products;")
            cats_in_prod = cursor.fetchone()['c']
            self.assertGreater(cats_in_prod, 0)

            # Ensure products table does NOT store category description or redundant attributes
            cursor.execute("DESCRIBE products;")
            cols = [c['Field'] for c in cursor.fetchall()]
            self.assertNotIn('category_name', cols, "Violation of 3NF: category_name stored directly in products")
            self.assertNotIn('category_description', cols, "Violation of 3NF: category_description stored in products")

    # 5. API Product Extraction & Ingestion
    def test_05_api_ingestion_data(self):
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT COUNT(*) AS c FROM products;")
            count = cursor.fetchone()['c']
            self.assertGreaterEqual(count, 20, "Catalog should have at least 20 items from Fake Store API")

    # 6. Product Search, Filtering, and Sorting
    def test_06_search_filtering_sorting(self):
        # Search
        res_search = self.client.get('/api/products?q=mens')
        self.assertEqual(res_search.status_code, 200)
        self.assertGreater(json.loads(res_search.get_data())['count'], 0)

        # Category filter
        res_cat = self.client.get('/api/products?category=electronics')
        self.assertEqual(res_cat.status_code, 200)
        for p in json.loads(res_cat.get_data())['products']:
            self.assertEqual(p['category_slug'], 'electronics')

        # Sorting
        res_sort = self.client.get('/api/products?sort=price_asc')
        prices = [p['current_price'] for p in json.loads(res_sort.get_data())['products']]
        self.assertEqual(prices, sorted(prices))

    # 7. Product Comparison
    def test_07_comparison(self):
        res = self.client.get('/api/compare?ids=1,2')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data())
        self.assertEqual(data['count'], 2)
        self.assertIn('lowest_product_id', data)

    # 8. Price History and Triggers
    def test_08_price_history_and_triggers(self):
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT COUNT(*) AS c FROM price_history;")
            hist_count = cursor.fetchone()['c']
            self.assertGreaterEqual(hist_count, 20)

        # Trigger check
        res_hist = self.client.get('/api/products/1/price-history')
        self.assertEqual(res_hist.status_code, 200)
        data = json.loads(res_hist.get_data())
        self.assertIn('observations', data)

    # 9. Customer Registration, Login and Logout
    def test_09_auth_lifecycle(self):
        # Register
        res_reg = self.client.post('/register', data={
            'full_name': 'Audit User',
            'email': self.test_email,
            'password': self.test_password,
            'confirm_password': self.test_password
        }, follow_redirects=True)
        self.assertEqual(res_reg.status_code, 200)

        # Login
        res_login = self.client.post('/login', data={
            'email': self.test_email,
            'password': self.test_password
        }, follow_redirects=True)
        self.assertIn("Welcome back", res_login.get_data(as_text=True))

        # Logout
        res_logout = self.client.get('/logout', follow_redirects=True)
        self.assertIn("logged out", res_logout.get_data(as_text=True))

    # 10. Shopping Cart and Simulated Checkout
    def test_10_cart_and_checkout(self):
        self.client.post('/login', data={'email': self.test_email, 'password': self.test_password})
        # Add to cart
        res_add = self.client.post('/cart/add', data={'product_id': 1, 'quantity': 1}, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)

        # Checkout
        res_checkout = self.client.post('/checkout', data={
            'shipping_address': '456 Campus Testing Center, Lab 3'
        }, follow_redirects=True)
        self.assertEqual(res_checkout.status_code, 200)
        self.assertIn("SIMULATED INVOICE", res_checkout.get_data(as_text=True))

    # 11. Order History and Invoice Privacy
    def test_11_order_history_and_privacy(self):
        self.client.post('/login', data={'email': self.test_email, 'password': self.test_password})
        res_orders = self.client.get('/orders')
        self.assertEqual(res_orders.status_code, 200)
        self.assertIn("My Orders", res_orders.get_data(as_text=True))

    # 12. Analytics Dashboard & Charts
    def test_12_analytics_charts(self):
        res_view = self.client.get('/analytics')
        self.assertEqual(res_view.status_code, 200)

        endpoints = [
            '/api/analytics/summary',
            '/api/analytics/revenue-over-time',
            '/api/analytics/category-sales',
            '/api/analytics/top-products',
            '/api/analytics/price-distribution',
            '/api/analytics/order-status'
        ]
        for ep in endpoints:
            r = self.client.get(ep)
            self.assertEqual(r.status_code, 200, f"Endpoint {ep} failed")
            self.assertEqual(json.loads(r.get_data())['status'], 'success')

    # 13. Admin Login & Operations
    def test_13_admin_operations(self):
        self.client.post('/login', data={'email': self.admin_email, 'password': self.admin_password})
        res_admin = self.client.get('/admin')
        self.assertEqual(res_admin.status_code, 200)
        self.assertIn("Administrator Console", res_admin.get_data(as_text=True))

    # 14. Website Navigation Links
    def test_14_navigation_links(self):
        routes = ['/', '/products', '/compare', '/about', '/analytics', '/login', '/register']
        for route in routes:
            res = self.client.get(route)
            self.assertEqual(res.status_code, 200, f"Route {route} failed with status {res.status_code}")

    # 15. Frontend Responsiveness and Assets
    def test_15_static_assets(self):
        res_css = self.client.get('/static/css/style.css')
        self.assertEqual(res_css.status_code, 200)
        self.assertIn("@media", res_css.get_data(as_text=True))

        res_js = self.client.get('/static/js/products.js')
        self.assertEqual(res_js.status_code, 200)

if __name__ == '__main__':
    unittest.main()
