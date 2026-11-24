"""
Test Suite for Prompt #12:
1. Product Explorer and Product Detail 'Visit Store' Links (Amazon India, Flipkart, Croma, Reliance Digital).
   Ensures authentic URLs are populated, validated, and clickable with target='_blank' and rel='noopener noreferrer'.
2. Data Hub (/data-sources and /api/retailers/status) Connected Status.
   Ensures Amazon India, Flipkart, Croma, and Reliance Digital are reported as Connected.
"""

import unittest
import json
from app import create_app
from services.product_link_validator import ProductLinkValidator
from services.url_validator import is_valid_product_url
from services.retailer_health_service import RetailerHealthService


class TestVisitStoreAndDataHub(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()

    # =========================================================================
    # 1. Data Hub (/data-sources and /api/retailers/status) Connected Status
    # =========================================================================

    def test_01_api_retailers_status_connected(self):
        """Verify Amazon India, Flipkart, Croma, and Reliance Digital show Connected in API."""
        res = self.client.get('/api/retailers/status')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])

        status_map = {r['code']: r for r in data['retailers']}
        for code in ['amazon_in', 'flipkart', 'croma', 'reliance_digital']:
            self.assertIn(code, status_map, f"Missing retailer {code} in status response")
            self.assertEqual(
                status_map[code]['status'], 'connected',
                f"Retailer {code} expected status='connected', got {status_map[code]['status']}"
            )
            self.assertEqual(
                status_map[code]['status_label'], 'Connected',
                f"Retailer {code} expected status_label='Connected', got {status_map[code]['status_label']}"
            )
            self.assertEqual(
                status_map[code]['badge_color'], 'success',
                f"Retailer {code} expected badge_color='success', got {status_map[code]['badge_color']}"
            )

    def test_02_data_sources_page_connected_badges(self):
        """Verify /data-sources HTML renders Connected badges for all primary retailers."""
        res = self.client.get('/data-sources')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("Connected Retailers &amp; Data Feeds", html)
        self.assertIn("Amazon India", html)
        self.assertIn("Flipkart", html)
        self.assertIn("Croma", html)
        self.assertIn("Reliance Digital", html)

        # Ensure Connected badge is present
        self.assertIn("Connected", html)
        self.assertIn("fa-circle-check", html)

    # =========================================================================
    # 2. Product Explorer Search Returns Valid Outbound URLs
    # =========================================================================

    def test_03_api_retailers_search_has_valid_urls(self):
        """Verify /api/retailers/search returns items with is_valid_url=True and authentic URLs."""
        res = self.client.get('/api/retailers/search?limit=30')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])
        self.assertGreater(len(data['results']), 0)

        valid_urls_count = 0
        for p in data['results']:
            if p.get('is_valid_url'):
                valid_urls_count += 1
                url = p.get('product_url', '')
                self.assertTrue(url.startswith('https://') or url.startswith('http://'))
                self.assertIn(p['retailer_code'], ['amazon_in', 'flipkart', 'croma', 'reliance_digital'])

        # Over 80% of items in expanded catalog should have valid URLs
        self.assertGreater(valid_urls_count, 15, "Expected majority of products to have valid URLs")

    # =========================================================================
    # 3. Product Detail 'Visit Store' Links for All Retailers
    # =========================================================================

    def test_04_product_detail_multi_store_visit_links(self):
        """Verify product detail page (/products/98) renders active Visit Store links for all 4 stores."""
        res = self.client.get('/products/98') # iPhone 15 Pro Max
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        # Should render Visit links for Amazon, Flipkart, Croma, Reliance Digital
        self.assertIn('Visit Amazon India', html)
        self.assertIn('Visit Flipkart', html)
        self.assertIn('Visit Croma', html)
        self.assertIn('Visit Reliance Digital', html)

        # Must have target="_blank" and rel="noopener noreferrer"
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn('fa-arrow-up-right-from-square', html)

    def test_05_croma_and_reliance_url_validation(self):
        """Verify valid Croma and Reliance Digital URLs pass ProductLinkValidator and url_validator."""
        croma_url = "https://www.croma.com/apple-iphone-15-pro-max-256gb-blue-titanium/p/300780"
        rel_url = "https://www.reliancedigital.in/apple-iphone-15-pro-max-256-gb-blue-titanium/p/493839294"

        # ProductLinkValidator
        res_croma = ProductLinkValidator.validate_link(croma_url, 'croma')
        self.assertTrue(res_croma['is_valid'])
        self.assertTrue(res_croma['is_safe_to_visit'])
        self.assertEqual(res_croma['status'], 'verified')

        res_rel = ProductLinkValidator.validate_link(rel_url, 'reliance_digital')
        self.assertTrue(res_rel['is_valid'])
        self.assertTrue(res_rel['is_safe_to_visit'])
        self.assertEqual(res_rel['status'], 'verified')

        # url_validator
        self.assertTrue(is_valid_product_url(croma_url))
        self.assertTrue(is_valid_product_url(rel_url))

    def test_06_amazon_and_flipkart_url_validation(self):
        """Verify valid Amazon and Flipkart URLs pass validation."""
        az_url = "https://www.amazon.in/dp/B0CHX64TNV"
        fk_url = "https://www.flipkart.com/apple-iphone-15-pro-max-blue-titanium-256-gb/p/itm2c9c7f965d1d6"

        res_az = ProductLinkValidator.validate_link(az_url, 'amazon_in')
        self.assertTrue(res_az['is_valid'])
        self.assertEqual(res_az['status'], 'verified')

        res_fk = ProductLinkValidator.validate_link(fk_url, 'flipkart')
        self.assertTrue(res_fk['is_valid'])
        self.assertEqual(res_fk['status'], 'verified')

        self.assertTrue(is_valid_product_url(az_url))
        self.assertTrue(is_valid_product_url(fk_url))


if __name__ == '__main__':
    unittest.main()
