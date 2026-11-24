"""
ShopScope Platform Upgrade - Phase 1 Verification Tests
Tests Homepage SaaS redesign, Navigation bar, and Indian Rupee (INR) Currency Conversion.
"""
import unittest
from app import create_app
from services.currency_service import format_inr, usd_to_inr, get_usd_to_inr_info, convert_and_format_inr

class TestPhase1Upgrade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()

    def test_01_indian_number_formatting(self):
        """Verify Indian Numbering System formatting (e.g. ₹1,25,000.00)."""
        self.assertEqual(format_inr(125000), "₹1,25,000.00")
        self.assertEqual(format_inr(109.95), "₹109.95")
        self.assertEqual(format_inr(1500), "₹1,500.00")
        self.assertEqual(format_inr(1234567.89), "₹12,34,567.89")
        self.assertEqual(format_inr(10000000), "₹1,00,00,000.00")
        self.assertEqual(format_inr(0), "₹0.00")
        self.assertEqual(format_inr(None), "₹0.00")

    def test_02_currency_service_exchange_rate(self):
        """Verify live/cached exchange rate fetching and metadata structure."""
        info = get_usd_to_inr_info()
        self.assertIn('rate', info)
        self.assertGreater(info['rate'], 50.0)  # Standard sanity check for USD/INR
        self.assertIn('rate_formatted', info)
        self.assertTrue(info['rate_formatted'].startswith('₹'))
        self.assertIn('last_updated_str', info)
        self.assertIn('is_outdated', info)
        self.assertIn('source', info)

    def test_03_usd_to_inr_conversion(self):
        """Verify conversion computation preserves original price and applies rate."""
        info = get_usd_to_inr_info()
        usd = 100.0
        expected_inr = round(usd * info['rate'], 2)
        self.assertEqual(usd_to_inr(usd), expected_inr)

    def test_04_homepage_saas_hero_and_ctas(self):
        """Verify SaaS homepage renders required heading, CTAs, and features."""
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        # Required Hero Heading
        self.assertIn("Turn Your Data Into", html)
        self.assertIn("Smart Decisions.", html)
        # Required CTAs
        self.assertIn("Upload Your CSV", html)
        self.assertIn("Explore Analytics", html)
        # Required Features
        self.assertIn("Smart CSV Analytics", html)
        self.assertIn("Automatic Dataset Detection", html)
        self.assertIn("Interactive Charts", html)
        self.assertIn("Intelligent Data Insights", html)
        self.assertIn("Product Comparison", html)
        self.assertIn("Price Analytics", html)
        # How It Works
        self.assertIn("How ShopScope Works", html)

    def test_05_navigation_bar_links(self):
        """Verify navigation bar has all requested SaaS links and theme switch."""
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn('href="/csv-analytics/"', html)
        self.assertIn('href="/products"', html)
        self.assertIn('href="/compare"', html)
        self.assertIn('href="/analytics"', html)
        self.assertIn('href="/about"', html)
        self.assertIn('id="themeToggleBtn"', html)

    def test_06_inr_symbol_on_product_catalog(self):
        """Verify that product cards render Indian Rupee symbol (₹) and Indian formatting."""
        res = self.client.get('/products')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("₹", html)
        self.assertIn("Price (INR)", html)
        self.assertNotIn("Source: $", html)

    def test_07_inr_on_product_detail(self):
        """Verify product detail renders INR price, currency symbol, and Chart in INR."""
        res = self.client.get('/products/1')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Current Price (INR)", html)
        self.assertIn("₹", html)
        self.assertIn("Price (₹ INR)", html)

    def test_08_api_products_inr_fields(self):
        """Verify /api/products returns current_price_inr, current_price_formatted, and currency metadata."""
        res = self.client.get('/api/products')
        self.assertEqual(res.status_code, 200)
        import json
        data = json.loads(res.get_data(as_text=True))
        self.assertIn('currency', data)
        self.assertEqual(data['currency']['symbol'], '₹')
        p1 = data['products'][0]
        self.assertIn('current_price_inr', p1)
        self.assertIn('current_price_formatted', p1)
        self.assertTrue(p1['current_price_formatted'].startswith('₹'))

if __name__ == '__main__':
    unittest.main()
