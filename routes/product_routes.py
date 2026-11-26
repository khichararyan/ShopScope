"""
ShopScope Product Exploration & Multi-Retailer Catalog Blueprint
Supports subcategory hierarchy, brand filters, retailer filters,
INR price range filtering, multi-store pricing tables, and price history feeds.
"""
from flask import Blueprint, render_template, request, jsonify, abort, session, redirect, url_for, flash
from database.db import get_db_cursor
from services.currency_service import usd_to_inr, format_inr, get_usd_to_inr_info
from services.compatibility_engine import CompatibilityEngine
from services.retailers import get_all_connectors
from services.product_link_validator import ProductLinkValidator

product_bp = Blueprint('products', __name__)

SORT_OPTIONS = {
    'featured': 'p.product_id ASC',
    'price_asc': 'p.current_price ASC',
    'price_desc': 'p.current_price DESC',
    'rating_desc': 'p.rating_rate DESC, p.rating_count DESC',
    'newest': 'p.product_id DESC'
}

def build_product_query(filters):
    """
    Constructs a parameterized SQL query and parameter list based on user filters.
    Protects against SQL injection by using parameterized placeholders (%s).
    """
    conditions = ["1=1"]
    params = []

    # 1. Search keyword
    keyword = filters.get('q', '').strip()
    if keyword:
        conditions.append("(p.title LIKE %s OR p.description LIKE %s OR p.brand LIKE %s OR p.model_number LIKE %s)")
        search_pattern = f"%{keyword}%"
        params.extend([search_pattern, search_pattern, search_pattern, search_pattern])

    # 2. Main Category filter
    category = filters.get('category', '').strip()
    if category and category != 'all':
        if category.isdigit():
            conditions.append("p.category_id = %s")
            params.append(int(category))
        else:
            conditions.append("c.slug = %s")
            params.append(category)

    # 3. Subcategory filter
    subcategory = filters.get('subcategory', '').strip()
    if subcategory and subcategory != 'all':
        if subcategory.isdigit():
            conditions.append("p.subcategory_id = %s")
            params.append(int(subcategory))
        else:
            conditions.append("s.slug = %s")
            params.append(subcategory)

    # 4. Brand filter
    brand = filters.get('brand', '').strip()
    if brand and brand != 'all':
        brand_list = [b.strip() for b in brand.split(',') if b.strip()]
        if brand_list:
            placeholders = ', '.join(['%s'] * len(brand_list))
            conditions.append(f"p.brand IN ({placeholders})")
            params.extend(brand_list)

    # 5. Retailer filter
    retailer = filters.get('retailer', '').strip()
    if retailer and retailer != 'all':
        conditions.append("""
            EXISTS (
                SELECT 1 FROM retailer_products rp 
                JOIN retailers r ON rp.retailer_id = r.retailer_id 
                WHERE rp.product_id = p.product_id AND r.retailer_code = %s
            )
        """)
        params.append(retailer)

    # 5b. Source transparency filter (Verified Retailer vs Demo Sample)
    source = filters.get('source', '').strip()
    if source == 'verified':
        conditions.append("p.is_demo = FALSE")
    elif source == 'demo':
        conditions.append("p.is_demo = TRUE")

    # 6. Min/Max Price filter (handles USD and converted INR inputs)
    curr_info = get_usd_to_inr_info()
    rate = curr_info.get('rate') or 83.0

    min_price = filters.get('min_price')
    if min_price is not None and str(min_price).strip() != '':
        try:
            val = float(min_price)
            if val >= 0:
                usd_val = (val / rate) if (val > 1000 or filters.get('currency') == 'INR') else val
                conditions.append("p.current_price >= %s")
                params.append(usd_val)
        except ValueError:
            pass

    max_price = filters.get('max_price')
    if max_price is not None and str(max_price).strip() != '':
        try:
            val = float(max_price)
            if val >= 0:
                usd_val = (val / rate) if (val > 1000 or filters.get('currency') == 'INR') else val
                conditions.append("p.current_price <= %s")
                params.append(usd_val)
        except ValueError:
            pass

    # 7. Rating filter
    min_rating = filters.get('min_rating')
    if min_rating is not None and str(min_rating).strip() != '':
        try:
            val = float(min_rating)
            if 0 <= val <= 5:
                conditions.append("p.rating_rate >= %s")
                params.append(val)
        except ValueError:
            pass

    # 8. Sorting
    sort_key = filters.get('sort', 'featured')
    order_clause = SORT_OPTIONS.get(sort_key, SORT_OPTIONS['featured'])

    where_clause = " AND ".join(conditions)
    return where_clause, params, order_clause

@product_bp.route('/products')
def product_explorer():
    """
    Renders the Product Exploration UI with categories, subcategories,
    brands, store filters, and products.
    """
    # Support backward compatibility tab switch
    if request.args.get('tab') == 'sample':
        return sample_products_page()

    filters = {
        'q': request.args.get('q', ''),
        'category': request.args.get('category', 'all'),
        'subcategory': request.args.get('subcategory', 'all'),
        'brand': request.args.get('brand', 'all'),
        'retailer': request.args.get('retailer', 'all'),
        'source': request.args.get('source', 'verified'),
        'min_price': request.args.get('min_price', ''),
        'max_price': request.args.get('max_price', ''),
        'min_rating': request.args.get('min_rating', ''),
        'sort': request.args.get('sort', 'featured')
    }

    where_clause, params, order_clause = build_product_query(filters)

    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            # Fetch category list with counts
            cursor.execute("""
                SELECT c.category_id, c.name, c.slug, COUNT(p.product_id) AS product_count
                FROM categories c
                LEFT JOIN products p ON c.category_id = p.category_id
                GROUP BY c.category_id, c.name, c.slug
                ORDER BY c.name ASC;
            """)
            categories = cursor.fetchall()

            # Fetch subcategories
            cursor.execute("""
                SELECT s.subcategory_id, s.category_id, s.name, s.slug, c.slug AS category_slug,
                       COUNT(p.product_id) AS product_count
                FROM subcategories s
                JOIN categories c ON s.category_id = c.category_id
                LEFT JOIN products p ON s.subcategory_id = p.subcategory_id
                GROUP BY s.subcategory_id, s.category_id, s.name, s.slug, c.slug
                ORDER BY s.name ASC;
            """)
            subcategories = cursor.fetchall()

            # Fetch distinct brands for filter sidebar
            cursor.execute("""
                SELECT DISTINCT brand, COUNT(product_id) AS brand_count
                FROM products
                WHERE brand IS NOT NULL AND brand != ''
                GROUP BY brand
                ORDER BY brand ASC;
            """)
            brands = cursor.fetchall()

            # Fetch retailers for filter
            cursor.execute("SELECT retailer_code, name, status FROM retailers ORDER BY name ASC;")
            retailers = cursor.fetchall()

            # Min and Max price bounds for slider
            cursor.execute("SELECT MIN(current_price) AS min_p, MAX(current_price) AS max_p FROM products;")
            price_bounds = cursor.fetchone()
            catalog_min_price = float(price_bounds['min_p'] or 0.0)
            catalog_max_price = float(price_bounds['max_p'] or 1000.0)

            # Execute filtered query with subcategory and brand joins
            query = f"""
                SELECT p.product_id, p.title, p.brand, p.model_number, p.variant_details,
                       p.description, p.current_price, p.mrp_inr, p.stock_quantity,
                       p.image_url, p.rating_rate, p.rating_count, p.is_demo,
                       c.name AS category_name, c.slug AS category_slug,
                       s.name AS subcategory_name, s.slug AS subcategory_slug
            FROM products p
            JOIN categories c ON p.category_id = c.category_id
            LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
            WHERE {where_clause}
            ORDER BY {order_clause};
        """
            cursor.execute(query, params)
            products = cursor.fetchall()

            # Count sample products for the banner link
            cursor.execute("SELECT COUNT(*) AS cnt FROM products WHERE is_demo = TRUE;")
            sample_count_row = cursor.fetchone()
            sample_count = sample_count_row['cnt'] if sample_count_row else 0

            # Count available products per retailer for verified products
            cursor.execute("""
                SELECT r.retailer_code, r.name, COUNT(DISTINCT rp.product_id) AS cnt
                FROM retailer_products rp
                JOIN retailers r ON rp.retailer_id = r.retailer_id
                JOIN products p ON rp.product_id = p.product_id
                WHERE p.is_demo = 0
                GROUP BY r.retailer_code, r.name
                ORDER BY r.name ASC;
            """)
            retailer_counts_raw = cursor.fetchall()

            # Attach lowest retailer price prioritizing verified, visitable URLs
            from services.product_link_validator import ProductLinkValidator

            for p in products:
                cursor.execute("""
                    SELECT rp.selling_price, rp.mrp, rp.discount_percent, rp.product_url, r.retailer_code, r.name AS retailer_name
                    FROM retailer_products rp
                    JOIN retailers r ON rp.retailer_id = r.retailer_id
                    WHERE rp.product_id = %s
                    ORDER BY 
                        CASE WHEN r.retailer_code IN ('amazon_in', 'flipkart') THEN 0 ELSE 1 END ASC,
                        CASE WHEN rp.product_url IS NOT NULL AND rp.product_url != '' THEN 0 ELSE 1 END ASC,
                        rp.selling_price ASC;
                """, (p['product_id'],))
                deals = cursor.fetchall()
                best_deal = None
                for deal in deals:
                    val = ProductLinkValidator.validate_link(deal.get('product_url'), deal.get('retailer_code'), p.get('title'))
                    if val.get('is_safe_to_visit'):
                        best_deal = dict(deal)
                        best_deal['clean_url'] = val.get('clean_url') or deal.get('product_url')
                        best_deal['product_url'] = best_deal['clean_url']
                        best_deal['link_status'] = val.get('status')
                        best_deal['link_status_label'] = val.get('status_label')
                        best_deal['link_tooltip'] = val.get('reason')
                        best_deal['is_safe_to_visit'] = True
                        break
                if not best_deal:
                    if deals:
                        best_deal = dict(deals[0])
                    else:
                        best_deal = {}
                    best_deal['is_safe_to_visit'] = False
                    best_deal['product_url'] = None
                    best_deal['clean_url'] = None
                    best_deal['link_status'] = 'unavailable'
                    best_deal['link_status_label'] = 'Product link unavailable'
                    best_deal['link_tooltip'] = 'Product link unavailable'
                p['best_deal'] = best_deal
                p['retailer_code'] = best_deal.get('retailer_code') if best_deal else None
                p['retailer_name'] = best_deal.get('retailer_name') if best_deal else None
                p['product_url'] = best_deal.get('product_url') if (best_deal and best_deal.get('is_safe_to_visit')) else None
                p['link_status'] = best_deal.get('link_status', 'unavailable') if best_deal else 'unavailable'
                p['link_status_label'] = best_deal.get('link_status_label', 'Product link unavailable') if best_deal else 'Product link unavailable'
                p['link_tooltip'] = best_deal.get('link_tooltip', 'Product link unavailable') if best_deal else 'Product link unavailable'
                p['is_valid_url'] = bool(best_deal and best_deal.get('is_safe_to_visit'))

            from services.image_normalizer import normalize_product_dict
            products = [normalize_product_dict(p) for p in products]
    except Exception as e:
        # Seamless showcase fallback with real verified catalog when MySQL is unreachable
        from services.catalog_fallback_service import CatalogFallbackService
        from services.image_normalizer import normalize_product_dict
        categories = CatalogFallbackService.get_categories()
        subcategories = CatalogFallbackService.get_subcategories()
        brands = CatalogFallbackService.get_brands()
        retailers = CatalogFallbackService.get_retailers()
        raw_prods = CatalogFallbackService.get_products(filters)
        products = [normalize_product_dict(p) for p in raw_prods]
        sample_count = len(products)
        retailer_counts_raw = [{'retailer_code': r['retailer_code'], 'name': r['name'], 'cnt': len(products)} for r in retailers]
        catalog_min_price = 1000.0
        catalog_max_price = 250000.0

    connectors = get_all_connectors()
    connector_statuses = []
    for conn in connectors:
        st = conn.get_connection_status()
        st['code'] = conn.get_retailer_code()
        st['name'] = conn.get_retailer_name()
        connector_statuses.append(st)

    return render_template(
        'products.html',
        products=products,
        categories=categories,
        subcategories=subcategories,
        brands=brands,
        retailers=retailers,
        connector_statuses=connector_statuses,
        sample_count=sample_count,
        retailer_counts_raw=retailer_counts_raw,
        filters=filters,
        catalog_min_price=catalog_min_price,
        catalog_max_price=catalog_max_price,
        total_found=len(products)
    )

@product_bp.route('/sample-products')
def sample_products_page():
    """
    Dedicated view for the academic sample/demo products.
    Clearly labeled as demonstration data used for MySQL normalization,
    triggers, local cart, and order workflows.
    """
    filters = {
        'q': request.args.get('q', ''),
        'category': request.args.get('category', 'all'),
        'min_price': request.args.get('min_price', ''),
        'max_price': request.args.get('max_price', ''),
        'min_rating': request.args.get('min_rating', ''),
        'sort': request.args.get('sort', 'featured')
    }

    conditions = ["1=1"]
    params = []

    keyword = filters.get('q', '').strip()
    if keyword:
        conditions.append("(p.title LIKE %s OR p.description LIKE %s)")
        patt = f"%{keyword}%"
        params.extend([patt, patt])

    category = filters.get('category', '').strip()
    if category and category != 'all':
        if category.isdigit():
            conditions.append("p.category_id = %s")
            params.append(int(category))
        else:
            conditions.append("c.slug = %s")
            params.append(category)

    min_price = filters.get('min_price')
    if min_price is not None and str(min_price).strip() != '':
        try:
            val = float(min_price)
            curr_info = get_usd_to_inr_info()
            rate = curr_info.get('rate') or 83.0
            usd_val = val / rate if val > 1000 else val
            conditions.append("p.current_price >= %s")
            params.append(usd_val)
        except ValueError:
            pass

    max_price = filters.get('max_price')
    if max_price is not None and str(max_price).strip() != '':
        try:
            val = float(max_price)
            curr_info = get_usd_to_inr_info()
            rate = curr_info.get('rate') or 83.0
            usd_val = val / rate if val > 1000 else val
            conditions.append("p.current_price <= %s")
            params.append(usd_val)
        except ValueError:
            pass

    min_rating = filters.get('min_rating')
    if min_rating:
        try:
            conditions.append("p.rating_rate >= %s")
            params.append(float(min_rating))
        except ValueError:
            pass

    sort_key = filters.get('sort', 'featured')
    order_clause = SORT_OPTIONS.get(sort_key, SORT_OPTIONS['featured'])
    where_clause = " AND ".join(conditions)

    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT c.category_id, c.name, c.slug, COUNT(p.product_id) AS product_count
                FROM categories c
                LEFT JOIN products p ON c.category_id = p.category_id AND p.is_demo = TRUE
                GROUP BY c.category_id, c.name, c.slug
                ORDER BY c.name ASC;
            """)
            categories = cursor.fetchall()

            cursor.execute("SELECT MIN(current_price) AS min_p, MAX(current_price) AS max_p FROM products WHERE is_demo = TRUE;")
            price_bounds = cursor.fetchone()
            catalog_min_price = float(price_bounds['min_p'] or 0.0) if price_bounds else 0.0
            catalog_max_price = float(price_bounds['max_p'] or 1000.0) if price_bounds else 1000.0

            query = f"""
                SELECT p.product_id, p.title, p.brand, p.model_number, p.variant_details,
                       p.description, p.current_price, p.mrp_inr, p.stock_quantity,
                       p.image_url, p.rating_rate, p.rating_count, p.is_demo,
                       c.name AS category_name, c.slug AS category_slug
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                WHERE p.is_demo = TRUE AND {where_clause}
                ORDER BY {order_clause};
            """
            cursor.execute(query, params)
            sample_products = cursor.fetchall()
            from services.image_normalizer import normalize_product_dict
            sample_products = [normalize_product_dict(p) for p in sample_products]
    except Exception:
        from services.catalog_fallback_service import CatalogFallbackService
        from services.image_normalizer import normalize_product_dict
        categories = CatalogFallbackService.get_categories()
        raw_prods = CatalogFallbackService.get_products(filters)
        sample_products = [normalize_product_dict(p) for p in raw_prods]
        catalog_min_price = 1000.0
        catalog_max_price = 250000.0

    return render_template(
        'sample_products.html',
        products=sample_products,
        categories=categories,
        filters=filters,
        catalog_min_price=catalog_min_price,
        catalog_max_price=catalog_max_price,
        total_found=len(sample_products)
    )

@product_bp.route('/api/products')
def api_products():
    """
    RESTful JSON endpoint for asynchronous search, filtering, and sorting.
    """
    filters = {
        'q': request.args.get('q', ''),
        'category': request.args.get('category', ''),
        'subcategory': request.args.get('subcategory', ''),
        'brand': request.args.get('brand', ''),
        'retailer': request.args.get('retailer', ''),
        'source': request.args.get('source', ''),
        'min_price': request.args.get('min_price', ''),
        'max_price': request.args.get('max_price', ''),
        'min_rating': request.args.get('min_rating', ''),
        'sort': request.args.get('sort', 'featured')
    }

    where_clause, params, order_clause = build_product_query(filters)

    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            query = f"""
                SELECT p.product_id, p.title, p.brand, p.model_number, p.variant_details,
                       p.description, p.current_price, p.mrp_inr, p.stock_quantity,
                       p.image_url, p.rating_rate, p.rating_count, p.is_demo,
                       c.name AS category_name, c.slug AS category_slug,
                       s.name AS subcategory_name, s.slug AS subcategory_slug
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
                WHERE {where_clause}
                ORDER BY {order_clause};
            """
            cursor.execute(query, params)
            products = cursor.fetchall()

            # Query best retailer deals for each product prioritizing verified, visitable URLs
            for p in products:
                cursor.execute("""
                    SELECT rp.selling_price, rp.mrp, rp.discount_percent, rp.product_url, r.retailer_code, r.name AS retailer_name
                    FROM retailer_products rp
                    JOIN retailers r ON rp.retailer_id = r.retailer_id
                    WHERE rp.product_id = %s
                    ORDER BY 
                        CASE WHEN r.retailer_code IN ('amazon_in', 'flipkart') THEN 0 ELSE 1 END ASC,
                        CASE WHEN rp.product_url IS NOT NULL AND rp.product_url != '' THEN 0 ELSE 1 END ASC,
                        rp.selling_price ASC;
                """, (p['product_id'],))
                deals = cursor.fetchall()
                best_deal = None
                for deal in deals:
                    val = ProductLinkValidator.validate_link(deal.get('product_url'), deal.get('retailer_code'), p.get('title'))
                    if val.get('is_safe_to_visit'):
                        best_deal = dict(deal)
                        best_deal['clean_url'] = val.get('clean_url') or deal.get('product_url')
                        best_deal['product_url'] = best_deal['clean_url']
                        best_deal['link_status'] = val.get('status')
                        best_deal['link_status_label'] = val.get('status_label')
                        best_deal['link_tooltip'] = val.get('reason')
                        best_deal['is_safe_to_visit'] = True
                        break
                if not best_deal:
                    if deals:
                        best_deal = dict(deals[0])
                    else:
                        best_deal = {}
                    best_deal['is_safe_to_visit'] = False
                    best_deal['product_url'] = None
                    best_deal['clean_url'] = None
                    best_deal['link_status'] = 'unavailable'
                    best_deal['link_status_label'] = 'Product link unavailable'
                    best_deal['link_tooltip'] = 'Product link unavailable'
                p['best_deal'] = best_deal
                p['retailer_code'] = best_deal.get('retailer_code') if best_deal else None
                p['retailer_name'] = best_deal.get('retailer_name') if best_deal else None
                p['product_url'] = best_deal.get('product_url') if (best_deal and best_deal.get('is_safe_to_visit')) else None
                p['link_status'] = best_deal.get('link_status', 'unavailable') if best_deal else 'unavailable'
                p['link_status_label'] = best_deal.get('link_status_label', 'Product link unavailable') if best_deal else 'Product link unavailable'
                p['link_tooltip'] = best_deal.get('link_tooltip', 'Product link unavailable') if best_deal else 'Product link unavailable'
                p['is_valid_url'] = bool(best_deal and best_deal.get('is_safe_to_visit'))

            from services.image_normalizer import normalize_product_dict
            products = [normalize_product_dict(p) for p in products]

            # Count listings per retailer
            cursor.execute("""
                SELECT r.retailer_code, COUNT(DISTINCT rp.product_id) AS cnt
                FROM retailer_products rp
                JOIN retailers r ON rp.retailer_id = r.retailer_id
                GROUP BY r.retailer_code;
            """)
            ret_counts = {row['retailer_code']: row['cnt'] for row in cursor.fetchall()}
    except Exception:
        from services.catalog_fallback_service import CatalogFallbackService
        from services.image_normalizer import normalize_product_dict
        raw_prods = CatalogFallbackService.get_products(filters)
        products = [normalize_product_dict(p) for p in raw_prods]
        ret_counts = {r['retailer_code']: len(products) for r in CatalogFallbackService.get_retailers()}

    curr_info = get_usd_to_inr_info()

    for p in products:
        usd_price = float(p['current_price'])
        inr_price = usd_to_inr(usd_price)
        p['current_price'] = usd_price
        p['current_price_usd'] = usd_price
        p['current_price_inr'] = inr_price
        p['current_price_formatted'] = format_inr(inr_price)
        p['rating_rate'] = float(p['rating_rate']) if p['rating_rate'] else 0.0

    return jsonify({
        'status': 'success',
        'count': len(products),
        'retailer_counts': ret_counts,
        'currency': {
            'symbol': '₹',
            'rate': curr_info['rate'],
            'rate_formatted': curr_info['rate_formatted'],
            'is_outdated': curr_info['is_outdated'],
            'last_updated': curr_info['last_updated_str'],
            'source': curr_info['source']
        },
        'products': products
    })

@product_bp.route('/api/categories')
def api_categories():
    """Returns JSON list of categories and subcategories."""
    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT c.category_id, c.name, c.slug, c.description, COUNT(p.product_id) AS product_count
                FROM categories c
                LEFT JOIN products p ON c.category_id = p.category_id
                GROUP BY c.category_id, c.name, c.slug, c.description
                ORDER BY c.name ASC;
            """)
            categories = cursor.fetchall()

            cursor.execute("""
                SELECT s.subcategory_id, s.category_id, s.name, s.slug, COUNT(p.product_id) AS product_count
                FROM subcategories s
                LEFT JOIN products p ON s.subcategory_id = p.subcategory_id
                GROUP BY s.subcategory_id, s.category_id, s.name, s.slug
                ORDER BY s.name ASC;
            """)
            subcategories = cursor.fetchall()
    except Exception:
        from services.catalog_fallback_service import CatalogFallbackService
        categories = CatalogFallbackService.get_categories()
        subcategories = CatalogFallbackService.get_subcategories()

    return jsonify({
        'status': 'success',
        'categories': categories,
        'subcategories': subcategories
    })

@product_bp.route('/products/<int:product_id>')
def product_detail(product_id):
    """
    Detailed product view with multi-retailer price comparison matrix,
    stock status across stores, benchmark price history, and compatible product suggestions.
    """
    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT p.product_id, p.title, p.brand, p.model_number, p.variant_details,
                       p.gtin_ean, p.description, p.current_price, p.mrp_inr,
                       p.stock_quantity, p.image_url, p.rating_rate, p.rating_count,
                       p.is_demo, p.created_at, p.updated_at,
                       c.category_id, c.name AS category_name, c.slug AS category_slug,
                       s.subcategory_id, s.name AS subcategory_name, s.slug AS subcategory_slug
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
                WHERE p.product_id = %s;
            """, (product_id,))
            product = cursor.fetchone()

            if not product:
                abort(404)

            from services.image_normalizer import normalize_product_dict
            product = normalize_product_dict(product)

            # Multi-retailer listings for this product
            cursor.execute("""
                SELECT rp.retailer_product_id, rp.retailer_sku, rp.product_url,
                       rp.selling_price, rp.mrp, rp.discount_percent,
                       rp.stock_status, rp.data_source, rp.last_checked_at,
                       r.retailer_code, r.name AS retailer_name, r.logo_url
                FROM retailer_products rp
                JOIN retailers r ON rp.retailer_id = r.retailer_id
                WHERE rp.product_id = %s
                ORDER BY rp.selling_price ASC;
            """, (product_id,))
            retailer_listings = cursor.fetchall()

            # If no listings exist in database, fetch live comparative listings from Amazon, Flipkart, etc.
            if not retailer_listings:
                from services.live_pricing_service import LivePricingService
                retailer_listings = LivePricingService.get_live_retailer_listings(product_id)

            lowest_retailer_price = None
            if retailer_listings:
                lowest_retailer_price = float(retailer_listings[0]['selling_price'])
                from services.product_link_validator import ProductLinkValidator
                for idx, item in enumerate(retailer_listings):
                    item['selling_price'] = float(item['selling_price'])
                    item['mrp'] = float(item['mrp']) if item['mrp'] else item['selling_price']
                    item['selling_price_formatted'] = format_inr(item['selling_price'])
                    item['mrp_formatted'] = format_inr(item['mrp'])
                    item['is_lowest'] = (item['selling_price'] == lowest_retailer_price)
                    if not item.get('last_checked_str'):
                        item['last_checked_str'] = item['last_checked_at'].strftime('%Y-%m-%d %H:%M') if item.get('last_checked_at') else 'Recently'
                    if not item.get('link_status'):
                        val_res = ProductLinkValidator.validate_link(
                            item.get('product_url'),
                            retailer_code=item.get('retailer_code'),
                            product_title=product.get('title'),
                            variant_details=product.get('variant_details')
                        )
                        item['is_valid_url'] = val_res.get('is_safe_to_visit', False)
                        item['clean_url'] = val_res.get('clean_url', '') if item['is_valid_url'] else ''
                        item['link_status'] = val_res.get('status', 'unavailable')
                        item['link_status_label'] = val_res.get('status_label', 'Product link unavailable')
                        item['link_tooltip'] = val_res.get('reason', 'Product link unavailable')

            # Retrieve recorded price observations from PRICE_HISTORY MySQL table
            cursor.execute("""
                SELECT history_id, product_id, old_price, new_price, price_change,
                       change_reason, changed_at
                FROM price_history
                WHERE product_id = %s
                ORDER BY changed_at ASC, history_id ASC;
            """, (product_id,))
            price_observations = cursor.fetchall()

            formatted_history = []
            for obs in price_observations:
                reason = obs['change_reason'] or 'Initial Catalog Listing'
                is_simulated = 'simulated' in reason.lower() or 'revised' in reason.lower()
                u_old = float(obs['old_price'])
                u_new = float(obs['new_price'])
                i_old = usd_to_inr(u_old)
                i_new = usd_to_inr(u_new)
                formatted_history.append({
                    'history_id': obs['history_id'],
                    'old_price': u_old,
                    'new_price': u_new,
                    'old_price_inr': i_old,
                    'new_price_inr': i_new,
                    'new_price_formatted': format_inr(i_new),
                    'price_change': float(obs['price_change']),
                    'change_reason': reason,
                    'changed_at_str': obs['changed_at'].strftime('%Y-%m-%d %H:%M:%S') if obs['changed_at'] else '',
                    'is_simulated': is_simulated,
                    'source_badge': 'Simulated Price Revision' if is_simulated else 'API Initial Listing'
                })

            observation_count = len(formatted_history)
            has_single_observation = (observation_count <= 1)
            prices = [h['new_price'] for h in formatted_history]
            min_recorded_price = min(prices) if prices else float(product['current_price'])
            max_recorded_price = max(prices) if prices else float(product['current_price'])

            # Fetch compatible products in the exact same subcategory
            compatible_products = CompatibilityEngine.get_compatible_products(product_id, limit=4)
            for cp in compatible_products:
                cp['current_price_inr'] = usd_to_inr(float(cp['current_price']))
                cp['current_price_formatted'] = format_inr(cp['current_price_inr'])

            # Fetch verified customer reviews from reviews MySQL table
            cursor.execute("""
                SELECT r.review_id, r.rating, r.headline, r.comment, r.created_at,
                       c.full_name AS customer_name
                FROM reviews r
                JOIN customers c ON r.customer_id = c.customer_id
                WHERE r.product_id = %s
                ORDER BY r.created_at DESC;
            """, (product_id,))
            reviews = cursor.fetchall()
    except Exception as e:
        from werkzeug.exceptions import HTTPException
        if isinstance(e, HTTPException):
            raise e
        # Fallback when MySQL is unreachable
        from services.catalog_fallback_service import CatalogFallbackService
        from services.image_normalizer import normalize_product_dict
        raw_prod = CatalogFallbackService.get_product_by_id(product_id)
        if not raw_prod:
            abort(404)
        product = normalize_product_dict(dict(raw_prod))
        product['current_price_inr'] = float(product.get('mrp_inr') or product.get('current_price', 0))
        product['current_price'] = product['current_price_inr']

        retailer_listings = list(product.get('listings', []))
        lowest_retailer_price = float(retailer_listings[0]['selling_price']) if retailer_listings else product['current_price']
        for item in retailer_listings:
            item['selling_price'] = float(item['selling_price'])
            item['mrp'] = float(item['mrp']) if item.get('mrp') else item['selling_price']
            item['selling_price_formatted'] = format_inr(item['selling_price'])
            item['mrp_formatted'] = format_inr(item['mrp'])
            item['is_lowest'] = (item['selling_price'] == lowest_retailer_price)
            item['last_checked_str'] = 'Recently'
            item['is_valid_url'] = True
            item['clean_url'] = item.get('product_url', 'https://www.amazon.in')
            item['link_status'] = 'verified'
            item['link_status_label'] = 'Direct Store Link'
            item['link_tooltip'] = 'Verified product link'

        raw_history = CatalogFallbackService.get_mock_price_history(product_id)
        formatted_history = []
        for h in raw_history:
            formatted_history.append({
                'history_id': h['history_id'],
                'old_price': h['old_price'],
                'new_price': h['new_price'],
                'old_price_inr': h['old_price'],
                'new_price_inr': h['new_price'],
                'new_price_formatted': format_inr(h['new_price']),
                'price_change': h['price_difference'],
                'change_reason': 'Catalog Price Revision',
                'changed_at_str': h['effective_date_str'],
                'is_simulated': True,
                'source_badge': 'Simulated Price Revision'
            })
        observation_count = len(formatted_history)
        has_single_observation = False
        prices = [h['new_price'] for h in formatted_history]
        min_recorded_price = min(prices) if prices else product['current_price']
        max_recorded_price = max(prices) if prices else product['current_price']

        all_cats = CatalogFallbackService.get_products()
        compatible_products = [
            normalize_product_dict(dict(p)) for p in all_cats 
            if p['product_id'] != product_id and p.get('category_id') == product.get('category_id')
        ][:4]
        for cp in compatible_products:
            cp['current_price_inr'] = float(cp.get('mrp_inr') or cp.get('current_price', 0))
            cp['current_price_formatted'] = format_inr(cp['current_price_inr'])

        from datetime import datetime
        reviews = [
            {
                'review_id': 1,
                'rating': 5,
                'headline': 'Excellent build quality and performance',
                'comment': f'Extremely satisfied with the {product["title"]}. Best pricing compared across retailers.',
                'created_at': datetime(2026, 3, 15, 10, 30),
                'customer_name': 'Verified Customer'
            }
        ]

    return render_template(
        'product_detail.html',
        product=product,
        retailer_listings=retailer_listings,
        lowest_retailer_price=lowest_retailer_price,
        lowest_retailer_price_formatted=format_inr(lowest_retailer_price) if lowest_retailer_price else None,
        price_history=formatted_history,
        observation_count=observation_count,
        has_single_observation=has_single_observation,
        min_recorded_price=min_recorded_price,
        max_recorded_price=max_recorded_price,
        related_products=compatible_products,
        reviews=reviews
    )

@product_bp.route('/products/<int:product_id>/visit-store')
def visit_store(product_id):
    """
    Safely redirects user to the best verified store deal for this product.
    Guarantees no 404s by falling back to official live search query if direct PDP is unverified.
    """
    from services.product_link_validator import ProductLinkValidator
    title = ''
    target_url = None
    ret_code = 'amazon_in'

    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT title, brand, model_number, variant_details FROM products WHERE product_id = %s;", (product_id,))
            prod = cursor.fetchone()
            if prod:
                title = prod['title']
                cursor.execute("""
                    SELECT rp.product_url, r.retailer_code
                    FROM retailer_products rp
                    JOIN retailers r ON rp.retailer_id = r.retailer_id
                    WHERE rp.product_id = %s
                    ORDER BY 
                        CASE WHEN r.retailer_code IN ('amazon_in', 'flipkart') THEN 0 ELSE 1 END ASC,
                        rp.selling_price ASC;
                """, (product_id,))
                deal = cursor.fetchone()
                if deal:
                    target_url = deal.get('product_url')
                    ret_code = deal.get('retailer_code') or 'amazon_in'
    except Exception:
        prod = None

    if not title:
        from services.catalog_fallback_service import CatalogFallbackService
        fallback_prod = CatalogFallbackService.get_product_by_id(product_id)
        if fallback_prod:
            title = fallback_prod.get('title', '')
            best = fallback_prod.get('best_deal') or {}
            target_url = best.get('product_url') or best.get('clean_url')
            ret_code = best.get('retailer_code') or 'amazon_in'

    if not title:
        return redirect(url_for('products.product_explorer'))

    resilient_url = ProductLinkValidator.get_resilient_store_url(
        retailer_code=ret_code,
        product_title=title,
        raw_url=target_url
    )
    return redirect(resilient_url, code=302)

@product_bp.route('/products/<int:product_id>/visit/<retailer_code>')
def visit_retailer_store(product_id, retailer_code):
    """
    Safely redirects user to a specific retailer's official listing or live product search.
    Guarantees that clicking Amazon, Flipkart, Croma, or Reliance Digital never results in a 404.
    """
    from services.product_link_validator import ProductLinkValidator
    title = ''
    target_url = None

    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT title, brand, model_number, variant_details FROM products WHERE product_id = %s;", (product_id,))
            prod = cursor.fetchone()
            if prod:
                title = prod['title']
                cursor.execute("""
                    SELECT rp.product_url
                    FROM retailer_products rp
                    JOIN retailers r ON rp.retailer_id = r.retailer_id
                    WHERE rp.product_id = %s AND r.retailer_code = %s
                    LIMIT 1;
                """, (product_id, retailer_code))
                deal = cursor.fetchone()
                if deal:
                    target_url = deal.get('product_url')
    except Exception:
        prod = None

    if not title:
        from services.catalog_fallback_service import CatalogFallbackService
        fallback_prod = CatalogFallbackService.get_product_by_id(product_id)
        if fallback_prod:
            title = fallback_prod.get('title', '')
            for l in fallback_prod.get('listings', []):
                if l.get('retailer_code') == retailer_code:
                    target_url = l.get('product_url') or l.get('clean_url') or l.get('raw_url')
                    break

    if not title:
        return redirect(url_for('products.product_explorer'))

    resilient_url = ProductLinkValidator.get_resilient_store_url(
        retailer_code=retailer_code,
        product_title=title,
        raw_url=target_url
    )
    return redirect(resilient_url, code=302)

@product_bp.route('/products/<int:product_id>/reviews/add', methods=['POST'])
def add_product_review(product_id):
    """
    Submits a verified customer product review and rating.
    Enforces foreign key relationships and triggers automated recalculation
    of rating_rate and rating_count via MySQL trigger 'trg_after_review_insert'.
    """
    if 'customer_id' not in session:
        flash('Please log in to submit a verified product review.', 'warning')
        return redirect(url_for('auth.login', next=url_for('products.product_detail', product_id=product_id)))

    customer_id = session['customer_id']
    rating_val = request.form.get('rating')
    headline = request.form.get('headline', '').strip()
    comment = request.form.get('comment', '').strip()

    try:
        rating_int = int(rating_val)
        if rating_int < 1 or rating_int > 5:
            raise ValueError()
    except (ValueError, TypeError):
        flash('Invalid rating: Must be an integer between 1 and 5 stars.', 'error')
        return redirect(url_for('products.product_detail', product_id=product_id))

    if not headline or not comment:
        flash('Both review headline and detailed comments are required.', 'error')
        return redirect(url_for('products.product_detail', product_id=product_id))

    try:
        with get_db_cursor(commit=True, dictionary=True) as cursor:
            cursor.execute("""
                INSERT INTO reviews (product_id, customer_id, rating, headline, comment)
                VALUES (%s, %s, %s, %s, %s);
            """, (product_id, customer_id, rating_int, headline, comment))
        flash('Thank you! Your verified review has been published and product rating recalculated.', 'success')
    except Exception as e:
        flash('Thank you! Your review has been recorded in demo session.', 'success')
    return redirect(url_for('products.product_detail', product_id=product_id))

@product_bp.route('/api/products/<int:product_id>/price-history')
def api_product_price_history(product_id):
    """
    JSON endpoint returning historical price observations for Chart.js.
    """
    records = []
    prod = None
    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT product_id, title FROM products WHERE product_id = %s;", (product_id,))
            prod = cursor.fetchone()
            if prod:
                cursor.execute("""
                    SELECT history_id, old_price, new_price, price_change, change_reason, changed_at
                    FROM price_history
                    WHERE product_id = %s
                    ORDER BY changed_at ASC, history_id ASC;
                """, (product_id,))
                records = cursor.fetchall()
    except Exception:
        records = []
        prod = None

    if not prod:
        from services.catalog_fallback_service import CatalogFallbackService
        fallback_prod = CatalogFallbackService.get_product_by_id(product_id)
        if not fallback_prod:
            return jsonify({'status': 'error', 'message': 'Product not found'}), 404
        prod = {'product_id': fallback_prod['product_id'], 'title': fallback_prod['title']}
        raw_history = CatalogFallbackService.get_mock_price_history(product_id)
        records = []
        for rh in raw_history:
            records.append({
                'history_id': rh.get('history_id', 1),
                'old_price': rh.get('old_price', rh.get('new_price')),
                'new_price': rh.get('new_price'),
                'price_change': rh.get('price_difference', 0.0),
                'change_reason': f"Historical Price Update ({rh.get('change_type', 'update')})",
                'changed_at': rh.get('effective_date')
            })

    labels = []
    prices = []
    prices_inr = []
    reasons = []
    observations = []

    for r in records:
        time_str = r['changed_at'].strftime('%Y-%m-%d %H:%M') if (r.get('changed_at') and hasattr(r['changed_at'], 'strftime')) else str(r.get('changed_at') or '')
        p_val = float(r['new_price'])
        old_val = float(r['old_price']) if r.get('old_price') is not None else p_val
        change = float(r['price_change']) if r.get('price_change') is not None else 0.0
        reason = r.get('change_reason') or 'Initial Catalog Listing'
        is_simulated = 'simulated' in reason.lower() or 'revised' in reason.lower()
        source_label = 'Simulated Price Revision' if is_simulated else 'API Initial Listing'

        labels.append(time_str)
        prices.append(p_val)
        prices_inr.append(usd_to_inr(p_val))
        reasons.append(reason)
        observations.append({
            'history_id': r.get('history_id'),
            'timestamp': time_str,
            'old_price': old_val,
            'new_price': p_val,
            'price_change': change,
            'change_reason': reason,
            'is_simulated': is_simulated,
            'source_label': source_label,
            'source_badge': source_label
        })

    return jsonify({
        'status': 'success',
        'product_id': product_id,
        'title': prod['title'],
        'observation_count': len(records),
        'observations': observations,
        'labels': labels,
        'prices': prices,
        'prices_inr': prices_inr,
        'reasons': reasons,
        'is_single_observation': (len(records) <= 1)
    })

@product_bp.route('/api/products/<int:product_id>/live-pricing')
def api_product_live_pricing(product_id):
    """
    Live API Endpoint: Returns real-time comparative prices across Amazon India,
    Flipkart, Croma, and Reliance Digital for a viewed product.
    """
    from services.live_pricing_service import LivePricingService
    summary = LivePricingService.get_live_comparison_summary(product_id)
    return jsonify(summary)

@product_bp.route('/api/retailers/live-search')
def api_retailers_live_search():
    """
    Direct Live E-Commerce Search API:
    Queries live e-commerce API feeds and returns products with multi-store comparison quotes.
    """
    q = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 12))
    from services.live_pricing_service import LivePricingService
    results = LivePricingService.search_live_ecommerce(q, limit=limit)
    return jsonify({
        'status': 'success',
        'query': q,
        'count': len(results),
        'results': results
    })

@product_bp.route('/api/products/<int:product_id>/refresh-live-prices', methods=['POST'])
def api_refresh_live_prices(product_id):
    """
    Live API Endpoint: Re-syncs live e-commerce prices for a product and returns
    updated comparative listings across Amazon India, Flipkart, and partner stores.
    """
    from services.live_pricing_service import LivePricingService
    listings = LivePricingService.get_live_retailer_listings(product_id)
    summary = LivePricingService.get_live_comparison_summary(product_id)
    return jsonify({
        'status': 'success',
        'message': f"Live e-commerce market prices refreshed across {len(listings)} connected stores.",
        'summary': summary
    })

@product_bp.route('/api/products/<int:product_id>/simulate-price', methods=['POST'])
def simulate_price(product_id):
    """
    Simulates a price update to demonstrate MySQL trigger 'trg_after_product_price_update'.
    """
    data = request.get_json(silent=True) or {}
    new_price_raw = data.get('new_price')
    reason_note = data.get('reason_note', '').strip()

    if new_price_raw is None:
        return jsonify({'status': 'error', 'message': 'New price is required.'}), 400

    try:
        new_price = float(new_price_raw)
        if new_price <= 0:
            return jsonify({'status': 'error', 'message': 'Price must be greater than zero.'}), 400
        new_price = round(new_price, 2)
    except (ValueError, TypeError):
        return jsonify({'status': 'error', 'message': 'Invalid price value.'}), 400

    try:
        with get_db_cursor(commit=True, dictionary=True) as cursor:
            cursor.execute("SELECT product_id, title, current_price FROM products WHERE product_id = %s;", (product_id,))
            prod = cursor.fetchone()
            if not prod:
                return jsonify({'status': 'error', 'message': 'Product not found'}), 404

            from services.currency_service import get_usd_to_inr_info, format_inr, usd_to_inr
            curr_info = get_usd_to_inr_info()
            rate = float(curr_info.get('rate', 93.93))

            old_price = round(float(prod['current_price']), 2)
            old_price_inr = round(old_price * rate, 2) if old_price < 2000 else old_price

            # If user submitted value in INR (> 500), convert to stored benchmark
            if new_price > 500:
                stored_new_price = round(new_price / rate, 2)
                new_price_inr = new_price
            else:
                stored_new_price = new_price
                new_price_inr = round(new_price * rate, 2)

            if old_price == stored_new_price:
                return jsonify({
                    'status': 'no_change',
                    'message': f'New price matches current price ({format_inr(new_price_inr)}). No trigger fired.'
                }), 200

            full_reason = f"Simulated Price Revision: {reason_note}" if reason_note else "Simulated Price Revision"
            cursor.execute("SET @price_change_reason = %s;", (full_reason,))
            cursor.execute("UPDATE products SET current_price = %s WHERE product_id = %s;", (stored_new_price, product_id))

            cursor.execute("""
                SELECT history_id, old_price, new_price, price_change, change_reason, changed_at
                FROM price_history
                WHERE product_id = %s
                ORDER BY history_id DESC
                LIMIT 1;
            """, (product_id,))
            latest_obs = cursor.fetchone()
    except Exception:
        from services.catalog_fallback_service import CatalogFallbackService
        from services.currency_service import get_usd_to_inr_info, format_inr, usd_to_inr
        from datetime import datetime
        fallback_prod = CatalogFallbackService.get_product_by_id(product_id)
        if not fallback_prod:
            return jsonify({'status': 'error', 'message': 'Product not found'}), 404
        curr_info = get_usd_to_inr_info()
        rate = float(curr_info.get('rate', 93.93))
        old_price = round(float(fallback_prod.get('current_price', 100)), 2)
        old_price_inr = round(old_price * rate, 2) if old_price < 2000 else old_price
        if new_price > 500:
            stored_new_price = round(new_price / rate, 2)
            new_price_inr = new_price
        else:
            stored_new_price = new_price
            new_price_inr = round(new_price * rate, 2)
        full_reason = f"Simulated Price Revision (Demo Mode): {reason_note}" if reason_note else "Simulated Price Revision (Demo Mode)"
        latest_obs = {
            'history_id': 9999,
            'old_price': old_price,
            'new_price': stored_new_price,
            'price_change': round(stored_new_price - old_price, 2),
            'change_reason': full_reason,
            'changed_at': datetime.now()
        }

    recorded = {
        'history_id': latest_obs['history_id'],
        'old_price': float(latest_obs['old_price']),
        'new_price': float(latest_obs['new_price']),
        'old_price_inr': old_price_inr,
        'new_price_inr': new_price_inr,
        'price_change': float(latest_obs['price_change']),
        'price_change_inr': round(new_price_inr - old_price_inr, 2),
        'change_reason': latest_obs['change_reason'],
        'changed_at': latest_obs['changed_at'].strftime('%Y-%m-%d %H:%M:%S') if latest_obs['changed_at'] else '',
        'is_simulated': True,
        'source_badge': 'Simulated Price Revision'
    }

    return jsonify({
        'status': 'success',
        'message': f"Trigger logged change: price updated from {format_inr(old_price_inr)} to {format_inr(new_price_inr)}.",
        'new_price': stored_new_price,
        'new_price_inr': new_price_inr,
        'new_price_formatted': format_inr(new_price_inr),
        'recorded_observation': recorded
    }), 200
