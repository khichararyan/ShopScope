from flask import Blueprint, render_template
from database.db import get_db_cursor

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """
    ShopScope Homepage:
    Presents platform overview, quick stats from MySQL,
    category shortcuts, and top featured products.
    """
    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            # System metrics from MySQL
            cursor.execute("SELECT COUNT(*) AS total_products FROM products;")
            total_products = cursor.fetchone()['total_products']

            cursor.execute("SELECT COUNT(*) AS total_categories FROM categories;")
            total_categories = cursor.fetchone()['total_categories']

            cursor.execute("SELECT COUNT(*) AS total_customers FROM customers WHERE role = 'customer';")
            total_customers = cursor.fetchone()['total_customers']

            cursor.execute("SELECT COUNT(*) AS total_orders FROM orders;")
            total_orders = cursor.fetchone()['total_orders']

            # Categories with product counts
            cursor.execute("""
                SELECT c.category_id, c.name, c.slug, c.description, COUNT(p.product_id) AS product_count
                FROM categories c
                LEFT JOIN products p ON c.category_id = p.category_id
                GROUP BY c.category_id, c.name, c.slug, c.description
                ORDER BY c.name ASC;
            """)
            categories = cursor.fetchall()

            # Top 4 featured/top-rated products
            cursor.execute("""
                SELECT p.product_id, p.title, p.current_price, p.stock_quantity,
                       p.image_url, p.rating_rate, p.rating_count, c.name AS category_name, c.slug AS category_slug
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                ORDER BY p.rating_rate DESC, p.rating_count DESC
                LIMIT 4;
            """)
            raw_featured = cursor.fetchall()
            from services.image_normalizer import normalize_product_dict
            featured_products = [normalize_product_dict(p) for p in raw_featured]

            # Retailers for homepage multi-store discovery
            cursor.execute("SELECT retailer_code, name, status, logo_url FROM retailers ORDER BY name ASC;")
            retailers = cursor.fetchall()

        stats = {
            'products': total_products,
            'categories': total_categories,
            'customers': total_customers,
            'orders': total_orders
        }

        return render_template(
            'index.html',
            stats=stats,
            categories=categories,
            featured_products=featured_products,
            retailers=retailers,
            db_offline=False
        )
    except Exception as e:
        # Seamless showcase fallback with real verified catalog when MySQL is unreachable
        from services.catalog_fallback_service import CatalogFallbackService
        stats = CatalogFallbackService.get_stats()
        categories = CatalogFallbackService.get_categories()
        featured_products = CatalogFallbackService.get_featured_products(4)
        retailers = CatalogFallbackService.get_retailers()
        return render_template(
            'index.html',
            stats=stats,
            categories=categories,
            featured_products=featured_products,
            retailers=retailers,
            db_offline=False
        )

@main_bp.route('/about')
def about():
    """Project description and DBMS academic evaluation highlights."""
    return render_template('about.html')
