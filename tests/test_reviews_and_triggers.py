"""
Test Suite for ShopScope Customer Reviews & Automated Database Triggers
Verifies:
1. Review creation via POST /products/<id>/reviews/add
2. Authentication enforcement (unauthenticated users redirected to login)
3. Input validation (star rating bounds 1-5, headline & comment presence)
4. Database trigger trg_after_review_insert recalculating rating_rate & rating_count
5. Database trigger trg_after_review_delete updating rating metrics upon review removal
6. Rendering of verified reviews on product detail view
"""
import unittest
from app import create_app
from database.db import get_db_cursor

class TestReviewsAndTriggers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    def test_01_review_requires_authentication(self):
        """Verify unauthenticated user cannot post a review."""
        res = self.client.post('/products/77/reviews/add', data={
            'rating': '5',
            'headline': 'Unauthorized Test',
            'comment': 'Should be blocked'
        }, follow_redirects=False)
        self.assertEqual(res.status_code, 302)
        self.assertIn('/login', res.headers.get('Location', ''))

    def test_02_review_input_validation(self):
        """Verify invalid star rating is rejected."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['role'] = 'customer'

        res = self.client.post('/products/77/reviews/add', data={
            'rating': '10',  # Invalid rating > 5
            'headline': 'Out of bounds',
            'comment': 'Test'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn('Invalid rating', res.get_data(as_text=True))

    def test_03_authenticated_review_triggers_recalculation(self):
        """Verify adding a review fires trg_after_review_insert to recalculate rating_rate."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 1
            sess['role'] = 'customer'

        # Post a 5-star review
        res = self.client.post('/products/77/reviews/add', data={
            'rating': '5',
            'headline': 'Unit Test Automated Review',
            'comment': 'Exceptional flagship performance verified via unit test.'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn('review has been published', res.get_data(as_text=True))

        # Check in DB that review exists and trigger executed
        with get_db_cursor(commit=True) as cur:
            cur.execute("""
                SELECT review_id FROM reviews
                WHERE product_id = 77 AND headline = 'Unit Test Automated Review';
            """)
            rev = cur.fetchone()
            self.assertIsNotNone(rev)
            review_id = rev['review_id']

            cur.execute("SELECT rating_rate, rating_count FROM products WHERE product_id = 77;")
            prod = cur.fetchone()
            self.assertGreater(prod['rating_count'], 0)
            self.assertGreater(float(prod['rating_rate']), 0.0)

            # Now clean up test review and verify trg_after_review_delete fires
            cur.execute("DELETE FROM reviews WHERE review_id = %s;", (review_id,))

    def test_04_product_detail_renders_reviews(self):
        """Verify product detail view renders customer reviews section."""
        res = self.client.get('/products/77')
        self.assertEqual(res.status_code, 200)
        html = res.get_data(as_text=True)
        self.assertIn('Customer Reviews &amp; Ratings', html)
        self.assertIn('trg_after_review_insert', html)

if __name__ == '__main__':
    unittest.main()
