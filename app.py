import os
import socket
from flask import Flask, render_template, session
from config import Config
from database.db import get_db_cursor

def get_available_port(preferred_port=5000, fallback_port=5001):
    """
    Determines the best port to bind.
    If PORT is explicitly configured in environment / .env, uses that.
    Otherwise checks if preferred_port (5000) is available; if occupied
    (e.g., by macOS AirPlay Receiver / ControlCenter), automatically uses fallback_port (5001).
    """
    env_port = os.getenv('PORT')
    if env_port:
        try:
            return int(env_port)
        except ValueError:
            pass

    # Test binding to preferred port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(('0.0.0.0', preferred_port))
            return preferred_port
        except OSError:
            print(f"[NOTICE] Port {preferred_port} is already in use by another program (e.g., macOS AirPlay Receiver).")
            print(f"[NOTICE] ShopScope is binding to port {fallback_port} instead.")
            return fallback_port

def create_app():
    """Application factory for ShopScope."""
    app = Flask(__name__)
    app.config.from_object(Config)

    # Register custom Jinja filters
    from services.currency_service import (
        convert_and_format_inr,
        format_inr,
        usd_to_inr,
        get_usd_to_inr_info
    )

    @app.template_filter('currency')
    def currency_filter(value):
        """Converts USD amount to INR and formats using the Indian Numbering System (e.g. ₹1,25,000.00)."""
        try:
            return convert_and_format_inr(value)
        except Exception:
            return "₹0.00"

    @app.template_filter('currency_usd')
    def currency_usd_filter(value):
        """Deprecated USD filter: formats in INR to enforce application-wide Indian Rupee policy."""
        try:
            return convert_and_format_inr(value)
        except (ValueError, TypeError):
            return "₹0.00"

    @app.template_filter('currency_inr_raw')
    def currency_inr_raw_filter(value):
        """Formats an amount that is already in INR using Indian Numbering System."""
        try:
            return format_inr(value)
        except Exception:
            return "₹0.00"

    @app.template_filter('to_inr')
    def to_inr_filter(value):
        """Returns numeric float value in INR."""
        try:
            return usd_to_inr(value)
        except Exception:
            return 0.00

    @app.template_filter('round_rating')
    def round_rating_filter(value):
        try:
            return f"{float(value):.1f}"
        except (ValueError, TypeError):
            return "0.0"

    @app.template_filter('is_valid_url')
    def is_valid_url_filter(value):
        """Validates that a product URL is non-empty, well-formed, and points to a specific product page."""
        from services.url_validator import is_valid_product_url
        return is_valid_product_url(value)

    # Context processor to inject user session, cart counter & exchange rate into templates
    @app.context_processor
    def inject_user_and_cart():
        user = None
        cart_count = 0
        unread_notifs = 0
        if 'customer_id' in session:
            user = {
                'id': session['customer_id'],
                'name': session.get('full_name', ''),
                'email': session.get('email', ''),
                'role': session.get('role', 'customer')
            }
            try:
                with get_db_cursor(commit=False, dictionary=True) as cursor:
                    cursor.execute("""
                        SELECT COALESCE(SUM(quantity), 0) AS total_items
                        FROM cart_items
                        WHERE customer_id = %s;
                    """, (session['customer_id'],))
                    row = cursor.fetchone()
                    if row:
                        cart_count = int(row['total_items'])
                        
                from services.alert_service import AlertService
                unread_notifs = AlertService.get_unread_count(session['customer_id'])
            except Exception:
                pass
        
        # Get live or cached exchange rate information
        exchange_info = get_usd_to_inr_info()

        return {
            'current_user': user,
            'nav_cart_count': cart_count,
            'unread_notification_count': unread_notifs,
            'exchange_rate_info': exchange_info
        }

    # Register Blueprints
    from routes.main_routes import main_bp
    from routes.product_routes import product_bp
    from routes.compare_routes import compare_bp
    from routes.auth_routes import auth_bp
    from routes.cart_routes import cart_bp
    from routes.order_routes import order_bp
    from routes.analytics_routes import analytics_bp
    from routes.admin_routes import admin_bp
    from routes.csv_routes import csv_bp
    from routes.retailer_routes import retailer_bp
    from routes.alert_routes import alert_bp
    from routes.db_lab_routes import db_lab_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(product_bp)
    app.register_blueprint(compare_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(cart_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(analytics_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(csv_bp)
    app.register_blueprint(retailer_bp)
    app.register_blueprint(alert_bp)
    app.register_blueprint(db_lab_bp)

    # Error handlers
    from werkzeug.exceptions import HTTPException

    @app.errorhandler(404)
    def page_not_found(e):
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template('500.html', error=str(e)), 500

    @app.errorhandler(Exception)
    def handle_unhandled_exception(e):
        if isinstance(e, HTTPException):
            return e
        app.logger.error(f"Unhandled Server Exception: {e}", exc_info=True)
        return render_template('500.html', error=str(e)), 500

    return app


app = create_app()


if __name__ == '__main__':
    port = get_available_port(preferred_port=5000, fallback_port=5001)
    print("=" * 65)
    print(f" ShopScope Web Application is ready!")
    print(f" Access in your browser: http://localhost:{port}")
    print("=" * 65)
    app.run(host='0.0.0.0', port=port, debug=True)
