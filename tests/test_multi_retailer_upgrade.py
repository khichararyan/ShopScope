"""
Unit and Integration Tests for ShopScope Multi-Retailer Platform Upgrade
Tests:
  - Compatibility Engine rules (cross-category rejection, subcategory enforcement, variant handling)
  - Modular Retailer Connectors and Status endpoints
  - Multi-Retailer Cross-Store Search API (/api/retailers/search)
  - Data Sources Diagnostics Page (/data-sources)
  - Multi-Store Price Matrix & Historical Comparison Feeds
  - In-App Price Alerts, Toggle, and Notifications Lifecycle
  - Sync Service and Rate-Limiter policies
"""
import unittest
import json
from app import create_app
from database.db import get_db_cursor
from services.compatibility_engine import CompatibilityEngine
from services.alert_service import AlertService
from services.sync_service import SyncService

class TestMultiRetailerUpgrade(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

    # =========================================================================
    # 1. Compatibility Engine Unit Tests
    # =========================================================================

    def test_01_cross_category_comparison_rejected(self):
        """Rule 1: Products from different main categories must NEVER be compared."""
        # Product 75 is Smartphone (Electronics, cat_id=2)
        # Product 1 is Backpack (Men's Clothing, cat_id=3)
        res = CompatibilityEngine.validate_comparison([75, 1])
        self.assertFalse(res['is_compatible'])
        self.assertEqual(res['mode'], 'incompatible_category')
        self.assertIn("Incompatible Categories", res['error'])
        self.assertGreater(len(res['suggestions']), 0)

    def test_02_cross_tech_subcategory_comparison_rejected(self):
        """Rule 2 & 3: Smartphones should only be compared with smartphones, laptops with laptops."""
        # Product 75 is Smartphone (subcategory_id=1)
        # Product 79 is MacBook Air (subcategory_id=2)
        res = CompatibilityEngine.validate_comparison([75, 79])
        self.assertFalse(res['is_compatible'])
        self.assertEqual(res['mode'], 'incompatible_subcategory')
        self.assertIn("Incompatible Subcategories", res['error'])
        self.assertIn("Smartphones must be compared with smartphones", res['error'])

    def test_03_compatible_smartphones_allowed(self):
        """Compatible products within the same subcategory are allowed."""
        # Product 75 (iPhone 15) and Product 77 (Galaxy S24), both Smartphones (subcat 1)
        res = CompatibilityEngine.validate_comparison([75, 77])
        self.assertTrue(res['is_compatible'])
        self.assertEqual(res['subcategory_id'], 1)
        self.assertIsNone(res['error'])

    def test_04_single_product_provides_compatible_suggestions(self):
        """Single product selection provides compatible alternatives from the same subcategory."""
        res = CompatibilityEngine.validate_comparison([75])
        self.assertTrue(res['is_compatible'])
        self.assertEqual(res['mode'], 'single')
        self.assertGreater(len(res['suggestions']), 0)
        # Verify suggestions belong to the exact same subcategory
        for s in res['suggestions']:
            self.assertEqual(s['subcategory_name'], 'Smartphones & Mobiles')

    # =========================================================================
    # 2. Multi-Store Search API Tests
    # =========================================================================

    def test_05_multi_store_search_api(self):
        """Unified multi-retailer search aggregates products across stores."""
        res = self.client.get('/api/retailers/search?q=Apple')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertGreater(data['count'], 0)
        
        first = data['results'][0]
        self.assertIn('retailer_name', first)
        self.assertIn('selling_price_formatted', first)
        self.assertIn('₹', first['selling_price_formatted'])
        self.assertIn('product_url', first)

    def test_06_multi_store_search_retailer_filter(self):
        """Multi-store search filters results by specified retailers."""
        res = self.client.get('/api/retailers/search?q=Apple&retailers=amazon_in')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])
        for item in data['results']:
            self.assertEqual(item['retailer_code'], 'amazon_in')

    # =========================================================================
    # 3. Data Sources Hub & Status Diagnostics Tests
    # =========================================================================

    def test_07_data_sources_hub_page(self):
        """Verify dedicated /data-sources hub page renders connection statuses."""
        res = self.client.get('/data-sources')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Connected Retailers &amp; Data Feeds", content)
        self.assertIn("Amazon India", content)
        self.assertIn("Flipkart", content)
        self.assertIn("Rate Limit", content)
        self.assertIn("Sync All Feeds Now", content)

    def test_08_api_retailers_status(self):
        """Verify JSON status endpoint returns connector diagnostics."""
        res = self.client.get('/api/retailers/status')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertGreaterEqual(len(data['retailers']), 3)
        codes = [r['code'] for r in data['retailers']]
        self.assertIn('amazon_in', codes)
        self.assertIn('flipkart', codes)
        self.assertIn('croma', codes)

    # =========================================================================
    # 4. Multi-Retailer Product Detail API Tests
    # =========================================================================

    def test_09_api_product_retailers(self):
        """Verify fetching multi-store pricing matrix for a product."""
        res = self.client.get('/api/products/75/retailers')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertGreater(data['count'], 0)
        self.assertIsNotNone(data['lowest_price'])
        
        # Check that lowest price is marked
        has_lowest = any(item.get('is_lowest') for item in data['listings'])
        self.assertTrue(has_lowest)

    def test_10_api_multi_price_history(self):
        """Verify multi-line retailer price history feed for Chart.js."""
        res = self.client.get('/api/products/75/multi-price-history')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertIn('labels', data)
        self.assertIn('datasets', data)
        self.assertGreater(len(data['datasets']), 0)

    # =========================================================================
    # 5. In-App Price Alerts & Notifications Lifecycle Tests
    # =========================================================================

    def test_11_create_price_alert_unauthorized(self):
        """Unauthenticated user cannot create a price alert."""
        res = self.client.post('/api/alerts/create',
                               data=json.dumps({'product_id': 75, 'target_price': 55000}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 401)

    def test_12_price_alert_lifecycle(self):
        """Full lifecycle: create alert, toggle status, evaluate trigger, delete alert."""
        # 1. Simulate logged in customer
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['email'] = 'john.doe@example.com'
            sess['full_name'] = 'John Doe'
            sess['role'] = 'customer'

        # 2. Create alert with target price higher than current to trigger notification
        res = self.client.post('/api/alerts/create',
                               data=json.dumps({'product_id': 75, 'target_price': 999999}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 201)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        alert_id = data['alert']['alert_id']

        # 3. Verify notification was generated
        notif_res = self.client.get('/api/notifications')
        self.assertEqual(notif_res.status_code, 200)
        notif_data = json.loads(notif_res.get_data(as_text=True))
        self.assertGreaterEqual(len(notif_data['notifications']), 1)

        # 4. Toggle alert status
        toggle_res = self.client.post(f'/api/alerts/{alert_id}/toggle')
        self.assertEqual(toggle_res.status_code, 200)
        toggle_data = json.loads(toggle_res.get_data(as_text=True))
        self.assertFalse(toggle_data['is_active'])

        # 5. Delete alert
        del_res = self.client.post(f'/api/alerts/{alert_id}/delete')
        self.assertEqual(del_res.status_code, 200)
        del_data = json.loads(del_res.get_data(as_text=True))
        self.assertEqual(del_data['status'], 'success')

    # =========================================================================
    # 6. Retailer Background Sync & Rate Limiter Tests
    # =========================================================================

    def test_13_sync_service_execution(self):
        """Verify sync service executes without error and updates sync metadata."""
        result = SyncService.sync_single_retailer('croma')
        self.assertTrue(result['success'])
        self.assertGreater(result['synced_count'], 0)
        self.assertIn('synced_at', result)

    def test_14_compare_api_strict_mode_rejection(self):
        """Verify /api/compare?strict=1 rejects incompatible categories with HTTP 400."""
        # Product 75 (Smartphone) vs Product 1 (Backpack) with strict=1
        res = self.client.get('/api/compare?ids=75,1&strict=1')
        self.assertEqual(res.status_code, 400)
        data = json.loads(res.get_data(as_text=True))
        self.assertFalse(data['is_compatible'])
        self.assertIn("Incompatible Categories", data['message'])

if __name__ == '__main__':
    unittest.main()
