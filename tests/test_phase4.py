import os
import sys
import unittest
import json
import uuid

project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app import create_app
from database.db import get_connection, get_db_cursor
from werkzeug.security import check_password_hash

class TestShopScopePhase4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.app.config['TESTING'] = True
        cls.app.config['WTF_CSRF_ENABLED'] = False
        cls.client = cls.app.test_client()

        # Ensure test products have sufficient inventory for cart and checkout tests
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("UPDATE products SET stock_quantity = 50 WHERE product_id IN (1, 2);")

        # Generate unique test customer credentials
        cls.test_email = f"test_{uuid.uuid4().hex[:8]}@example.com"
        cls.test_password = "password123"
        cls.test_name = "Phase4 Test Customer"

    def test_01_registration_validation(self):
        """Test registration validation rules (length, mismatch, duplicate)."""
        # Short password
        res_short = self.client.post('/register', data={
            'full_name': 'Short Pass',
            'email': 'short@example.com',
            'password': '123',
            'confirm_password': '123'
        }, follow_redirects=True)
        self.assertIn("at least 6 characters", res_short.get_data(as_text=True))

        # Password mismatch
        res_mismatch = self.client.post('/register', data={
            'full_name': 'Mismatch',
            'email': 'mismatch@example.com',
            'password': 'password1',
            'confirm_password': 'password2'
        }, follow_redirects=True)
        self.assertIn("Passwords do not match", res_mismatch.get_data(as_text=True))

    def test_02_registration_success_and_password_hashing(self):
        """Test successful customer registration and verify password is securely hashed."""
        res = self.client.post('/register', data={
            'full_name': self.test_name,
            'email': self.test_email,
            'password': self.test_password,
            'confirm_password': self.test_password,
            'phone': '+1-555-9876',
            'address': '123 Test Street, Silicon Valley, CA'
        }, follow_redirects=True)

        self.assertEqual(res.status_code, 200)
        self.assertIn("Registration successful", res.get_data(as_text=True))

        # Query database to confirm record and check password_hash
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT customer_id, full_name, email, password_hash, role FROM customers WHERE email = %s;", (self.test_email,))
            cust = cursor.fetchone()
            self.assertIsNotNone(cust)
            self.assertEqual(cust['full_name'], self.test_name)
            self.assertEqual(cust['role'], 'customer')
            # Verify NOT stored in plaintext
            self.assertNotEqual(cust['password_hash'], self.test_password)
            self.assertTrue(check_password_hash(cust['password_hash'], self.test_password))
            self.__class__.test_customer_id = cust['customer_id']

    def test_03_registration_duplicate_email(self):
        """Test duplicate registration is rejected."""
        res = self.client.post('/register', data={
            'full_name': 'Duplicate User',
            'email': self.test_email,
            'password': 'password123',
            'confirm_password': 'password123'
        }, follow_redirects=True)
        self.assertIn("already exists", res.get_data(as_text=True))

    def test_04_login_and_session(self):
        """Test customer login, session establishment, and logout."""
        # Incorrect password
        res_fail = self.client.post('/login', data={
            'email': self.test_email,
            'password': 'wrongpassword'
        }, follow_redirects=True)
        self.assertIn("Invalid email or password", res_fail.get_data(as_text=True))

        # Successful login
        res_ok = self.client.post('/login', data={
            'email': self.test_email,
            'password': self.test_password
        }, follow_redirects=True)
        self.assertEqual(res_ok.status_code, 200)
        self.assertIn(f"Welcome back, {self.test_name}", res_ok.get_data(as_text=True))

        # Verify session state
        with self.client.session_transaction() as sess:
            self.assertEqual(sess['customer_id'], self.test_customer_id)
            self.assertEqual(sess['email'], self.test_email)

        # Logout
        res_logout = self.client.get('/logout', follow_redirects=True)
        self.assertIn("logged out", res_logout.get_data(as_text=True))

    def test_05_cart_operations(self):
        """Test adding products, updating quantities, and removing items in shopping cart."""
        # Log in first
        self.client.post('/login', data={'email': self.test_email, 'password': self.test_password})

        # 1. Add product 1 to cart
        res_add = self.client.post('/cart/add', data={'product_id': 1, 'quantity': 2}, follow_redirects=True)
        self.assertEqual(res_add.status_code, 200)
        self.assertIn("Your Cart", res_add.get_data(as_text=True))
        self.assertIn("Fjallraven", res_add.get_data(as_text=True))

        # Check in MySQL cart_items
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT cart_id, product_id, quantity FROM cart_items WHERE customer_id = %s;", (self.test_customer_id,))
            cart_row = cursor.fetchone()
            self.assertIsNotNone(cart_row)
            self.assertEqual(cart_row['product_id'], 1)
            self.assertEqual(cart_row['quantity'], 2)
            cart_id = cart_row['cart_id']

        # 2. Update quantity to 4
        res_upd = self.client.post('/cart/update', data={'cart_id': cart_id, 'quantity': 4}, follow_redirects=True)
        self.assertEqual(res_upd.status_code, 200)
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT quantity FROM cart_items WHERE cart_id = %s;", (cart_id,))
            self.assertEqual(cursor.fetchone()['quantity'], 4)

        # 3. Add product 2 to cart
        self.client.post('/cart/add', data={'product_id': 2, 'quantity': 1}, follow_redirects=True)

        # 4. Check cart count endpoint
        res_count = self.client.get('/api/cart/count')
        data_count = json.loads(res_count.get_data(as_text=True))
        self.assertEqual(data_count['count'], 5) # 4 of prod 1 + 1 of prod 2

        # 5. Remove product 1
        res_rm = self.client.post(f'/cart/remove/{cart_id}', follow_redirects=True)
        self.assertEqual(res_rm.status_code, 200)
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT COUNT(*) AS c FROM cart_items WHERE cart_id = %s;", (cart_id,))
            self.assertEqual(cursor.fetchone()['c'], 0)

    def test_06_simulated_checkout_atomic_transaction(self):
        """
        Test checkout processing: validates cart, creates order, creates order_items,
        clears cart, and enforces transaction commit.
        """
        # Ensure logged in
        self.client.post('/login', data={'email': self.test_email, 'password': self.test_password})

        # Clear any prior cart items and add fresh product 2 (qty 2)
        with get_db_cursor(commit=True, dictionary=True) as cursor:
            cursor.execute("DELETE FROM cart_items WHERE customer_id = %s;", (self.test_customer_id,))

        self.client.post('/cart/add', data={'product_id': 2, 'quantity': 2}, follow_redirects=True)

        # Execute checkout POST
        shipping_dest = "789 Evaluation Way, Campus Lab 4"
        res_checkout = self.client.post('/checkout', data={
            'shipping_address': shipping_dest,
            'payment_method': 'Simulated Demo Card'
        }, follow_redirects=True)

        self.assertEqual(res_checkout.status_code, 200)
        content = res_checkout.get_data(as_text=True)
        self.assertIn("placed successfully", content)
        self.assertIn("SIMULATED INVOICE", content)
        self.assertIn(shipping_dest, content)

        # Verify database state after transaction commit
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            # 1. Orders table
            cursor.execute("""
                SELECT order_id, total_amount, status, shipping_address
                FROM orders
                WHERE customer_id = %s
                ORDER BY order_id DESC LIMIT 1;
            """, (self.test_customer_id,))
            order_row = cursor.fetchone()
            self.assertIsNotNone(order_row)
            self.assertEqual(order_row['shipping_address'], shipping_dest)
            self.assertGreater(float(order_row['total_amount']), 0.0)
            self.__class__.test_order_id = order_row['order_id']

            # 2. Order items table
            cursor.execute("SELECT * FROM order_items WHERE order_id = %s;", (self.test_order_id,))
            items = cursor.fetchall()
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]['product_id'], 2)
            self.assertEqual(items[0]['quantity'], 2)

            # 3. Cart cleared
            cursor.execute("SELECT COUNT(*) AS c FROM cart_items WHERE customer_id = %s;", (self.test_customer_id,))
            self.assertEqual(cursor.fetchone()['c'], 0)

    def test_07_transaction_rollback_on_failure(self):
        """Verify transaction rollback maintains referential integrity if an error occurs."""
        conn = get_connection(include_db=True)
        conn.start_transaction()
        cursor = conn.cursor(dictionary=True)

        try:
            # Insert order
            cursor.execute("""
                INSERT INTO orders (customer_id, order_date, total_amount, status, shipping_address)
                VALUES (%s, NOW(), 99.99, 'PENDING', 'Rollback Test Destination');
            """, (self.test_customer_id,))
            test_order_id = cursor.lastrowid

            # Trigger intentional integrity violation (e.g. non-existent product ID 999999 violating FK)
            cursor.execute("""
                INSERT INTO order_items (order_id, product_id, quantity, unit_price, subtotal)
                VALUES (%s, 999999, 1, 99.99, 99.99);
            """, (test_order_id,))
            conn.commit()
            self.fail("Foreign key violation should have triggered an exception")
        except Exception:
            # Explicit rollback
            conn.rollback()

        cursor.close()
        conn.close()

        # Confirm the order header was rolled back and does not exist in MySQL
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT COUNT(*) AS c FROM orders WHERE shipping_address = 'Rollback Test Destination';")
            self.assertEqual(cursor.fetchone()['c'], 0)

    def test_08_order_history_and_authorization(self):
        """Verify order history listing and access control (preventing unauthorized cross-customer access)."""
        # Logged in as test customer
        self.client.post('/login', data={'email': self.test_email, 'password': self.test_password})

        # Order history page
        res_history = self.client.get('/orders')
        self.assertEqual(res_history.status_code, 200)
        self.assertIn(f"#{self.test_order_id}", res_history.get_data(as_text=True))

        # View own invoice receipt
        res_receipt = self.client.get(f'/orders/{self.test_order_id}')
        self.assertEqual(res_receipt.status_code, 200)
        self.assertIn("SIMULATED INVOICE", res_receipt.get_data(as_text=True))

        # Log in as a different customer (e.g. alex@example.com)
        self.client.get('/logout')
        self.client.post('/login', data={'email': 'alex@example.com', 'password': 'alex123'})

        # Alex attempting to access test customer's invoice receipt must return 403 Forbidden
        res_forbidden = self.client.get(f'/orders/{self.test_order_id}')
        self.assertEqual(res_forbidden.status_code, 403)

if __name__ == '__main__':
    unittest.main()
