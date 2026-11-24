"""
Tests for Live API Integration of Amazon, Flipkart, and Other E-Commerce Websites
for Price Comparison and Product Viewing.
"""

import unittest
import json
from app import create_app
from services.live_pricing_service import LivePricingService


class TestLiveApiIntegration(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()

    def test_01_live_pricing_service_listings_generation(self):
        """Verify LivePricingService supplies multi-retailer comparative quotes across stores."""
        listings = LivePricingService.get_live_retailer_listings(1)
        self.assertGreaterEqual(len(listings), 3)

        codes = [l['retailer_code'] for l in listings]
        self.assertIn('flipkart', codes)
        self.assertIn('amazon_in', codes)

        for l in listings:
            self.assertIn('₹', l['selling_price_formatted'])
            self.assertIn('₹', l['mrp_formatted'])
            self.assertIn('stock_status', l)
            self.assertIn('is_lowest', l)

    def test_02_live_comparison_summary(self):
        """Verify LivePricingService.get_live_comparison_summary computes spread and best deal."""
        summary = LivePricingService.get_live_comparison_summary(1)
        self.assertTrue(summary['success'])
        self.assertIn('lowest_price', summary)
        self.assertIn('lowest_price_formatted', summary)
        self.assertIn('lowest_retailer', summary)
        self.assertIn('price_spread_formatted', summary)
        self.assertIn('max_savings_formatted', summary)
        self.assertGreater(len(summary['listings']), 0)

    def test_03_api_product_live_pricing_endpoint(self):
        """Verify GET /api/products/<id>/live-pricing returns live comparative data."""
        res = self.client.get('/api/products/75/live-pricing')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertEqual(data['product_id'], 75)
        self.assertIn('Amazon India', [l['retailer_name'] for l in data['listings']])
        self.assertIn('Flipkart', [l['retailer_name'] for l in data['listings']])

    def test_04_api_compare_live_pricing_endpoint(self):
        """Verify GET /api/compare/live-pricing returns side-by-side quotes across stores."""
        res = self.client.get('/api/compare/live-pricing?ids=75,76')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['product_count'], 2)
        self.assertIn('75', data['comparison'])
        self.assertIn('76', data['comparison'])

    def test_05_api_retailers_live_search(self):
        """Verify GET /api/retailers/live-search returns live e-commerce products with dual quotes."""
        res = self.client.get('/api/retailers/live-search?q=phone&limit=4')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertGreater(data['count'], 0)
        for it in data['results']:
            self.assertIn('₹', it['selling_price_formatted'])
            self.assertIn(it['retailer_code'], ['amazon_in', 'flipkart'])

    def test_06_product_detail_view_renders_live_listings(self):
        """Verify /products/1 displays live multi-retailer comparative pricing matrix."""
        res = self.client.get('/products/1')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('Available Across Retailers', html)
        self.assertIn('Flipkart', html)
        self.assertIn('Amazon India', html)
        self.assertIn('Live API', html)
        self.assertIn('Live Check', html)

    def test_07_compare_page_renders_live_listings(self):
        """Verify /compare displays live multi-retailer quotes for compared products."""
        res = self.client.get('/compare?ids=1,2')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('Retailer Availability &amp; Pricing', html)
        self.assertIn('Live API', html)
        self.assertIn('Flipkart', html)
        self.assertIn('Amazon India', html)


if __name__ == '__main__':
    unittest.main()
