import re
from functools import wraps
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from database.db import get_db_cursor
from services.email_service import EmailService

auth_bp = Blueprint('auth', __name__)

def login_required(f):
    """Decorator ensuring that only authenticated customers or admins access protected routes."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'customer_id' not in session:
            flash('Please log in to access this feature.', 'warning')
            return redirect(url_for('auth.login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

def is_valid_email(email):
    """Validates email format."""
    return re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email) is not None

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """
    Customer Registration:
    Validates input, securely hashes password with werkzeug.security,
    and inserts new customer into MySQL customers table.
    """
    if 'customer_id' in session:
        return redirect(url_for('products.product_explorer'))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        phone = request.form.get('phone', '').strip()
        address = request.form.get('address', '').strip()

        # Input Validation
        if not full_name:
            flash('Full name is required.', 'error')
            return render_template('auth/register.html', full_name=full_name, email=email, phone=phone, address=address)

        if not is_valid_email(email):
            flash('Please enter a valid email address.', 'error')
            return render_template('auth/register.html', full_name=full_name, email=email, phone=phone, address=address)

        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('auth/register.html', full_name=full_name, email=email, phone=phone, address=address)

        if password != confirm_password:
            flash('Passwords do not match. Please re-enter.', 'error')
            return render_template('auth/register.html', full_name=full_name, email=email, phone=phone, address=address)

        with get_db_cursor(commit=True, dictionary=True) as cursor:
            # Check for existing email to prevent duplicate accounts
            cursor.execute("SELECT customer_id FROM customers WHERE email = %s;", (email,))
            existing = cursor.fetchone()
            if existing:
                flash('An account with this email address already exists. Please log in.', 'error')
                return render_template('auth/register.html', full_name=full_name, email=email, phone=phone, address=address)

            # Securely hash password using werkzeug.security
            password_hash = generate_password_hash(password)

            # Parameterized insert into MySQL customers table
            cursor.execute("""
                INSERT INTO customers (full_name, email, password_hash, phone, address, role)
                VALUES (%s, %s, %s, %s, %s, 'customer');
            """, (full_name, email, password_hash, phone, address))

            new_customer_id = cursor.lastrowid

        flash('Registration successful! You can now log in with your credentials.', 'success')
        return redirect(url_for('auth.login', email=email))

    return render_template('auth/register.html')

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """
    Customer & Admin Login:
    Verifies credentials using check_password_hash and initializes session.
    """
    if 'customer_id' in session:
        return redirect(url_for('products.product_explorer'))

    next_url = request.args.get('next', '')

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        next_url = request.form.get('next', '')

        if not email or not password:
            flash('Please provide both email and password.', 'error')
            return render_template('auth/login.html', email=email, next=next_url)

        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT customer_id, full_name, email, password_hash, role
                FROM customers
                WHERE email = %s;
            """, (email,))
            customer = cursor.fetchone()

        if not customer or not check_password_hash(customer['password_hash'], password):
            flash('Invalid email or password. Please try again.', 'error')
            return render_template('auth/login.html', email=email, next=next_url)

        # Initialize session variables
        session.clear()
        session['customer_id'] = customer['customer_id']
        session['full_name'] = customer['full_name']
        session['email'] = customer['email']
        session['role'] = customer['role']

        flash(f"Welcome back, {customer['full_name']}!", 'success')

        if next_url and next_url.startswith('/'):
            return redirect(next_url)
        return redirect(url_for('products.product_explorer'))

    prefilled_email = request.args.get('email', '')
    return render_template('auth/login.html', email=prefilled_email, next=next_url)

@auth_bp.route('/logout')
def logout():
    """Logs out the current customer and clears session."""
    session.clear()
    flash('You have been successfully logged out.', 'info')
    return redirect(url_for('main.index'))

@auth_bp.route('/profile')
@login_required
def profile():
    """Customer profile displaying account details and order summary."""
    customer_id = session['customer_id']
    with get_db_cursor(commit=False, dictionary=True) as cursor:
        cursor.execute("""
            SELECT customer_id, full_name, email, phone, address, role, created_at
            FROM customers
            WHERE customer_id = %s;
        """, (customer_id,))
        customer = cursor.fetchone()

        # Order statistics
        cursor.execute("""
            SELECT COUNT(*) AS total_orders,
                   COALESCE(SUM(total_amount), 0.00) AS total_spent
            FROM orders
            WHERE customer_id = %s;
        """, (customer_id,))
        order_stats = cursor.fetchone()

    return render_template('auth/profile.html', customer=customer, stats=order_stats)

@auth_bp.route('/auth/otp/request', methods=['GET', 'POST'])
def request_otp():
    """
    Initiates email OTP dispatch for either instant passwordless login
    or self-service password reset.
    """
    if 'customer_id' in session:
        return redirect(url_for('products.product_explorer'))

    purpose = request.args.get('purpose', 'login')

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        purpose = request.form.get('purpose', 'login')

        if not email or not is_valid_email(email):
            flash('Please enter a valid email address.', 'error')
            return render_template('auth/request_otp.html', email=email, purpose=purpose)

        with get_db_cursor(commit=True, dictionary=True) as cursor:
            cursor.execute("SELECT customer_id, full_name, email FROM customers WHERE email = %s;", (email,))
            customer = cursor.fetchone()

            if not customer:
                flash(f"No account registered with '{email}'. Please check the address or sign up.", 'error')
                return render_template('auth/request_otp.html', email=email, purpose=purpose)

            # Generate 6-digit OTP
            otp_code = EmailService.generate_otp(6)

            # Invalidate any previous unused OTPs for this customer & purpose
            cursor.execute("""
                UPDATE auth_otps
                SET is_used = 1
                WHERE customer_id = %s AND purpose = %s AND is_used = 0;
            """, (customer['customer_id'], purpose))

            # Insert new OTP record with 10-minute expiry
            cursor.execute("""
                INSERT INTO auth_otps (customer_id, email, otp_code, purpose, expires_at)
                VALUES (%s, %s, %s, %s, DATE_ADD(NOW(), INTERVAL 10 MINUTE));
            """, (customer['customer_id'], email, otp_code, purpose))

        # Send email via SMTP or fallback to development mode
        dispatch_res = EmailService.send_otp_email(
            to_email=email,
            otp_code=otp_code,
            purpose=purpose,
            user_name=customer['full_name']
        )

        session['otp_email'] = email
        session['otp_purpose'] = purpose
        if dispatch_res.get('mode') == 'dev_simulated':
            session['dev_otp'] = otp_code
        else:
            session.pop('dev_otp', None)

        flash(f"Verification code sent to {email}. Please enter the 6-digit OTP below.", 'info')
        return redirect(url_for('auth.verify_otp'))

    return render_template('auth/request_otp.html', purpose=purpose)

@auth_bp.route('/auth/otp/verify', methods=['GET', 'POST'])
def verify_otp():
    """
    Verifies the 6-digit OTP against auth_otps table.
    If purpose is 'login', logs user in immediately.
    If purpose is 'password_reset', grants token to reset password.
    """
    if 'customer_id' in session:
        return redirect(url_for('products.product_explorer'))

    email = session.get('otp_email')
    purpose = session.get('otp_purpose', 'login')
    dev_otp = session.get('dev_otp')

    if not email:
        flash('Session expired. Please request a new verification code.', 'warning')
        return redirect(url_for('auth.request_otp'))

    if request.method == 'POST':
        otp_entered = request.form.get('otp_code', '').strip()

        with get_db_cursor(commit=True, dictionary=True) as cursor:
            # Query active, non-expired, unused OTP
            cursor.execute("""
                SELECT o.otp_id, o.customer_id, o.email, o.purpose,
                       c.full_name, c.role
                FROM auth_otps o
                JOIN customers c ON o.customer_id = c.customer_id
                WHERE o.email = %s
                  AND o.otp_code = %s
                  AND o.is_used = 0
                  AND o.expires_at >= NOW()
                ORDER BY o.otp_id DESC
                LIMIT 1;
            """, (email, otp_entered))
            otp_record = cursor.fetchone()

            if not otp_record:
                flash('Invalid or expired OTP code. Please check and try again.', 'error')
                return render_template('auth/verify_otp.html', email=email, purpose=purpose, dev_otp=dev_otp)

            # Mark OTP as used (replay protection)
            cursor.execute("UPDATE auth_otps SET is_used = 1 WHERE otp_id = %s;", (otp_record['otp_id'],))

        # Action based on purpose
        if purpose == 'login':
            session.clear()
            session['customer_id'] = otp_record['customer_id']
            session['full_name'] = otp_record['full_name']
            session['email'] = otp_record['email']
            session['role'] = otp_record['role']
            flash(f"Logged in successfully via email OTP! Welcome back, {otp_record['full_name']}.", 'success')
            return redirect(url_for('products.product_explorer'))

        elif purpose == 'password_reset':
            session['password_reset_authorized_email'] = email
            session['password_reset_customer_id'] = otp_record['customer_id']
            flash('Code verified! Please set your new secure password.', 'success')
            return redirect(url_for('auth.reset_password'))

    return render_template('auth/verify_otp.html', email=email, purpose=purpose, dev_otp=dev_otp)

@auth_bp.route('/auth/password/reset', methods=['GET', 'POST'])
def reset_password():
    """
    Sets a new password for the customer after successful OTP verification.
    """
    email = session.get('password_reset_authorized_email')
    customer_id = session.get('password_reset_customer_id')

    if not email or not customer_id:
        flash('Unauthorized password reset session. Please request a new OTP.', 'warning')
        return redirect(url_for('auth.request_otp', purpose='password_reset'))

    if request.method == 'POST':
        new_password = request.form.get('new_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if len(new_password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('auth/reset_password.html', email=email)

        if new_password != confirm_password:
            flash('Passwords do not match. Please re-enter.', 'error')
            return render_template('auth/reset_password.html', email=email)

        # Hash new password
        password_hash = generate_password_hash(new_password)

        with get_db_cursor(commit=True, dictionary=True) as cursor:
            cursor.execute("""
                UPDATE customers
                SET password_hash = %s
                WHERE customer_id = %s;
            """, (password_hash, customer_id))

        # Clear reset authorization
        session.pop('password_reset_authorized_email', None)
        session.pop('password_reset_customer_id', None)
        session.pop('otp_email', None)
        session.pop('dev_otp', None)

        flash('Password updated successfully! Please log in with your new password.', 'success')
        return redirect(url_for('auth.login', email=email))

    return render_template('auth/reset_password.html', email=email)
