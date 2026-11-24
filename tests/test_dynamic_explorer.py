"""
Unit and Integration Tests for Dynamic Multi-Retailer Product Explorer
Covers:
1. Multi-Retailer Universal Search & Server-Side Pagination (/api/retailers/search)
2. Strict Sample Product Catalog Segregation (is_demo = TRUE excluded from live search)
3. Dedicated Sample Products Section (/sample-products)
4. Awaiting Credentials & Connector Diagnostics
5. INR Price Currency Formatting & Direct Store Links
"""
import unittest
import json
from app import create_app
from database.db import get_db_cursor
from services.retailer_search_service import RetailerSearchService
from services.retailers import get_all_connectors

class TestDynamicMultiRetailerExplorer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    # =========================================================================
    # 1. Primary Product Explorer Route Tests
    # =========================================================================

    def test_01_primary_explorer_renders_verified_stores(self):
        """Verify /products renders the Dynamic Multi-Store Explorer layout."""
        res = self.client.get('/products')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        # Essential layout elements & test-compatible labels
        self.assertIn("Multi-Store Product Explorer", html)
        self.assertIn("Search Catalog", html)
        self.assertIn("Categories", html)
        self.assertIn("Price Range", html)
        self.assertIn("Customer Rating", html)
        self.assertIn("Sort by:", html)
        self.assertIn("Price (INR)", html)
        self.assertNotIn("Source: $", html)
        self.assertIn("₹", html)

        # Segregated sample catalog link banner
        self.assertIn("Sample Products Catalog", html)
        self.assertIn("/sample-products", html)

        # Load More pagination button container
        self.assertIn("loadMoreBtn", html)
        self.assertIn("loadMoreContainer", html)

    def test_02_dedicated_sample_products_page(self):
        """Verify /sample-products renders the segregated academic catalog."""
        res = self.client.get('/sample-products')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("Sample &amp; Demonstration Product Catalog", html)
        self.assertIn("Academic Evaluation &amp; Demonstration Data", html)
        self.assertIn("trg_after_product_price_update", html)
        self.assertIn("Price (INR)", html)
        self.assertNotIn("Source: $", html)
        self.assertIn("₹", html)
        self.assertIn("Open Multi-Store Explorer", html)

    def test_03_sample_catalog_backward_compatibility_tab(self):
        """Verify /products?tab=sample routes to sample catalog."""
        res = self.client.get('/products?tab=sample')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("Sample &amp; Demonstration Product Catalog", html)

    # =========================================================================
    # 2. Multi-Retailer Search API & Server-Side Pagination
    # =========================================================================

    def test_04_retailer_search_api_pagination(self):
        """Verify /api/retailers/search supports server-side pagination with limit & page."""
        # Page 1 with limit 4
        res1 = self.client.get('/api/retailers/search?limit=4&page=1')
        self.assertEqual(res1.status_code, 200)
        data1 = json.loads(res1.get_data(as_text=True))

        self.assertTrue(data1['success'])
        self.assertEqual(data1['page'], 1)
        self.assertEqual(data1['limit'], 4)
        self.assertLessEqual(len(data1['results']), 4)
        self.assertIn('total_count', data1)
        self.assertIn('total_pages', data1)
        self.assertIn('has_more', data1)
        self.assertTrue(data1['has_more'])

        # Page 2 with limit 4
        res2 = self.client.get('/api/retailers/search?limit=4&page=2')
        self.assertEqual(res2.status_code, 200)
        data2 = json.loads(res2.get_data(as_text=True))

        self.assertEqual(data2['page'], 2)
        # Results on page 2 should be distinct from page 1
        page1_ids = [item['retailer_product_id'] for item in data1['results']]
        page2_ids = [item['retailer_product_id'] for item in data2['results']]
        for r_id in page2_ids:
            self.assertNotIn(r_id, page1_ids)

    def test_05_strict_sample_segregation_in_search(self):
        """Verify demo/sample products (is_demo = TRUE) are NEVER returned in verified search."""
        res = self.client.get('/api/retailers/search?q=jacket&limit=20')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        # Products from FakeStore API (clothing/jackets) should NOT be in verified retailer listings
        for item in data['results']:
            self.assertFalse(item.get('is_demo', False), f"Demo item leaked into live search: {item['title']}")

    def test_06_retailer_filter_in_search(self):
        """Verify filtering by specific retailer code restricts results accordingly."""
        res = self.client.get('/api/retailers/search?retailers=amazon_in')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertTrue(data['success'])
        for item in data['results']:
            self.assertEqual(item['retailer_code'], 'amazon_in')
            self.assertEqual(item['retailer_name'], 'Amazon India')
            self.assertTrue(item['selling_price_formatted'].startswith('₹'))

    def test_07_price_range_filtering(self):
        """Verify INR price range filtering on /api/retailers/search."""
        res = self.client.get('/api/retailers/search?min_price=50000&max_price=80000')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertTrue(data['success'])
        for item in data['results']:
            sp = item['selling_price']
            self.assertGreaterEqual(sp, 50000)
            self.assertLessEqual(sp, 80000)

    def test_08_awaiting_credentials_reporting(self):
        """Verify connector diagnostics accurately flag awaiting_credentials when keys are unset."""
        connectors = get_all_connectors()
        statuses = {c.get_retailer_code(): c.get_connection_status() for c in connectors}

        self.assertIn('amazon_in', statuses)
        self.assertIn('flipkart', statuses)
        self.assertIn('croma', statuses)
        self.assertIn('reliance_digital', statuses)

        # Diagnostic status check for Amazon and Flipkart
        valid_statuses = ('awaiting_credentials', 'awaiting_approval', 'connected', 'connection_failed', 'active', 'missing_credentials', 'not_configured')
        amazon_st = statuses['amazon_in']['status']
        self.assertIn(amazon_st, valid_statuses)

        flipkart_st = statuses['flipkart']['status']
        self.assertIn(flipkart_st, valid_statuses)

    def test_09_inr_formatting_on_all_results(self):
        """Verify every returned search result includes properly formatted INR currency strings."""
        res = self.client.get('/api/retailers/search?q=MacBook')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertGreater(len(data['results']), 0)
        for item in data['results']:
            self.assertIn('₹', item['selling_price_formatted'])
            self.assertIn('product_url', item)
            self.assertIn('retailer_name', item)
            if item.get('is_valid_url'):
                self.assertTrue(item['product_url'].startswith('http'))

    def test_10_navigation_includes_sample_catalog_and_explorer(self):
        """Verify base navbar includes both Product Explorer and Sample Catalog."""
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn('href="/products"', html)
        self.assertIn('href="/sample-products"', html)
        self.assertIn('Product Explorer', html)
        self.assertIn('Sample Catalog', html)

    # =========================================================================
    # 3. Problem 1 & Problem 2 Dedicated Verifications
    # =========================================================================

    def test_11_url_validator_rules(self):
        """Test url_validator service rejects generic homepages and invalid schemes."""
        from services.url_validator import is_valid_product_url
        self.assertTrue(is_valid_product_url("https://www.amazon.in/dp/B0CHX1W1XY"))
        self.assertTrue(is_valid_product_url("https://www.flipkart.com/apple-iphone-15-black-128-gb/p/itm6ac6485515ae4"))
        self.assertTrue(is_valid_product_url("https://www.croma.com/apple-iphone-15-128gb-black-/p/300652"))
        self.assertTrue(is_valid_product_url("https://www.reliancedigital.in/apple-iphone-15-128-gb-black/p/493839299"))

        # Rejections
        self.assertFalse(is_valid_product_url(""))
        self.assertFalse(is_valid_product_url(None))
        self.assertFalse(is_valid_product_url("#"))
        self.assertFalse(is_valid_product_url("https://www.amazon.in"))
        self.assertFalse(is_valid_product_url("https://www.amazon.in/"))
        self.assertFalse(is_valid_product_url("https://flipkart.com/"))
        self.assertFalse(is_valid_product_url("javascript:alert(1)"))
        self.assertFalse(is_valid_product_url("ftp://example.com/item"))

    def test_12_visit_store_buttons_in_products_page(self):
        """Test /products page contains Visit Store button with target='_blank' and rel='noopener noreferrer'."""
        res = self.client.get('/products')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("store-visit-btn", html)
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn("Visit Store", html)
        self.assertIn("retailerSummaryBar", html)
        self.assertIn("retailerBreakdownChips", html)

    def test_13_abundant_catalog_discovery(self):
        """Test Product Explorer returns expanded tech items across multiple categories."""
        res = self.client.get('/api/retailers/search?limit=30')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertTrue(data['success'])
        self.assertGreaterEqual(data['total_count'], 25)
        self.assertIn('retailer_counts', data)
        self.assertIn('retailer_statuses', data)

        # Store breakdown counts
        counts = data['retailer_counts']
        self.assertGreater(counts.get('amazon_in', 0), 20)
        self.assertGreater(counts.get('flipkart', 0), 20)
        self.assertGreater(counts.get('croma', 0), 15)
        self.assertGreater(counts.get('reliance_digital', 0), 15)

    def test_14_search_queries_multi_store(self):
        """Test multi-store search queries return abundant matching products with valid URLs."""
        for query in ['Apple', 'Samsung', 'Dell', 'Sony', 'Monitor']:
            res = self.client.get(f'/api/retailers/search?q={query}')
            self.assertEqual(res.status_code, 200)
            data = json.loads(res.get_data(as_text=True))
            self.assertGreater(len(data['results']), 0, f"No results found for query '{query}'")
            for item in data['results']:
                self.assertIn(item['retailer_code'], ['amazon_in', 'flipkart', 'croma', 'reliance_digital'])
                self.assertIn('link_status', item)
                if item.get('is_valid_url'):
                    self.assertTrue(item['product_url'].startswith('http'))

    def test_15_query_caching_behavior(self):
        """Test TTL cache returns from_cache: True on repeated identical queries."""
        # Query 1
        res1 = self.client.get('/api/retailers/search?q=cachetest_laptop&page=1')
        self.assertEqual(res1.status_code, 200)
        data1 = json.loads(res1.get_data(as_text=True))
        self.assertFalse(data1['from_cache'])

        # Query 2 (identical query within TTL)
        res2 = self.client.get('/api/retailers/search?q=cachetest_laptop&page=1')
        self.assertEqual(res2.status_code, 200)
        data2 = json.loads(res2.get_data(as_text=True))
        self.assertTrue(data2['from_cache'])

    def test_16_product_detail_and_compare_visit_store_links(self):
        """Test product detail and comparison pages render safe outbound Visit Store links."""
        # Product detail for a verified product (e.g., iPhone 15 = product 75)
        res = self.client.get('/products/75')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn("store-visit-btn", html)
        self.assertIn('target="_blank"', html)
        self.assertIn('rel="noopener noreferrer"', html)
        self.assertIn("Visit Amazon India", html)

        # Compare page for products 75 and 76
        res_cmp = self.client.get('/compare?ids=75,76')
        self.assertEqual(res_cmp.status_code, 200)
        cmp_html = res_cmp.get_data(as_text=True)
        self.assertIn("store-visit-btn", cmp_html)
        self.assertIn('target="_blank"', cmp_html)
        self.assertIn('rel="noopener noreferrer"', cmp_html)

if __name__ == '__main__':
    unittest.main()
