import unittest
from app import create_app
from services.product_link_validator import ProductLinkValidator


class TestOfflineResilience(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

    def test_01_login_post_does_not_500_when_mysql_is_offline(self):
        """Tests that submitting login form on serverless environment never crashes with 500."""
        res = self.client.post('/login', data={
            'email': 'admin@shopscope.com',
            'password': 'admin123',
            'next': '/database-lab/sql'
        }, follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res.location, '/database-lab/sql')

    def test_02_demo_login_admin_endpoint(self):
        """Tests the 1-click evaluation admin login helper."""
        res = self.client.get('/demo-login/admin?next=/database-lab/sql', follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res.location, '/database-lab/sql')

        # Verify session was created and can view Database Lab
        lab_res = self.client.get('/database-lab/sql')
        self.assertEqual(lab_res.status_code, 200)
        self.assertIn(b'Database Lab', lab_res.data)
        self.assertIn(b'SQL Query Console', lab_res.data)

    def test_03_flipkart_macbook_pro_dead_sku_does_not_open_e002_url(self):
        """
        Tests that clicking Flipkart for MacBook Pro intercepts dead SKU itm129a0f023058a
        and redirects to live Flipkart search to avoid 'Something went wrong. E002' error.
        """
        dead_url = 'https://www.flipkart.com/apple-macbook-pro-m3-pro-18-gb-512-gb-ssd-macos-sonoma-mrw13hn-a/p/itm129a0f023058a'
        resilient_url = ProductLinkValidator.get_resilient_store_url(
            retailer_code='flipkart',
            product_title='Apple MacBook Pro 14-inch (M3 Pro chip, 18GB RAM, 512GB SSD)',
            raw_url=dead_url
        )
        self.assertNotIn('itm129a0f023058a', resilient_url)
        self.assertIn('flipkart.com/search', resilient_url)
        self.assertIn('MacBook+Pro', resilient_url)

    def test_04_visit_flipkart_route_for_macbook(self):
        """Tests the actual visit store endpoint for MacBook Pro."""
        res = self.client.get('/products/9/visit/flipkart', follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertNotIn('itm129a0f023058a', res.location)
        self.assertIn('flipkart.com', res.location)

    def test_05_visit_reliance_digital_macbook_avoids_404(self):
        """Tests that Reliance Digital never redirects to dead SKU /p/493912440."""
        res = self.client.get('/products/9/visit/reliance_digital', follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertNotIn('/p/493912440', res.location)
        self.assertTrue(
            res.location.startswith('https://www.reliancedigital.in')
        )


if __name__ == '__main__':
    unittest.main()
