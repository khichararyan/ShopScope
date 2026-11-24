import os
import sys
import unittest
import json

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app import create_app
from database.db import get_db_cursor

class TestShopScopePhase3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    def test_01_compare_page_insufficient_products(self):
        """Verify /compare with < 2 products displays selection prompt."""
        res = self.client.get('/compare')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Select At Least 2 Products to Compare", content)

        res_single = self.client.get('/compare?ids=1')
        self.assertEqual(res_single.status_code, 200)
        content_single = res_single.get_data(as_text=True)
        self.assertIn("currently selected <strong>1</strong> product", content_single)

    def test_02_compare_page_with_two_products(self):
        """Verify /compare with 2 products renders side-by-side matrix."""
        res = self.client.get('/compare?ids=1,2')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Product Comparison Matrix", content)
        self.assertIn("Fjallraven", content)
        self.assertIn("Mens Casual", content)
        self.assertIn("Lowest Price", content)
        self.assertIn("comparisonChart", content)

    def test_03_compare_lowest_price_highlight(self):
        """Verify the lowest-priced product is correctly identified and highlighted."""
        # Product 2 ($22.30) vs Product 1 ($109.95)
        res = self.client.get('/api/compare?ids=1,2')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['count'], 2)
        # Lowest should be product 2
        self.assertEqual(data['lowest_product_id'], 2)
        prods = {p['product_id']: p for p in data['products']}
        self.assertTrue(prods[2]['is_lowest'])
        self.assertFalse(prods[1]['is_lowest'])

    def test_04_compare_api_multi_products(self):
        """Verify comparing 3 or 4 products simultaneously."""
        res = self.client.get('/api/compare?ids=9,10,11')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['count'], 3)
        self.assertIn(data['lowest_product_id'], [9, 10, 11])

    def test_05_api_product_price_history(self):
        """Verify retrieving historical data from MySQL price_history table."""
        res = self.client.get('/api/products/1/price-history')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertEqual(data['product_id'], 1)
        self.assertGreaterEqual(data['observation_count'], 1)
        # Check initial baseline observation
        first_obs = data['observations'][0]
        self.assertIn('timestamp', first_obs)
        self.assertIn('new_price', first_obs)
        self.assertIn('change_reason', first_obs)
        self.assertFalse(first_obs['is_simulated'])
        self.assertEqual(first_obs['source_label'], 'API Initial Listing')

    def test_06_product_detail_single_observation_message(self):
        """Verify helpful message displays when product has 1 observation."""
        res = self.client.get('/products/2')
        self.assertEqual(res.status_code, 200)
        content = res.get_data(as_text=True)
        self.assertIn("Single Recorded Observation", content)
        self.assertIn("Simulate Price Revision", content)

    def test_07_simulate_price_revision_trigger(self):
        """
        Verify manual simulated price update triggers MySQL trigger,
        logs to price_history, and is clearly labeled as simulated.
        """
        # Pick product 3
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT current_price FROM products WHERE product_id = 3;")
            original_price = float(cursor.fetchone()['current_price'])

        new_test_price = round(original_price + 10.0, 2)

        res = self.client.post('/api/products/3/simulate-price',
                               data=json.dumps({
                                   'new_price': new_test_price,
                                   'reason_note': 'DBMS Evaluation Test Markdown'
                               }),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'success')
        self.assertIn("Trigger logged change", data['message'])
        self.assertTrue(data['recorded_observation']['is_simulated'])
        self.assertIn("Simulated Price Revision", data['recorded_observation']['change_reason'])

        # Verify the record exists in MySQL price_history
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT new_price, change_reason
                FROM price_history
                WHERE product_id = 3
                ORDER BY history_id DESC
                LIMIT 1;
            """)
            latest_row = cursor.fetchone()
            self.assertEqual(float(latest_row['new_price']), new_test_price)
            self.assertIn("Simulated Price Revision", latest_row['change_reason'])

    def test_08_simulate_price_no_duplicate_records(self):
        """Verify submitting identical price does not create duplicate history records."""
        # Get product 3's current price
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT current_price FROM products WHERE product_id = 3;")
            cur_price = float(cursor.fetchone()['current_price'])

            cursor.execute("SELECT COUNT(*) AS c FROM price_history WHERE product_id = 3;")
            initial_count = cursor.fetchone()['c']

        # Submit identical price
        res = self.client.post('/api/products/3/simulate-price',
                               data=json.dumps({'new_price': cur_price}),
                               content_type='application/json')
        self.assertEqual(res.status_code, 200)
        data = json.loads(res.get_data(as_text=True))
        self.assertEqual(data['status'], 'no_change')

        # Verify count in price_history did not increase
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT COUNT(*) AS c FROM price_history WHERE product_id = 3;")
            final_count = cursor.fetchone()['c']
            self.assertEqual(final_count, initial_count)

    def test_09_simulate_price_validation(self):
        """Verify invalid or non-positive prices are rejected."""
        res_neg = self.client.post('/api/products/3/simulate-price',
                                   data=json.dumps({'new_price': -15.0}),
                                   content_type='application/json')
        self.assertEqual(res_neg.status_code, 400)

        res_zero = self.client.post('/api/products/3/simulate-price',
                                    data=json.dumps({'new_price': 0}),
                                    content_type='application/json')
        self.assertEqual(res_zero.status_code, 400)

        res_str = self.client.post('/api/products/3/simulate-price',
                                   data=json.dumps({'new_price': 'invalid'}),
                                   content_type='application/json')
        self.assertEqual(res_str.status_code, 400)

if __name__ == '__main__':
    unittest.main()
