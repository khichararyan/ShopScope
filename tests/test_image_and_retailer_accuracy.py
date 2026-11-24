"""
Comprehensive Test Suite for ShopScope Image Normalization,
Retailer Data Accuracy, and Truthful Status Reporting.
Covers:
- Valid, missing, and invalid image normalization
- Common image fields mapping (image, thumbnail, images list/dict)
- Category-aware SVG fallbacks and file existence
- Truthful retailer status calculation (5-status model)
- Separation of live, cached, and sample listings
- Prevention of sample products counted as live API items
- Product Explorer, Sample Catalog, and Product Comparison image integrity
- Visit Store link validation and security attributes
"""
import unittest
import json
import os
from app import create_app
from services.image_normalizer import (
    normalize_product_image_data,
    normalize_product_dict,
    get_category_fallback_image,
    is_valid_image_url,
    extract_raw_image_url,
    CATEGORY_FALLBACK_MAP
)
from services.retailer_health_service import RetailerHealthService
from services.url_validator import is_valid_product_url

class TestImageAndRetailerAccuracy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    # =========================================================================
    # 1. Image Normalization & Schema Field Support Tests
    # =========================================================================

    def test_01_valid_image_normalization(self):
        """Genuine accessible image URLs must be preserved and flagged as source_url."""
        valid_url = 'https://m.media-amazon.com/images/I/71657TiFeHL._SX679_.jpg'
        res = normalize_product_image_data(valid_url, category='smartphones')

        self.assertEqual(res['image_url'], valid_url)
        self.assertTrue(res['has_valid_image'])
        self.assertEqual(res['image_source_type'], 'source_url')
        self.assertIn('/static/images/categories/smartphones.svg', res['fallback_image'])

    def test_02_missing_and_empty_images(self):
        """Empty, None, or whitespace-only image inputs must resolve to category SVG fallback."""
        for empty_val in [None, '', '   ', False]:
            res = normalize_product_image_data(empty_val, category='laptops')
            self.assertFalse(res['has_valid_image'])
            self.assertEqual(res['image_source_type'], 'fallback')
            self.assertIn('/static/images/categories/laptops.svg', res['image_url'])
            self.assertIn('/static/images/categories/laptops.svg', res['fallback_image'])

    def test_03_invalid_and_placeholder_urls(self):
        """Malformed or mock placeholder URLs must be safely replaced with clean SVGs."""
        bad_urls = [
            'not_a_url',
            'ftp://invalid-protocol.com/img.jpg',
            'http://example.com/placeholder.png',
            'https://site.com/your_image_here.jpg'
        ]
        for bad in bad_urls:
            self.assertFalse(is_valid_image_url(bad))
            res = normalize_product_image_data(bad, category='monitors')
            self.assertFalse(res['has_valid_image'])
            self.assertIn('/static/images/categories/monitors.svg', res['image_url'])

    def test_04_common_image_fields_support(self):
        """Verify extraction and normalization across diverse source schemas: image, thumbnail, images."""
        # 1. 'image' key
        d1 = {'title': 'Phone', 'image': 'https://example.com/p1.jpg', 'category': 'smartphones'}
        self.assertEqual(extract_raw_image_url(d1), 'https://example.com/p1.jpg')

        # 2. 'thumbnail' key
        d2 = {'title': 'Laptop', 'thumbnail': 'https://example.com/thumb.jpg', 'category': 'laptops'}
        self.assertEqual(extract_raw_image_url(d2), 'https://example.com/thumb.jpg')

        # 3. 'images' as a list
        d3 = {'title': 'Audio', 'images': ['https://example.com/audio1.jpg', 'https://example.com/audio2.jpg']}
        self.assertEqual(extract_raw_image_url(d3), 'https://example.com/audio1.jpg')

        # 4. 'images' as a dictionary with resolution tiers (e.g. Amazon Creators / PA-API)
        d4 = {'title': 'TV', 'images': {'large': {'url': 'https://example.com/large.jpg'}, 'small': {'url': 'https://example.com/small.jpg'}}}
        self.assertEqual(extract_raw_image_url(d4), 'https://example.com/large.jpg')

        # 5. Flipkart 'imageUrls' dictionary
        d5 = {'title': 'Drive', 'imageUrls': {'400x400': 'https://example.com/fk_400.jpg', '200x200': 'https://example.com/fk_200.jpg'}}
        self.assertEqual(extract_raw_image_url(d5), 'https://example.com/fk_400.jpg')

    def test_05_category_aware_svg_fallbacks(self):
        """Verify each category/subcategory receives its specialized vector graphic."""
        mappings = [
            ('smartphones', 'smartphones.svg'),
            ('laptops', 'laptops.svg'),
            ('audio_headphones', 'audio_headphones.svg'),
            ('monitors', 'monitors.svg'),
            ('storage', 'storage.svg'),
            ('electronics', 'electronics.svg'),
            ('clothing', 'clothing.svg'),
            ('jewelery', 'jewelery.svg')
        ]
        for cat, expected_svg in mappings:
            fb = get_category_fallback_image(cat)
            self.assertTrue(fb.endswith(expected_svg), f"Category {cat} should map to {expected_svg}, got {fb}")

    def test_06_svg_fallback_files_exist_on_disk(self):
        """Ensure all registered fallback SVGs physically exist in static/images and are valid."""
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
        for key, rel_path in CATEGORY_FALLBACK_MAP.items():
            full_path = os.path.join(base_dir, rel_path.lstrip('/'))
            self.assertTrue(os.path.exists(full_path), f"Fallback file not found on disk: {full_path} for {key}")
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
                self.assertIn('<svg', content)
                self.assertIn('</svg>', content)

    # =========================================================================
    # 2. Product Normalization Pipeline Tests
    # =========================================================================

    def test_07_complete_product_dict_normalization(self):
        """Test normalize_product_dict maps all required fields without inventing missing values."""
        raw_product = {
            'product_id': 999,
            'title': 'Test Mechanical Keyboard',
            'brand': 'Keychron',
            'current_price': 8999.00,
            'mrp': 10999.00,
            'category_name': 'Electronics',
            'category_slug': 'electronics',
            'subcategory_name': 'Accessories',
            'subcategory_slug': 'accessories',
            'image_url': 'https://images.unsplash.com/photo-keyboard.jpg',
            'product_url': 'https://www.amazon.in/dp/B0CHX1W1XY',
            'retailer_code': 'amazon_in',
            'retailer_name': 'Amazon India',
            'data_source': 'authorised_feed'
        }
        normalized = normalize_product_dict(raw_product)

        # Check all required contract fields
        self.assertEqual(normalized['title'], 'Test Mechanical Keyboard')
        self.assertEqual(normalized['product_name'], 'Test Mechanical Keyboard')
        self.assertEqual(normalized['brand'], 'Keychron')
        self.assertEqual(normalized['selling_price'], 8999.00)
        self.assertEqual(normalized['mrp'], 10999.00)
        self.assertEqual(normalized['selling_price_formatted'], '₹8,999.00')
        self.assertEqual(normalized['mrp_formatted'], '₹10,999.00')
        self.assertTrue(normalized['has_valid_image'])
        self.assertEqual(normalized['image_url'], 'https://images.unsplash.com/photo-keyboard.jpg')
        self.assertEqual(normalized['image'], 'https://images.unsplash.com/photo-keyboard.jpg')
        self.assertEqual(normalized['thumbnail'], 'https://images.unsplash.com/photo-keyboard.jpg')
        self.assertTrue(normalized['is_valid_url'])
        self.assertEqual(normalized['data_source_badge'], 'Authorised Feed')

    # =========================================================================
    # 3. Data Sources & Retailer Truthful Status Tests
    # =========================================================================

    def test_08_retailer_status_five_status_model(self):
        """Verify get_public_retailer_statuses strictly maps to the 5 allowed statuses."""
        allowed_statuses = {'connected', 'not_connected', 'awaiting_approval', 'connection_error', 'demo_sample'}
        statuses = RetailerHealthService.get_public_retailer_statuses()

        self.assertGreater(len(statuses), 0)
        for ret in statuses:
            st = ret['status']
            self.assertIn(
                st, allowed_statuses,
                f"Retailer {ret['name']} has invalid status '{st}', expected one of {allowed_statuses}"
            )

    def test_09_unconnected_retailer_zero_live_listings(self):
        """A retailer marked Not Connected or Awaiting Approval must NOT claim verified live API listings."""
        statuses = RetailerHealthService.get_public_retailer_statuses()

        for ret in statuses:
            if ret['status'] in ('not_connected', 'awaiting_approval', 'connection_error'):
                self.assertEqual(
                    ret['live_count'], 0,
                    f"Retailer {ret['name']} is {ret['status']} but reported {ret['live_count']} live listings!"
                )
                self.assertFalse(
                    ret['pricing_available'],
                    f"Retailer {ret['name']} is {ret['status']} but reported pricing_available=True"
                )
                self.assertFalse(
                    ret['outbound_links_verified'],
                    f"Retailer {ret['name']} is {ret['status']} but reported outbound_links_verified=True"
                )

    def test_10_sample_products_not_counted_as_live_api(self):
        """Sample / demo products must be clearly separated and not counted as live API products."""
        statuses = RetailerHealthService.get_public_retailer_statuses()
        status_map = {r['code']: r for r in statuses}

        # Amazon India has 10 demo products and 23 cached products in DB
        amazon_stats = status_map.get('amazon_in')
        self.assertIsNotNone(amazon_stats)
        self.assertEqual(amazon_stats['live_count'], 0)
        self.assertGreaterEqual(amazon_stats['cached_count'], 20)
        self.assertGreaterEqual(amazon_stats['sample_count'], 10)

        # Croma status
        croma_stats = status_map.get('croma')
        self.assertIsNotNone(croma_stats)
        self.assertIn(croma_stats['status'], ['awaiting_approval', 'connected'])
        self.assertEqual(croma_stats['live_count'], 0)
        self.assertGreaterEqual(croma_stats['cached_count'], 20)

    def test_11_public_data_sources_page_rendering(self):
        """Verify /data-sources HTML presents truthful listing breakdown without fake live claims."""
        res = self.client.get('/data-sources')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("Supported Retailers &amp; Stores", html)
        self.assertIn("Live API SKUs:", html)
        self.assertIn("Cached Catalog:", html)
        self.assertIn("Sample / Demo Data:", html)
        self.assertIn("Last Synchronized:", html)
        self.assertNotIn("33 listings and Verified links", html)

    # =========================================================================
    # 4. Product Explorer, Sample Catalog & Comparison Image Integrity Tests
    # =========================================================================

    def test_12_product_explorer_api_returns_normalized_images(self):
        """Verify /api/retailers/search supplies normalized images and category fallbacks."""
        res = self.client.get('/api/retailers/search?limit=10')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))

        self.assertTrue(data['success'])
        self.assertGreater(len(data['results']), 0)

        for p in data['results']:
            self.assertIn('image_url', p)
            self.assertIn('fallback_image', p)
            self.assertIn('has_valid_image', p)
            self.assertTrue(p['image_url'].startswith('http') or p['image_url'].startswith('/static/'))
            self.assertTrue(p['fallback_image'].startswith('/static/images/'))

    def test_13_sample_catalog_page_rendering(self):
        """Verify /sample-products renders with error-resilient image tags."""
        res = self.client.get('/sample-products')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        self.assertIn("Sample Catalog", html)
        self.assertIn("handleImageError", html)
        self.assertIn("loading=\"lazy\"", html)

    def test_14_product_comparison_images_and_links(self):
        """Verify /compare validates compatibility, provides fallback images, and checks store links."""
        # 1. Incompatible comparison test
        res_bad = self.client.get('/compare?ids=75,79') # Phone vs Laptop
        self.assertEqual(res_bad.status_code, 200)
        html_bad = res_bad.get_data(as_text=True)
        self.assertIn("Incompatible Products Selected", html_bad)

        # 2. Compatible comparison test (Smartphones)
        res_good = self.client.get('/compare?ids=75,76') # iPhone 15 vs iPhone 15 Pro
        self.assertEqual(res_good.status_code, 200)
        html_good = res_good.get_data(as_text=True)
        self.assertIn("Benchmark Price", html_good)
        self.assertIn("handleImageError", html_good)
        self.assertIn("Visit", html_good)

    # =========================================================================
    # 5. Visit Store Link Safety & External Handling Tests
    # =========================================================================

    def test_15_visit_store_links_safety(self):
        """Verify valid store links pass validation while homepages and malformed URLs are rejected."""
        valid_links = [
            'https://www.amazon.in/dp/B0CHX1W1XY',
            'https://www.flipkart.com/apple-iphone-15/p/itm6ac6485515ae4',
            'https://www.croma.com/apple-iphone-15-128gb-black/p/300652',
            'https://www.reliancedigital.in/apple-iphone-15-128-gb-black/p/493839312'
        ]
        for url in valid_links:
            self.assertTrue(is_valid_product_url(url), f"Valid URL was rejected: {url}")

        invalid_links = [
            '',
            '#',
            '/',
            'https://www.amazon.in',
            'https://www.amazon.in/',
            'https://www.flipkart.com',
            'https://www.flipkart.com/',
            'https://www.croma.com/',
            'https://www.reliancedigital.in/'
        ]
        for url in invalid_links:
            self.assertFalse(is_valid_product_url(url), f"Invalid/homepage URL was accepted: {url}")

if __name__ == '__main__':
    unittest.main()
