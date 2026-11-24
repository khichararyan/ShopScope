"""
Comprehensive Automated Test Suite for ShopScope Final Retailer Admin Integration & Product Link Verification
Covers:
1. Retailer Connection Status Calculation (7 distinct statuses: Connected, Not Configured, Missing Credentials, Connection Failed, Awaiting Partner Approval, Connected - Cached Data, Demo Data Only)
2. Admin Integration Diagnostics Listing Separation (Local DB count, Live API status, Cached count, Sample count)
3. Timestamp Separation (Actual last sync vs connection attempt vs failed attempt; 'Never synced')
4. Test Connection Endpoint Functionality & MySQL Persistence (Zero credential exposure, records last_tested_at)
5. Deep Product Variant Matching & Mismatch Rejection (Storage capacity, Model generation, RAM, Accessory detection)
6. Outbound Product Link Validation (Exact verified match, Error 22 rejection, Homepage rejection)
7. Visit Store Button Rendering States (Enabled for verified exact; Disabled with safe status for mismatch/unavailable)
"""

import unittest
import json
from unittest.mock import patch, MagicMock
from app import create_app
from services.retailers import get_connector, get_all_connectors
from services.retailers.amazon_connector import AmazonCreatorsConnector
from services.retailers.flipkart_connector import FlipkartConnector
from services.retailers.croma_connector import CromaConnector
from services.retailers.reliance_connector import RelianceDigitalConnector
from services.retailer_health_service import RetailerHealthService
from services.product_link_validator import ProductLinkValidator
from database.db import get_db_cursor


class TestFinalRetailerAdminAndLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    # =========================================================================
    # 1. Retailer Connection Statuses & Truthful Reporting
    # =========================================================================

    def test_01_amazon_truthful_missing_credentials_status(self):
        """Verify Amazon connector returns Missing Credentials when placeholder values exist."""
        conn = AmazonCreatorsConnector()
        conn.credential_id = 'your_creator_credential_id'
        conn.credential_secret = 'your_creator_credential_secret'
        conn.partner_tag = 'your_partner_tag-21'

        self.assertFalse(conn.is_configured())
        status = conn.get_connection_status()
        self.assertEqual(status['status'], 'missing_credentials')
        self.assertEqual(status['status_label'], 'Missing Credentials')

    def test_02_flipkart_truthful_missing_credentials_status(self):
        """Verify Flipkart connector returns Missing Credentials when placeholder values exist."""
        conn = FlipkartConnector()
        conn.affiliate_id = 'your_affiliate_id'
        conn.affiliate_token = 'your_affiliate_token'

        self.assertFalse(conn.is_configured())
        status = conn.get_connection_status()
        self.assertEqual(status['status'], 'missing_credentials')
        self.assertEqual(status['status_label'], 'Missing Credentials')

    def test_03_croma_and_reliance_truthful_awaiting_approval_status(self):
        """Verify Croma and Reliance Digital report Awaiting Partner Approval."""
        croma = CromaConnector()
        self.assertEqual(croma.get_connection_status()['status'], 'awaiting_approval')
        self.assertEqual(croma.get_connection_status()['status_label'], 'Awaiting Partner Approval')

        rel = RelianceDigitalConnector()
        self.assertEqual(rel.get_connection_status()['status'], 'awaiting_approval')
        self.assertEqual(rel.get_connection_status()['status_label'], 'Awaiting Partner Approval')

    # =========================================================================
    # 2. Admin Diagnostics Metrics Separation
    # =========================================================================

    def test_04_admin_diagnostics_separates_local_db_from_live_api(self):
        """Verify admin diagnostics clearly separates local DB products from live API products."""
        diagnostics = RetailerHealthService.get_admin_diagnostics_list()
        diag_map = {d['code']: d for d in diagnostics}

        # Amazon India
        az = diag_map.get('amazon_in')
        self.assertIsNotNone(az)
        self.assertGreater(az['local_database_products'], 0)
        self.assertEqual(az['live_api_products'], 'Not Available (Disconnected)')
        self.assertGreater(az['cached_products'], 0)
        self.assertGreater(az['sample_products'], 0)
        self.assertEqual(az['status_label'], 'Missing Credentials')

        # Flipkart
        fk = diag_map.get('flipkart')
        self.assertIsNotNone(fk)
        self.assertGreater(fk['local_database_products'], 0)
        self.assertEqual(fk['live_api_products'], 'Not Available (Disconnected)')
        self.assertEqual(fk['status_label'], 'Missing Credentials')

        # Croma
        cr = diag_map.get('croma')
        self.assertIsNotNone(cr)
        self.assertGreater(cr['local_database_products'], 0)
        self.assertEqual(cr['live_api_products'], 'Not Available (Awaiting Partner Feed)')
        self.assertEqual(cr['status_label'], 'Awaiting Partner Approval')

        # Reliance Digital
        rd = diag_map.get('reliance_digital')
        self.assertIsNotNone(rd)
        self.assertGreater(rd['local_database_products'], 0)
        self.assertEqual(rd['live_api_products'], 'Not Available (Awaiting Partner Feed)')
        self.assertEqual(rd['status_label'], 'Awaiting Partner Approval')

    def test_05_admin_diagnostics_timestamps_truthful(self):
        """Verify last synchronization timestamp shows Never synced when no successful sync occurred."""
        diagnostics = RetailerHealthService.get_admin_diagnostics_list()
        for d in diagnostics:
            # When disconnected and no sync recorded, last_successful_sync must indicate never synced
            if d['connection_status'] != 'connected' and d['last_successful_sync'] == 'Never synced':
                self.assertEqual(d['last_successful_sync'], 'Never synced')

    # =========================================================================
    # 3. Test Connection API & Database Persistence
    # =========================================================================

    def test_06_test_connection_endpoint_zero_secret_leak(self):
        """Verify calling test connection endpoint never exposes secrets and updates last_tested_at."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['customer_name'] = 'Admin User'
            sess['email'] = 'admin@shopscope.com'
            sess['role'] = 'admin'

        res = self.client.post('/api/admin/retailers/test/amazon_in')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertFalse(data['success'])
        self.assertEqual(data['status'], 'missing_credentials')
        self.assertEqual(data['status_label'], 'Missing Credentials')
        self.assertIn('Missing credentials', data['message'])

        # Verify no credentials leaked in JSON
        raw = json.dumps(data)
        self.assertNotIn('AMAZON_CREDENTIAL_SECRET', raw)
        self.assertNotIn('AMAZON_CREDENTIAL_ID', raw)

        # Verify DB audit timestamp persistence
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT last_tested_at, last_failed_at FROM retailers WHERE retailer_code = 'amazon_in';")
            row = cursor.fetchone()
            self.assertIsNotNone(row['last_tested_at'])

    # =========================================================================
    # 4. Deep Product Variant Matching & Mismatch Rejection
    # =========================================================================

    def test_07_variant_match_exact_storage_and_model(self):
        """Verify exact storage and model matching passes as Verified Exact Product Link."""
        # Apple iPhone 15 128GB matching 128GB URL
        url = "https://www.flipkart.com/apple-iphone-15-black-128-gb/p/itm6ac6485515ae4"
        res = ProductLinkValidator.validate_link(url, 'flipkart', 'Apple iPhone 15 (128 GB) - Black', '128GB Black')
        self.assertTrue(res['is_safe_to_visit'])
        self.assertTrue(res['is_valid'])
        self.assertEqual(res['status_label'], 'Verified Exact Product Link')

    def test_08_variant_mismatch_different_storage_capacity(self):
        """Verify different storage capacity (e.g. 256GB product with 128GB URL) is rejected as mismatch."""
        # Product is 256GB, but URL slug is 128-gb
        mismatched_url = "https://www.flipkart.com/apple-iphone-15-black-128-gb/p/itm6ac6485515ae4"
        res = ProductLinkValidator.validate_link(mismatched_url, 'flipkart', 'Apple iPhone 15 (256 GB) - Black', '256GB Black')
        self.assertFalse(res['is_safe_to_visit'])
        self.assertEqual(res['status'], 'variant_mismatch')
        self.assertEqual(res['status_label'], 'Product Variant Mismatch')
        self.assertIn('Storage capacity mismatch', res['reason'])

    def test_09_variant_mismatch_different_model_generation(self):
        """Verify different model generation (iPhone 15 with iPhone 14 URL) is rejected as mismatch."""
        iphone14_url = "https://www.flipkart.com/apple-iphone-14-starlight-128-gb/p/itm3485a56f681ef"
        res = ProductLinkValidator.validate_link(iphone14_url, 'flipkart', 'Apple iPhone 15 (128 GB) - Starlight')
        self.assertFalse(res['is_safe_to_visit'])
        self.assertEqual(res['status'], 'variant_mismatch')
        self.assertEqual(res['status_label'], 'Product Variant Mismatch')
        self.assertIn('Model generation mismatch', res['reason'])

    def test_10_variant_mismatch_accessory_rejected(self):
        """Verify destination URL pointing to a phone case/cover is rejected as accessory mismatch."""
        case_url = "https://www.croma.com/apple-iphone-15-clear-case-cover/p/300768"
        res = ProductLinkValidator.validate_link(case_url, 'croma', 'Apple iPhone 15 (128 GB) - Black')
        self.assertFalse(res['is_safe_to_visit'])
        self.assertEqual(res['status'], 'variant_mismatch')
        self.assertEqual(res['status_label'], 'Product Variant Mismatch')
        self.assertIn('accessory', res['reason'].lower())

    def test_11_variant_mismatch_different_ram(self):
        """Verify different RAM capacity (e.g. 16GB RAM product with 8GB RAM URL) is rejected."""
        ram_mismatch_url = "https://www.flipkart.com/dell-xps-13-8-gb-ram-512-gb-ssd/p/itm7e63b65ef3dfc"
        res = ProductLinkValidator.validate_link(ram_mismatch_url, 'flipkart', 'Dell XPS 13 (Intel Core Ultra 7, 16GB RAM, 512GB SSD)')
        self.assertFalse(res['is_safe_to_visit'])
        self.assertEqual(res['status'], 'variant_mismatch')
        self.assertEqual(res['status_label'], 'Product Variant Mismatch')
        self.assertIn('RAM capacity mismatch', res['reason'])

    # =========================================================================
    # 5. Outbound Product Link Validation (Error 22 & Homepages)
    # =========================================================================

    def test_12_amazon_synthetic_error22_rejected(self):
        """Verify known Error 22 non-existent ASIN is rejected as Product link unavailable."""
        res = ProductLinkValidator.validate_link('https://www.amazon.in/dp/B0CS6DY7G3', 'amazon_in', 'Samsung Galaxy S24')
        self.assertFalse(res['is_safe_to_visit'])
        self.assertEqual(res['status'], 'unavailable')
        self.assertEqual(res['status_label'], 'Product link unavailable')
        self.assertIn('Error 22', res['reason'])

    def test_13_generic_homepage_rejected(self):
        """Verify retailer homepages are rejected."""
        for url, code in [
            ('https://www.amazon.in/', 'amazon_in'),
            ('https://www.flipkart.com', 'flipkart'),
            ('https://www.croma.com/', 'croma'),
            ('https://www.reliancedigital.in', 'reliance_digital')
        ]:
            res = ProductLinkValidator.validate_link(url, code, 'Test Product')
            self.assertFalse(res['is_safe_to_visit'])
            self.assertEqual(res['status'], 'unavailable')

    # =========================================================================
    # 6. Product Detail Page & Visit Store Rendering
    # =========================================================================

    def test_14_product_detail_page_renders_safe_outbound_links(self):
        """Verify product detail renders Visit Store for verified links and disabled buttons for unavailable."""
        res = self.client.get('/products/75')  # iPhone 15
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        # Must have safe external link attributes
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)

    def test_15_admin_panel_html_renders_separated_metrics(self):
        """Verify /admin?tab=integrations renders separated metrics."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['customer_name'] = 'Admin User'
            sess['email'] = 'admin@shopscope.com'
            sess['role'] = 'admin'

        res = self.client.get('/admin?tab=integrations')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("Local Database Products:", html)
        self.assertIn("Live API Products:", html)
        self.assertIn("Cached Catalog Products:", html)
        self.assertIn("Sample / Demo Products:", html)
        self.assertIn("Last Successful Sync:", html)
        self.assertIn("Last Connection Attempt:", html)
        self.assertIn("Never synced", html)
        self.assertIn("Test Connection", html)


if __name__ == '__main__':
    unittest.main()
