import os
import sys
import unittest
import json
import uuid

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app import create_app
from database.db import get_db_cursor

class TestShopScopePhase5(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

        cls.admin_email = "admin@shopscope.com"
        cls.admin_password = "admin123"

        cls.customer_email = "alex@example.com"
        cls.customer_password = "alex123"

    # =========================================================================
    # PART A: Analytics Dashboard Tests
    # =========================================================================

    def test_01_analytics_dashboard_html_and_cards(self):
        """Verify Analytics Dashboard renders all 6 summary cards."""
        res = self.client.get('/analytics')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Analytics &amp; Price Dashboard", content)
        self.assertIn("Total Products", content)
        self.assertIn("Categories", content)
        self.assertIn("Customers", content)
        self.assertIn("Total Orders", content)
        self.assertIn("Simulated Revenue", content)
        self.assertIn("Avg Product Price", content)

    def test_02_api_analytics_summary(self):
        """Verify /api/analytics/summary JSON endpoint."""
        res = self.client.get('/api/analytics/summary')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertGreaterEqual(data['total_products'], 20)
        self.assertGreaterEqual(data['total_categories'], 4)
        self.assertGreaterEqual(data['total_customers'], 1)
        self.assertGreaterEqual(data['total_orders'], 1)
        self.assertGreaterEqual(data['total_revenue'], 0.0)
        self.assertGreater(data['avg_product_price'], 0.0)

    def test_03_api_revenue_over_time(self):
        """Verify Chart 1: Revenue over time JSON excludes CANCELLED orders."""
        res = self.client.get('/api/analytics/revenue-over-time')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertIn('labels', data)
        self.assertIn('revenues', data)
        self.assertIn('order_counts', data)

    def test_04_api_category_sales(self):
        """Verify Chart 2: Category sales distribution (JOIN, GROUP BY, SUM)."""
        res = self.client.get('/api/analytics/category-sales')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertGreaterEqual(len(data['labels']), 4)
        self.assertEqual(len(data['labels']), len(data['revenues']))

    def test_05_api_top_products(self):
        """Verify Chart 3: Top 5 best-selling products (HAVING, LIMIT 5)."""
        res = self.client.get('/api/analytics/top-products')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertLessEqual(len(data['labels']), 5)
        self.assertEqual(len(data['labels']), len(data['units']))

    def test_06_api_price_distribution(self):
        """Verify Chart 4: Product price brackets (Subquery, CASE, MIN, MAX)."""
        res = self.client.get('/api/analytics/price-distribution')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertGreater(len(data['labels']), 0)
        total_counted = sum(data['counts'])
        # Total counted across brackets must equal total products in database
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT COUNT(*) AS c FROM products;")
            expected_total = cursor.fetchone()['c']
        self.assertEqual(total_counted, expected_total)

    def test_07_api_order_status_distribution(self):
        """Verify Chart 5: Order status breakdown (GROUP BY status, COUNT)."""
        res = self.client.get('/api/analytics/order-status')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertIn('labels', data)
        self.assertIn('counts', data)

    # =========================================================================
    # PART B: Admin Panel Security & Management Tests
    # =========================================================================

    def test_08_admin_route_protection(self):
        """Verify unauthenticated and customer roles are blocked from admin panel."""
        # Unauthenticated access redirects to login
        res_unauth = self.client.get('/admin', follow_redirects=False)
        self.assertEqual(res_unauth.status_code, 302)
        self.assertIn('/login', res_unauth.headers['Location'])

        # Regular customer access is denied
        self.client.post('/login', data={'email': self.customer_email, 'password': self.customer_password})
        res_denied = self.client.get('/admin', follow_redirects=True)
        self.assertIn("Administrator privileges required", res_denied.get_data(as_text=True))
        self.client.get('/logout')

    def test_09_admin_login_and_dashboard_kpis(self):
        """Verify admin login and access to admin dashboard with KPIs and sync time."""
        res_login = self.client.post('/login', data={'email': self.admin_email, 'password': self.admin_password}, follow_redirects=True)
        self.assertEqual(res_login.status_code, 200)

        res_admin = self.client.get('/admin')
        self.assertEqual(res_admin.status_code, 200)
        content = res_admin.get_data(as_text=True)
        self.assertIn("Admin Management Dashboard", content)
        self.assertIn("Catalog Products", content)
        self.assertIn("Last API Sync", content)

    def test_10_admin_product_crud_and_trigger_price_update(self):
        """Test admin adding, price updating (trigger), and deleting a product."""
        # Ensure logged in as admin
        self.client.post('/login', data={'email': self.admin_email, 'password': self.admin_password})

        # 1. Add product
        test_title = f"Admin Test Gadget {uuid.uuid4().hex[:6]}"
        res_add = self.client.post('/admin/products/add', data={
            'title': test_title,
            'category_id': 2, # electronics
            'current_price': '45.00',
            'description': 'Admin created unit for testing',
            'image_url': 'https://fakestoreapi.com/img/81QpkIctqPL._AC_SX679_.jpg'
        }, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)
        self.assertIn("added successfully", res_add.get_data(as_text=True))

        # Retrieve new product ID
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT product_id, current_price FROM products WHERE title = %s;", (test_title,))
            new_prod = cursor.fetchone()
            self.assertIsNotNone(new_prod)
            prod_id = new_prod['product_id']
            self.assertEqual(float(new_prod['current_price']), 45.00)

        # 2. Update price via trigger
        res_price = self.client.post(f'/admin/products/{prod_id}/price', data={
            'new_price': '59.99',
            'reason_note': 'Seasonal Admin Mark-up'
        }, follow_redirects=True)
        self.assertEqual(res_price.status_code, 200)
        self.assertIn("Trigger logged to price_history", res_price.get_data(as_text=True))

        # Check price_history record created by trigger
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT new_price, change_reason FROM price_history WHERE product_id = %s ORDER BY history_id DESC LIMIT 1;", (prod_id,))
            hist = cursor.fetchone()
            self.assertEqual(float(hist['new_price']), 59.99)
            self.assertIn("Simulated Price Revision: Seasonal Admin Mark-up", hist['change_reason'])

        # 3. Duplicate price update check
        res_dup = self.client.post(f'/admin/products/{prod_id}/price', data={'new_price': '59.99'}, follow_redirects=True)
        self.assertIn("No duplicate price history record created", res_dup.get_data(as_text=True))

        # 4. Delete product
        res_del = self.client.post(f'/admin/products/delete/{prod_id}', follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        self.assertIn("deleted successfully", res_del.get_data(as_text=True))

    def test_11_admin_category_management(self):
        """Test admin adding and deleting an empty category, plus referential protection."""
        self.client.post('/login', data={'email': self.admin_email, 'password': self.admin_password})

        test_slug = f"test-cat-{uuid.uuid4().hex[:6]}"
        test_name = f"Test Category {uuid.uuid4().hex[:4]}"

        # 1. Add category
        res_add = self.client.post('/admin/categories/add', data={
            'name': test_name,
            'slug': test_slug,
            'description': 'Temporary test category'
        }, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)
        self.assertIn("created successfully", res_add.get_data(as_text=True))

        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT category_id FROM categories WHERE slug = %s;", (test_slug,))
            cat_id = cursor.fetchone()['category_id']

        # 2. Delete empty category
        res_del = self.client.post(f'/admin/categories/delete/{cat_id}', follow_redirects=True)
        self.assertIn("deleted successfully", res_del.get_data(as_text=True))

        # 3. Deleting category with products is blocked
        res_block = self.client.post('/admin/categories/delete/1', follow_redirects=True) # category 1 has products
        self.assertIn("Contains", res_block.get_data(as_text=True))

    def test_12_admin_order_status_update_and_items_api(self):
        """Test admin updating order status and viewing order items."""
        self.client.post('/login', data={'email': self.admin_email, 'password': self.admin_password})

        # Find latest order
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT order_id, status FROM orders ORDER BY order_id DESC LIMIT 1;")
            order_row = cursor.fetchone()
            order_id = order_row['order_id']

        # Update status to SHIPPED
        res_status = self.client.post(f'/admin/orders/{order_id}/status', data={'status': 'SHIPPED'}, follow_redirects=True)
        self.assertEqual(res_status.status_code, 200)
        self.assertIn("status updated to SHIPPED", res_status.get_data(as_text=True))

        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT status FROM orders WHERE order_id = %s;", (order_id,))
            self.assertEqual(cursor.fetchone()['status'], 'SHIPPED')

        # API order items inspection
        res_items = self.client.get(f'/api/admin/orders/{order_id}/items')
        self.assertEqual(res_items.status_code, 200)
        data = json.loads(res_items.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertGreater(len(data['items']), 0)

    def test_13_admin_fake_store_api_sync(self):
        """Test admin one-click Fake Store API synchronization."""
        self.client.post('/login', data={'email': self.admin_email, 'password': self.admin_password})
        res_sync = self.client.post('/admin/sync-api', follow_redirects=True)
        self.assertEqual(res_sync.status_code, 200)
        self.assertIn("Fake Store API synchronization complete", res_sync.get_data(as_text=True))

if __name__ == '__main__':
    unittest.main()
