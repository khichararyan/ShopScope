"""
Test Suite for ShopScope OTP Authentication, Password Reset, Razorpay Payment,
and MySQL Scheduled Event / Stored Procedure Enhancements
"""
import unittest
from app import create_app
from database.db import get_db_cursor
from werkzeug.security import generate_password_hash, check_password_hash

class TestOtpAndPaymentEnhancements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.client = cls.app.test_client()

    def test_01_otp_request_and_login_flow(self):
        """Test passwordless email OTP generation, verification, and instant login."""
        # 1. Request OTP for login
        res_req = self.client.post('/auth/otp/request', data={
            'email': 'alex@example.com',
            'purpose': 'login'
        }, follow_redirects=True)
        self.assertEqual(res_req.status_code, 200)

        # 2. Retrieve the active OTP from auth_otps table
        with get_db_cursor(commit=False, dictionary=True) as cur:
            cur.execute("""
                SELECT otp_id, otp_code, is_used
                FROM auth_otps
                WHERE email = 'alex@example.com' AND purpose = 'login' AND is_used = 0
                ORDER BY otp_id DESC LIMIT 1;
            """)
            otp_record = cur.fetchone()
            self.assertIsNotNone(otp_record)
            otp_code = otp_record['otp_code']
            self.assertEqual(len(otp_code), 6)

        # 3. Verify valid OTP code
        res_verify = self.client.post('/auth/otp/verify', data={
            'otp_code': otp_code
        }, follow_redirects=True)
        self.assertEqual(res_verify.status_code, 200)
        self.assertIn('Logged in successfully', res_verify.get_data(as_text=True))

        # Check session
        with self.client.session_transaction() as sess:
            self.assertEqual(sess.get('email'), 'alex@example.com')

        # 4. Verify replay protection: Used OTP is rejected
        with self.client.session_transaction() as sess:
            sess.clear()
            sess['otp_email'] = 'alex@example.com'
            sess['otp_purpose'] = 'login'

        res_reuse = self.client.post('/auth/otp/verify', data={
            'otp_code': otp_code
        }, follow_redirects=True)
        self.assertIn('Invalid or expired OTP', res_reuse.get_data(as_text=True))

    def test_02_password_reset_via_otp(self):
        """Test password recovery flow: Request OTP -> Verify -> Set New Password."""
        # Request OTP for password reset
        self.client.post('/auth/otp/request', data={
            'email': 'alex@example.com',
            'purpose': 'password_reset'
        }, follow_redirects=True)

        with get_db_cursor(commit=False, dictionary=True) as cur:
            cur.execute("""
                SELECT otp_code FROM auth_otps
                WHERE email = 'alex@example.com' AND purpose = 'password_reset' AND is_used = 0
                ORDER BY otp_id DESC LIMIT 1;
            """)
            otp_code = cur.fetchone()['otp_code']

        # Verify OTP
        res_v = self.client.post('/auth/otp/verify', data={'otp_code': otp_code}, follow_redirects=True)
        self.assertEqual(res_v.status_code, 200)
        self.assertIn('Create New Password', res_v.get_data(as_text=True))

        # Reset Password
        res_reset = self.client.post('/auth/password/reset', data={
            'new_password': 'alex_temporary_pwd_999!',
            'confirm_password': 'alex_temporary_pwd_999!'
        }, follow_redirects=True)
        self.assertEqual(res_reset.status_code, 200)
        self.assertIn('Password updated successfully', res_reset.get_data(as_text=True))

        # Verify new password in database
        with get_db_cursor(commit=True) as cur:
            cur.execute("SELECT password_hash FROM customers WHERE email = 'alex@example.com';")
            pwd_hash = cur.fetchone()['password_hash']
            self.assertTrue(check_password_hash(pwd_hash, 'alex_temporary_pwd_999!'))

            # Revert to standard evaluation password
            cur.execute("UPDATE customers SET password_hash = %s WHERE email = 'alex@example.com';", (generate_password_hash('alex123'),))

    def test_03_razorpay_checkout_transaction(self):
        """Test order checkout with Razorpay payment tracking."""
        with self.client.session_transaction() as sess:
            sess['customer_id'] = 2  # Alex
            sess['role'] = 'customer'

        # Ensure item in cart
        self.client.post('/cart/add', data={'product_id': 77, 'quantity': 1}, follow_redirects=True)

        # Checkout with Razorpay payment
        res_order = self.client.post('/checkout', data={
            'shipping_address': 'Flat 101, Marine Drive, Mumbai, MH',
            'payment_method': 'Razorpay (UPI / Card / NetBanking)',
            'payment_id': 'pay_test_rzp_987654'
        }, follow_redirects=True)
        self.assertEqual(res_order.status_code, 200)
        html = res_order.get_data(as_text=True)
        self.assertIn('placed successfully', html)
        self.assertIn('Razorpay', html)

        # Check in DB that payment details were recorded
        with get_db_cursor(commit=False, dictionary=True) as cur:
            cur.execute("""
                SELECT order_id, payment_method, payment_id, payment_status, status
                FROM orders
                WHERE customer_id = 2
                ORDER BY order_id DESC LIMIT 1;
            """)
            order = cur.fetchone()
            self.assertIsNotNone(order)
            self.assertIn('Razorpay', order['payment_method'])
            self.assertEqual(order['payment_status'], 'PAID')
            self.assertEqual(order['payment_id'], 'pay_test_rzp_987654')

    def test_04_stored_procedure_volatility_snapshot(self):
        """Test calling sp_generate_volatility_snapshot procedure."""
        with get_db_cursor(commit=True) as cur:
            cur.execute("CALL sp_generate_volatility_snapshot();")
            cur.execute("SELECT * FROM analytics_snapshots WHERE snapshot_date = CURDATE();")
            snap = cur.fetchone()
            self.assertIsNotNone(snap)
            self.assertGreater(snap['total_catalog_products'], 0)

if __name__ == '__main__':
    unittest.main()
