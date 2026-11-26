"""
Test Suite for Product Display Pictures (DP) and Resilient Outbound Store Links:
1. Verified local product display pictures (/static/images/products/<id>.jpg) exist for all 23 catalog products.
2. Static product image HTTP endpoints return 200 OK with JPEG content type.
3. Outbound store redirection endpoints (/products/<id>/visit-store and /products/<id>/visit/<retailer_code>)
   safely redirect to verified direct PDP or live store search queries.
4. Ensures dead SKU 493912440 on Reliance Digital is intercepted and redirected to live store search.
"""
import unittest
import os
from app import create_app
from services.catalog_fallback_service import CatalogFallbackService
from services.product_link_validator import ProductLinkValidator

class TestDPAndStoreRedirects(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    def test_01_all_23_product_images_exist_on_disk(self):
        """Verify static image files exist for every product ID from 1 to 23."""
        for pid in range(1, 24):
            path = f"static/images/products/{pid}.jpg"
            self.assertTrue(os.path.exists(path), f"Missing image file: {path}")
            size = os.path.getsize(path)
            self.assertGreater(size, 20000, f"Image file {path} is too small: {size} bytes")

    def test_02_static_image_http_endpoints_return_200(self):
        """Verify Flask serves local product images with HTTP 200 and image/jpeg."""
        for pid in [1, 2, 3, 9, 14, 18, 23]:
            res = self.client.get(f'/static/images/products/{pid}.jpg')
            self.assertEqual(res.status_code, 200, f"Image {pid}.jpg returned status {res.status_code}")
            self.assertIn('image/jpeg', res.headers.get('Content-Type', ''))

    def test_03_macbook_pro_card_uses_verified_links_and_local_dp(self):
        """Verify MacBook Pro 14 (Product 9) card has local image and verified store link."""
        res = self.client.get('/products')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)

        # Image should point to /static/images/products/9.jpg
        self.assertIn('/static/images/products/9.jpg', html)
        self.assertNotIn('493912440', html, "Dead Reliance SKU 493912440 should not be rendered on product card")

    def test_04_visit_store_redirect_macbook_pro(self):
        """Verify /products/9/visit-store redirects to verified lowest deal."""
        res = self.client.get('/products/9/visit-store', follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        location = res.headers.get('Location', '')
        self.assertTrue(location.startswith('https://www.amazon.in'), f"Unexpected redirect: {location}")
        self.assertIn('B0CM5SRXP8', location)

    def test_05_visit_reliance_digital_macbook_pro_redirects_to_search(self):
        """Verify /products/9/visit/reliance_digital avoids dead SKU 493912440 and redirects to store search."""
        res = self.client.get('/products/9/visit/reliance_digital', follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        location = res.headers.get('Location', '')
        self.assertTrue(location.startswith('https://www.reliancedigital.in/search'), f"Unexpected location: {location}")
        self.assertNotIn('493912440', location)

    def test_06_visit_flipkart_macbook_pro(self):
        """Verify /products/9/visit/flipkart redirects to Flipkart store."""
        res = self.client.get('/products/9/visit/flipkart', follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        location = res.headers.get('Location', '')
        self.assertTrue(location.startswith('https://www.flipkart.com'), f"Unexpected location: {location}")

    def test_07_all_products_have_visitable_urls_and_valid_dps(self):
        """Verify that all 23 products in catalog fallback have valid image URLs and working links."""
        products = CatalogFallbackService.get_products()
        self.assertEqual(len(products), 23)
        for p in products:
            img = p.get('image_url', '')
            self.assertTrue(img.startswith('/static/images/products/') or img.startswith('https://'), f"Bad image for P{p['product_id']}: {img}")
            self.assertTrue(p.get('is_valid_url'), f"Product {p['title']} has is_valid_url=False")
            deal_url = p.get('product_url', '')
            self.assertTrue(deal_url.startswith('https://'), f"Bad deal URL for P{p['title']}: {deal_url}")

if __name__ == '__main__':
    unittest.main()
