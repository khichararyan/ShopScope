import os
import sys
import unittest
import json

# Ensure project root is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app import create_app
from database.db import check_mysql_connection

class TestShopScopePhase2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    def test_01_db_connection(self):
        """Verify MySQL connectivity via config."""
        success, msg = check_mysql_connection()
        self.assertTrue(success, f"Database connection failed: {msg}")

    def test_02_homepage_rendering(self):
        """Verify Homepage (/) renders ShopScope branding, stats, and featured products."""
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("ShopScope", content)
        self.assertIn("Smart E-Commerce", content)
        self.assertIn("Products in Database", content)
        self.assertIn("Featured High-Rated Products", content)

    def test_03_about_page(self):
        """Verify About page renders DBMS concepts."""
        res = self.client.get('/about')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Relational Database Design (3NF)", content)
        self.assertIn("trg_after_product_price_update", content)

    def test_04_product_explorer_html(self):
        """Verify /products page renders explorer layout and sidebar filters."""
        res = self.client.get('/products')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Search Catalog", content)
        self.assertIn("Categories", content)
        self.assertIn("Price Range", content)
        self.assertIn("Customer Rating", content)
        self.assertIn("Sort by:", content)

    def test_05_api_all_products(self):
        """Verify /api/products returns all products from MySQL."""
        res = self.client.get('/api/products')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertGreaterEqual(data['count'], 20)
        self.assertGreaterEqual(len(data['products']), 20)
        # Check first product structure
        p1 = data['products'][0]
        self.assertIn('title', p1)
        self.assertIn('current_price', p1)
        self.assertIn('rating_rate', p1)
        self.assertIn('category_name', p1)

    def test_06_keyword_search(self):
        """Verify keyword search returns matching items."""
        res = self.client.get('/api/products?q=jacket')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertGreater(data['count'], 0)
        for p in data['products']:
            text = (p['title'] + ' ' + p['description']).lower()
            self.assertIn('jacket', text)

    def test_07_category_filter(self):
        """Verify category filtering by slug."""
        res = self.client.get('/api/products?category=electronics')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertGreater(data['count'], 0)
        for p in data['products']:
            self.assertEqual(p['category_slug'], 'electronics')

    def test_08_price_filter(self):
        """Verify min and max price constraints."""
        res = self.client.get('/api/products?min_price=20&max_price=100')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertGreater(data['count'], 0)
        for p in data['products']:
            self.assertGreaterEqual(p['current_price'], 20.0)
            self.assertLessEqual(p['current_price'], 100.0)

    def test_09_rating_filter(self):
        """Verify minimum rating filter."""
        res = self.client.get('/api/products?min_rating=4.0')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertGreater(data['count'], 0)
        for p in data['products']:
            self.assertGreaterEqual(p['rating_rate'], 4.0)

    def test_10_sorting_price_asc(self):
        """Verify price sorting in ascending order."""
        res = self.client.get('/api/products?sort=price_asc')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        prices = [p['current_price'] for p in data['products']]
        self.assertEqual(prices, sorted(prices))

    def test_11_sorting_price_desc(self):
        """Verify price sorting in descending order."""
        res = self.client.get('/api/products?sort=price_desc')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        prices = [p['current_price'] for p in data['products']]
        self.assertEqual(prices, sorted(prices, reverse=True))

    def test_12_sorting_rating_desc(self):
        """Verify rating sorting in descending order."""
        res = self.client.get('/api/products?sort=rating_desc')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        ratings = [p['rating_rate'] for p in data['products']]
        self.assertEqual(ratings, sorted(ratings, reverse=True))

    def test_13_product_detail_page(self):
        """Verify individual product view."""
        res = self.client.get('/products/1')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Fjallraven", content)
        self.assertIn("Current Price", content)
        self.assertIn("Product Overview", content)

    def test_14_product_detail_404(self):
        """Verify non-existent product returns 404."""
        res = self.client.get('/products/999999')
        self.assertEqual(res.status_code, 404)

    def test_15_sql_injection_resilience(self):
        """Verify malicious inputs are neutralized by parameterized queries."""
        malicious_input = "' OR '1'='1"
        res = self.client.get(f"/api/products?q={malicious_input}")
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        # The query will execute safely without leaking all rows through injection
        self.assertEqual(data['count'], 0)

if __name__ == '__main__':
    unittest.main()
