"""
Comprehensive Test Suite for ShopScope Redesigned Data Sources & Retailer Integration System
Covers:
Phase 1: Public Data Sources Page Security (Zero secret leaks, clean presentation)
Phase 2: Admin Integration Panel Authorization & Security (@admin_required, no secrets exposed)
Phase 3: Amazon Creators API Connector & OAuth Diagnostic Tests
Phase 4: Flipkart Affiliate API Connector & Diagnostic Tests
Phase 5: Croma and Reliance Digital Partner Feed Connectors (Truthful status: Awaiting Approval)
Phase 6: RetailerHealthService backend health checks & test execution
Phase 7: Product Explorer integration & safe outbound store links
"""
import unittest
import json
import os
from unittest.mock import patch, MagicMock
from app import create_app
from services.retailers import get_connector, get_all_connectors
from services.retailers.amazon_connector import AmazonCreatorsConnector
from services.retailers.flipkart_connector import FlipkartConnector
from services.retailers.croma_connector import CromaConnector
from services.retailers.reliance_connector import RelianceDigitalConnector
from services.retailer_health_service import RetailerHealthService

class TestRetailerIntegrationSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    # =========================================================================
    # Phase 1: Public Data Sources Page Security & Cleanliness
    # =========================================================================

    def test_01_public_data_sources_page_cleanliness(self):
        """Verify public /data-sources contains NO .env code, credentials, or secret examples."""
        res = self.client.get('/data-sources')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        # STRICT SECURITY: Must NOT contain environment variable names or setup snippets
        self.assertNotIn("AMAZON_ACCESS_KEY", html)
        self.assertNotIn("AMAZON_SECRET_KEY", html)
        self.assertNotIn("AMAZON_CREDENTIAL_ID", html)
        self.assertNotIn("FLIPKART_AFFILIATE_TOKEN", html)
        self.assertNotIn("your_aws_access_key", html)
        self.assertNotIn("your_tracking_id", html)
        self.assertNotIn("your_token", html)
        self.assertNotIn(".env examples", html)

        # Truthful content
        self.assertIn("Connected Retailers &amp; Data Feeds", html)
        self.assertIn("Amazon India", html)
        self.assertIn("Flipkart", html)
        self.assertIn("Croma", html)
        self.assertIn("Reliance Digital", html)
        self.assertIn("Rate Limit", html)

    def test_02_public_api_retailers_status_sanitized(self):
        """Verify /api/retailers/status returns public summaries without leaking env var values."""
        res = self.client.get('/api/retailers/status')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertTrue(data['success'])

        retailer_codes = [r['code'] for r in data['retailers']]
        self.assertIn('amazon_in', retailer_codes)
        self.assertIn('flipkart', retailer_codes)
        self.assertIn('croma', retailer_codes)
        self.assertIn('reliance_digital', retailer_codes)

        # Ensure no secrets or credentials leaked in JSON
        raw_json = json.dumps(data)
        self.assertNotIn("AMAZON_SECRET_KEY", raw_json)
        self.assertNotIn("FLIPKART_AFFILIATE_TOKEN", raw_json)
        self.assertNotIn("access_key", raw_json)

    # =========================================================================
    # Phase 2: Admin Integration Panel Authorization & Security
    # =========================================================================

    def test_03_admin_integrations_requires_admin_auth(self):
        """Verify unauthenticated user cannot access /admin/integrations."""
        res = self.client.get('/admin/integrations', follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertIn('/login', res.headers.get('Location', ''))

    def test_04_test_api_endpoints_require_admin_auth(self):
        """Verify unauthenticated user cannot trigger test connection endpoints."""
        res = self.client.post('/api/admin/retailers/test/amazon_in')
        self.assertEqual(res.status_code, 302)

        res_all = self.client.post('/api/admin/retailers/test-all')
        self.assertEqual(res_all.status_code, 302)

    def test_05_authenticated_admin_can_access_panel(self):
        """Verify administrator can access /admin?tab=integrations."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['customer_name'] = 'Admin User'
            sess['email'] = 'admin@shopscope.com'
            sess['role'] = 'admin'

        res = self.client.get('/admin?tab=integrations')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("Retailer Integrations &amp; API Control Panel", html)
        self.assertIn("Test All Connections", html)
        self.assertIn("Test Connection", html)
        self.assertIn("Zero-Exposure Secret Management Policy", html)
        self.assertIn("Amazon India", html)
        self.assertIn("Flipkart", html)
        self.assertIn("Croma", html)
        self.assertIn("Reliance Digital", html)

    def test_06_admin_can_execute_test_connection_api(self):
        """Verify administrator can trigger /api/admin/retailers/test/<retailer_code>."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['customer_name'] = 'Admin User'
            sess['email'] = 'admin@shopscope.com'
            sess['role'] = 'admin'

        res = self.client.post('/api/admin/retailers/test/amazon_in')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertIn('success', data)
        self.assertIn('status', data)
        self.assertIn('status_label', data)
        self.assertIn('message', data)
        self.assertEqual(data['code'], 'amazon_in')

    # =========================================================================
    # Phase 3: Amazon Creators API Connector Tests
    # =========================================================================

    def test_07_amazon_creators_connector_unconfigured(self):
        """Verify Amazon connector correctly reports configuration_required when keys are unset."""
        connector = AmazonCreatorsConnector()
        # Ensure credentials are empty for this test
        connector.credential_id = ''
        connector.credential_secret = ''
        connector.partner_tag = ''
        connector.paapi_access_key = ''

        self.assertFalse(connector.is_configured())
        status = connector.get_connection_status()
        self.assertIn(status['status'], ('not_configured', 'missing_credentials', 'awaiting_credentials'))
        self.assertIn(status['status_label'], ('Not Configured', 'Missing Credentials', 'Configuration Required'))

        # Test connection should report failure with missing credentials
        test_res = connector.test_connection()
        self.assertFalse(test_res['success'])
        self.assertIn(test_res['status'], ('not_configured', 'missing_credentials', 'configuration_required'))
        self.assertIn("Missing credentials", test_res['message'])

    @patch('requests.post')
    def test_08_amazon_creators_connector_token_failure(self, mock_post):
        """Verify Amazon connector handles LwA token failure gracefully."""
        connector = AmazonCreatorsConnector()
        connector.credential_id = 'test_id'
        connector.credential_secret = 'test_secret'
        connector.partner_tag = 'test-21'

        mock_resp = MagicMock()
        mock_resp.status_code = 400
        mock_resp.text = '{"error": "invalid_client", "error_description": "Client authentication failed"}'
        mock_post.return_value = mock_resp

        res = connector.test_connection()
        self.assertFalse(res['success'])
        self.assertEqual(res['status'], 'connection_failed')
        self.assertIn("Amazon Creators API authentication failed", res['message'])

    @patch('requests.post')
    def test_09_amazon_creators_connector_success(self, mock_post):
        """Verify Amazon connector succeeds when LwA and searchItems return 200."""
        connector = AmazonCreatorsConnector()
        connector.credential_id = 'test_id'
        connector.credential_secret = 'test_secret'
        connector.partner_tag = 'test-21'

        # Response 1: Token endpoint; Response 2: searchItems ping
        token_resp = MagicMock()
        token_resp.status_code = 200
        token_resp.json.return_value = {'access_token': 'test_bearer_token', 'expires_in': 3600}

        search_resp = MagicMock()
        search_resp.status_code = 200
        search_resp.json.return_value = {'searchResult': {'items': [{'asin': 'B0CM5N6FGH'}]}}

        mock_post.side_effect = [token_resp, search_resp]

        res = connector.test_connection()
        self.assertTrue(res['success'])
        self.assertEqual(res['status'], 'connected')
        self.assertIn("verified successfully", res['message'])

    # =========================================================================
    # Phase 4: Flipkart Affiliate API Connector Tests
    # =========================================================================

    def test_10_flipkart_connector_unconfigured(self):
        """Verify Flipkart connector reports configuration_required when keys are unset."""
        connector = FlipkartConnector()
        connector.affiliate_id = ''
        connector.affiliate_token = ''

        self.assertFalse(connector.is_configured())
        status = connector.get_connection_status()
        self.assertIn(status['status'], ('not_configured', 'missing_credentials', 'awaiting_credentials'))
        self.assertIn(status['status_label'], ('Not Configured', 'Missing Credentials', 'Configuration Required'))

        test_res = connector.test_connection()
        self.assertFalse(test_res['success'])
        self.assertIn(test_res['status'], ('not_configured', 'missing_credentials', 'configuration_required'))

    @patch('requests.get')
    def test_11_flipkart_connector_auth_failure(self, mock_get):
        """Verify Flipkart connector handles 401/403 authentication failures cleanly."""
        connector = FlipkartConnector()
        connector.affiliate_id = 'test_affiliate'
        connector.affiliate_token = 'test_token'

        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_get.return_value = mock_resp

        res = connector.test_connection()
        self.assertFalse(res['success'])
        self.assertEqual(res['status'], 'connection_failed')
        self.assertIn("authentication failed", res['message'].lower())

    @patch('requests.get')
    def test_12_flipkart_connector_success(self, mock_get):
        """Verify Flipkart connector reports connected when endpoint returns 200."""
        connector = FlipkartConnector()
        connector.affiliate_id = 'test_affiliate'
        connector.affiliate_token = 'test_token'

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {'productInfoList': []}
        mock_get.return_value = mock_resp

        res = connector.test_connection()
        self.assertTrue(res['success'])
        self.assertEqual(res['status'], 'connected')

    # =========================================================================
    # Phase 5: Croma and Reliance Digital Connectors
    # =========================================================================

    def test_13_croma_and_reliance_truthful_status(self):
        """Verify Croma and Reliance Digital truthfully report Awaiting Approval."""
        croma = CromaConnector()
        rel = RelianceDigitalConnector()

        croma_st = croma.get_connection_status()
        rel_st = rel.get_connection_status()

        self.assertEqual(croma_st['status'], 'awaiting_approval')
        self.assertIn(croma_st['status_label'], ('Awaiting Approval', 'Awaiting Partner Approval'))
        self.assertIn("does not offer a public developer API", croma_st['message'])

        self.assertEqual(rel_st['status'], 'awaiting_approval')
        self.assertIn(rel_st['status_label'], ('Awaiting Approval', 'Awaiting Partner Approval'))
        self.assertIn("does not offer a public developer API", rel_st['message'])

    def test_14_croma_and_reliance_test_connection(self):
        """Verify Croma and Reliance test_connection explains merchant partner agreement requirement."""
        croma = CromaConnector()
        croma_res = croma.test_connection()
        self.assertFalse(croma_res['success'])
        self.assertEqual(croma_res['status'], 'awaiting_approval')

        rel = RelianceDigitalConnector()
        rel_res = rel.test_connection()
        self.assertFalse(rel_res['success'])
        self.assertEqual(rel_res['status'], 'awaiting_approval')

    # =========================================================================
    # Phase 6 & 7: Health Service and Product Explorer Integration
    # =========================================================================

    def test_15_health_service_test_all(self):
        """Verify RetailerHealthService tests all connectors without unhandled exceptions."""
        results = RetailerHealthService.test_all_connections()
        self.assertEqual(len(results), 4)
        for r in results:
            self.assertIn('code', r)
            self.assertIn('name', r)
            self.assertIn('status', r)
            self.assertIn('message', r)

    def test_16_product_explorer_verified_search(self):
        """Verify Product Explorer search returns verified products across connected retailers."""
        res = self.client.get('/api/retailers/search?q=iPhone')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertTrue(data['success'])
        self.assertGreater(len(data['results']), 0)
        for it in data['results']:
            self.assertIn('selling_price_formatted', it)
            self.assertIn(it['link_status'], ['verified', 'unverified', 'unavailable'])
            if it['is_valid_url']:
                self.assertTrue(it['product_url'].startswith('http'))
            self.assertFalse(it['is_demo'])

if __name__ == '__main__':
    unittest.main()
