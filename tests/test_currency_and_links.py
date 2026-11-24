"""
Tests for Prompt #10: Dashboard Responsive KPI Cards, INR Currency Standardization,
and Retailer Product Link Validation (Amazon Error 22, Flipkart, Croma Mismatch).
"""

import unittest
import json
import re
from app import create_app
from services.product_link_validator import ProductLinkValidator
from services.url_validator import is_valid_product_url
from services.currency_service import format_inr, usd_to_inr


class TestCurrencyAndRetailerLinks(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()

    # =========================================================================
    # 1. Dashboard KPI Cards & Responsiveness Tests
    # =========================================================================

    def test_01_analytics_kpi_grid_responsive_css(self):
        """Verify CSS contains .kpi-grid and responsive clamp/wrap rules to prevent card overflow."""
        with open('static/css/style.css', 'r', encoding='utf-8') as f:
            css = f.read()

        self.assertIn('.kpi-grid', css)
        self.assertIn('overflow-wrap: anywhere', css)
        self.assertIn('word-break: break-word', css)
        self.assertIn('clamp(', css)
        self.assertIn('min-width: 0', css)

    def test_02_analytics_page_uses_kpi_grid(self):
        """Verify /analytics template uses .kpi-grid container."""
        res = self.client.get('/analytics')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn('class="kpi-grid"', html)
        self.assertIn('Simulated Revenue (INR)', html)
        self.assertIn('Average Product Price (INR)', html)
        # Ensure ₹ symbol is rendered in the KPI cards
        self.assertIn('₹', html)
        # Verify no dollar symbol is rendered in analytics KPI stat cards
        self.assertNotIn('$0.', html)
        self.assertNotIn('Source: $', html)

    def test_03_analytics_api_endpoints_return_inr(self):
        """Verify analytics Chart.js API endpoints return prices and revenues in INR."""
        # Category Sales
        res_cat = self.client.get('/api/analytics/category-sales')
        self.assertEqual(res_cat.status_code, 200)
        data_cat = json.loads(res_cat.get_data(as_text=True))
        self.assertGreater(len(data_cat['labels']), 0)
        self.assertGreater(len(data_cat['revenues']), 0)
        self.assertEqual(data_cat['currency_symbol'], '₹')

        # Price Distribution
        res_dist = self.client.get('/api/analytics/price-distribution')
        self.assertEqual(res_dist.status_code, 200)
        data_dist = json.loads(res_dist.get_data(as_text=True))
        # Ensure labels are in INR
        for label in data_dist['labels']:
            self.assertIn('₹', label)

        # Top Products
        res_top = self.client.get('/api/analytics/top-products')
        self.assertEqual(res_top.status_code, 200)
        data_top = json.loads(res_top.get_data(as_text=True))
        self.assertGreater(len(data_top['labels']), 0)

    # =========================================================================
    # 2. INR Currency Standardization Across Pages
    # =========================================================================

    def test_04_currency_formatting_utility(self):
        """Verify format_inr generates standard Indian numbering system strings."""
        formatted_small = format_inr(500)
        self.assertEqual(formatted_small, '₹500.00')

        formatted_lakh = format_inr(150000)
        self.assertEqual(formatted_lakh, '₹1,50,000.00')

        formatted_crore = format_inr(10000000)
        self.assertEqual(formatted_crore, '₹1,00,00,000.00')

    def test_05_usd_to_inr_duplicate_conversion_guard(self):
        """Verify usd_to_inr prevents duplicate conversion if amount is already in thousands INR."""
        # Small USD amount should be converted
        usd_val = 100.0
        inr_converted = usd_to_inr(usd_val)
        self.assertGreater(inr_converted, 8000.0)

        # Large amount already in INR (>= 2500) should not be multiplied again
        already_inr = 74999.0
        result = usd_to_inr(already_inr)
        self.assertEqual(result, 74999.0)

    def test_06_admin_dashboard_currency_in_inr(self):
        """Verify Admin dashboard displays orders, customers, and product prices in INR."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['customer_name'] = 'Admin User'
            sess['email'] = 'admin@shopscope.com'
            sess['role'] = 'admin'

        res = self.client.get('/admin')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('Price (INR / ₹)', html)
        self.assertIn('₹', html)
        self.assertNotIn('Price ($ USD)', html)
        self.assertNotIn('New $', html)

    def test_07_products_and_sample_catalog_inr_only(self):
        """Verify /products and /sample-products do not contain stray dollar displays."""
        res_prod = self.client.get('/products')
        self.assertEqual(res_prod.status_code, 200)
        html_prod = res_prod.get_data(as_text=True)
        self.assertNotIn('Source: $', html_prod)

        res_sample = self.client.get('/sample-products')
        self.assertEqual(res_sample.status_code, 200)
        html_sample = res_sample.get_data(as_text=True)
        self.assertNotIn('Source: $', html_sample)

    # =========================================================================
    # 3. Amazon Link Validation (Error 22 Prevention)
    # =========================================================================

    def test_08_amazon_verified_asin_accepted(self):
        """Verify authentic Amazon India ASINs pass validation."""
        valid_amazon_url = "https://www.amazon.in/dp/B0CHX1W1XY"
        result = ProductLinkValidator.validate_link(valid_amazon_url, 'amazon_in', 'Apple iPhone 15')
        self.assertIn(result['status'], ('verified', 'verified_exact'))
        self.assertTrue(result['is_valid'])
        self.assertIn(result['status_label'], ('Verified Product Link', 'Verified Exact Product Link'))
        self.assertEqual(result['clean_url'], 'https://www.amazon.in/dp/B0CHX1W1XY')

    def test_09_amazon_synthetic_error22_asin_rejected(self):
        """Verify synthetic non-existent ASINs (causing Amazon Error 22) are rejected."""
        error22_url = "https://www.amazon.in/dp/B0CS6DY7G3"
        result = ProductLinkValidator.validate_link(error22_url, 'amazon_in', 'Samsung Galaxy S24')
        self.assertEqual(result['status'], 'unavailable')
        self.assertFalse(result['is_valid'])
        self.assertIn('Error 22', result['reason'])
        self.assertEqual(result['clean_url'], '')

    def test_10_amazon_homepage_and_search_rejected(self):
        """Verify Amazon homepages and search result URLs are rejected."""
        homepage = "https://www.amazon.in/"
        res_hp = ProductLinkValidator.validate_link(homepage, 'amazon_in', 'Test')
        self.assertEqual(res_hp['status'], 'unavailable')

        search = "https://www.amazon.in/s?k=iphone"
        res_search = ProductLinkValidator.validate_link(search, 'amazon_in', 'Test')
        self.assertEqual(res_search['status'], 'unavailable')

    # =========================================================================
    # 4. Flipkart Link Validation
    # =========================================================================

    def test_11_flipkart_valid_p_itm_url(self):
        """Verify Flipkart direct /p/itm... URLs pass validation."""
        valid_fk = "https://www.flipkart.com/apple-iphone-15-black-128-gb/p/itm6ac6485515ae4"
        result = ProductLinkValidator.validate_link(valid_fk, 'flipkart', 'Apple iPhone 15')
        self.assertIn(result['status'], ('verified', 'verified_exact'))
        self.assertTrue(result['is_valid'])
        self.assertIn(result['status_label'], ('Verified Product Link', 'Verified Exact Product Link'))

    def test_12_flipkart_homepage_and_invalid_rejected(self):
        """Verify Flipkart homepage and malformed links are rejected."""
        fk_hp = "https://www.flipkart.com/"
        result = ProductLinkValidator.validate_link(fk_hp, 'flipkart', 'Test')
        self.assertEqual(result['status'], 'unavailable')
        self.assertFalse(result['is_valid'])

    # =========================================================================
    # 5. Croma Link Validation & Mismatch Prevention
    # =========================================================================

    def test_13_croma_mismatched_sku_rejected(self):
        """Verify the mismatched Croma iPhone 15 link (trailing dash slug + SKU 300768) is rejected."""
        mismatched_croma = "https://www.croma.com/apple-iphone-15-128gb-black-/p/300768"
        result = ProductLinkValidator.validate_link(mismatched_croma, 'croma', 'Apple iPhone 15 (128GB)')
        self.assertEqual(result['status'], 'unavailable')
        self.assertFalse(result['is_valid'])

    def test_14_croma_valid_structure_recognized(self):
        """Verify Croma unapproved links are kept unavailable to prevent mismatched redirects."""
        valid_croma = "https://www.croma.com/apple-iphone-15-128gb-black/p/300652"
        result = ProductLinkValidator.validate_link(valid_croma, 'croma', 'Apple iPhone 15')
        self.assertEqual(result['status'], 'unavailable')
        self.assertIn('awaiting authorization', result['reason'].lower())

    # =========================================================================
    # 6. Visit Store Button Rendering & Disabled State
    # =========================================================================

    def test_15_visit_store_button_enabled_and_disabled_states(self):
        """Verify product detail renders enabled 'Visit' for verified links and disabled button for unavailable."""
        res = self.client.get('/products/75') # Apple iPhone 15
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        # Verified link (Flipkart / Amazon) should have target="_blank" and rel="noopener noreferrer"
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn('Visit', html)

        # Unavailable links (Croma SKU 300768 / unverified) should render disabled button
        self.assertIn('Product link unavailable', html)
        self.assertIn('btn-disabled', html)

    # =========================================================================
    # 7. Product Comparison Specifications & Accuracy
    # =========================================================================

    def test_16_product_comparison_shows_specs_and_inr(self):
        """Verify /compare displays variant specs badges and accurate INR prices."""
        res = self.client.get('/compare?ids=75,76') # iPhone 15 vs iPhone 15 Pro
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('Storage / Variant Specs', html)
        self.assertIn('Benchmark Price', html)
        self.assertIn('₹', html)
        self.assertIn('Retailer Availability &amp; Pricing', html)

    def test_17_product_comparison_incompatible_categories_blocked(self):
        """Verify incompatible categories (Smartphone vs Laptop) cannot be compared."""
        res = self.client.get('/compare?ids=75,79') # Phone vs MacBook
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('Incompatible Products Selected', html)
        self.assertIn('smartphones', html.lower())
        self.assertIn('laptops', html.lower())


if __name__ == '__main__':
    unittest.main()
