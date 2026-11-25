from flask import Blueprint, render_template, request, jsonify
from database.db import get_db_cursor
from services.compatibility_engine import CompatibilityEngine
from services.currency_service import usd_to_inr, format_inr

compare_bp = Blueprint('compare', __name__)

def parse_product_ids(raw_ids):
    """Parses and sanitizes product ID list from request parameters."""
    product_ids = []
    if isinstance(raw_ids, str):
        parts = [p.strip() for p in raw_ids.split(',') if p.strip()]
        for p in parts:
            if p.isdigit():
                pid = int(p)
                if pid not in product_ids:
                    product_ids.append(pid)
    elif isinstance(raw_ids, list):
        for p in raw_ids:
            if str(p).isdigit():
                pid = int(p)
                if pid not in product_ids:
                    product_ids.append(pid)
    return product_ids[:4]  # Compare at most 4 products simultaneously

def fetch_comparison_data(product_ids):
    """
    Fetches product records, multi-retailer listings, and historical observations.
    Highlights the lowest-priced product and attaches retailer availability.
    """
    if not product_ids or len(product_ids) < 1:
        return [], None, {}

    placeholders = ', '.join(['%s'] * len(product_ids))
    query = f"""
        SELECT p.product_id, p.title, p.brand, p.model_number, p.variant_details,
               p.gtin_ean, p.description, p.current_price, p.mrp_inr,
               p.stock_quantity, p.image_url, p.rating_rate, p.rating_count, p.is_demo,
               c.category_id, c.name AS category_name, c.slug AS category_slug,
               s.subcategory_id, s.name AS subcategory_name, s.slug AS subcategory_slug
        FROM products p
        JOIN categories c ON p.category_id = c.category_id
        LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
        WHERE p.product_id IN ({placeholders})
        ORDER BY FIELD(p.product_id, {placeholders});
    """

    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute(query, product_ids + product_ids)
            products = cursor.fetchall()

            if not products:
                return [], None, {}

            # Fetch price history observations and multi-retailer listings for each product
            history_map = {}
            for p in products:
                pid = p['product_id']
                cursor.execute("""
                    SELECT history_id, product_id, old_price, new_price,
                           price_change, change_reason, changed_at
                    FROM price_history
                    WHERE product_id = %s
                    ORDER BY changed_at ASC, history_id ASC;
                """, (pid,))
                rows = cursor.fetchall()
                for r in rows:
                    r['old_price'] = float(r['old_price']) if r['old_price'] is not None else 0.0
                    r['new_price'] = float(r['new_price'])
                    r['price_change'] = float(r['price_change']) if r['price_change'] is not None else 0.0
                    r['changed_at_str'] = r['changed_at'].strftime('%Y-%m-%d %H:%M:%S') if r['changed_at'] else ''
                history_map[pid] = rows

                # Retailer listings for multi-store price table
                cursor.execute("""
                    SELECT rp.retailer_sku, rp.selling_price, rp.mrp, rp.discount_percent,
                           rp.stock_status, rp.product_url, rp.data_source,
                           r.retailer_code, r.name AS retailer_name, r.logo_url
                    FROM retailer_products rp
                    JOIN retailers r ON rp.retailer_id = r.retailer_id
                    WHERE rp.product_id = %s
                    ORDER BY rp.selling_price ASC;
                """, (pid,))
                ret_listings = cursor.fetchall()

                # Ensure all compared products have live multi-retailer comparative listings
                if not ret_listings:
                    from services.live_pricing_service import LivePricingService
                    ret_listings = LivePricingService.get_live_retailer_listings(pid)

                from services.product_link_validator import ProductLinkValidator
                for rl in ret_listings:
                    rl['selling_price'] = float(rl['selling_price'])
                    rl['selling_price_formatted'] = format_inr(rl['selling_price'])
                    rl['mrp'] = float(rl['mrp']) if rl['mrp'] else rl['selling_price']
                    rl['mrp_formatted'] = format_inr(rl['mrp'])
                    if not rl.get('link_status'):
                        val_res = ProductLinkValidator.validate_link(
                            rl.get('product_url'),
                            retailer_code=rl.get('retailer_code'),
                            product_title=p.get('title'),
                            variant_details=p.get('variant_details')
                        )
                        rl['is_valid_url'] = val_res.get('is_safe_to_visit', False)
                        rl['product_url'] = val_res.get('clean_url', '') if rl['is_valid_url'] else ''
                        rl['link_status'] = val_res.get('status', 'unavailable')
                        rl['link_status_label'] = val_res.get('status_label', 'Product link unavailable')
                        rl['link_tooltip'] = val_res.get('reason', 'Product link unavailable')
                p['retailer_listings'] = ret_listings
                p['lowest_retailer_price'] = ret_listings[0]['selling_price'] if ret_listings else None
    except Exception:
        from services.catalog_fallback_service import CatalogFallbackService
        products = []
        for pid in product_ids:
            p = CatalogFallbackService.get_product_by_id(pid)
            if p:
                products.append(dict(p))
        if not products:
            return [], None, {}
        history_map = {}
        for p in products:
            pid = p['product_id']
            p['retailer_listings'] = list(p.get('listings', []))
            p['lowest_retailer_price'] = p['retailer_listings'][0]['selling_price'] if p['retailer_listings'] else p['current_price']
            raw_hist = CatalogFallbackService.get_mock_price_history(pid)
            history_map[pid] = [
                {
                    'history_id': h['history_id'],
                    'product_id': pid,
                    'old_price': h['old_price'],
                    'new_price': h['new_price'],
                    'price_change': h['price_difference'],
                    'change_reason': 'Catalog Price Revision',
                    'changed_at_str': h['effective_date_str']
                }
                for h in raw_hist
            ]

    # Find lowest-priced product among compared
    min_price = min(float(p['current_price']) for p in products)
    lowest_product_id = next(p['product_id'] for p in products if float(p['current_price']) == min_price)

    from services.image_normalizer import normalize_product_dict
    normalized_products = []
    for p in products:
        norm = normalize_product_dict(p)
        norm['current_price'] = float(p['current_price'])
        norm['current_price_usd'] = p['current_price']
        norm['current_price_inr'] = usd_to_inr(p['current_price'])
        norm['current_price_formatted'] = format_inr(norm['current_price_inr'])
        norm['rating_rate'] = float(p['rating_rate']) if p['rating_rate'] else 0.0
        norm['is_lowest'] = (p['product_id'] == lowest_product_id)
        norm['retailer_listings'] = p.get('retailer_listings', [])
        norm['lowest_retailer_price'] = p.get('lowest_retailer_price')
        normalized_products.append(norm)

    return normalized_products, lowest_product_id, history_map

@compare_bp.route('/compare')
def compare_page():
    """
    Renders the Side-by-Side Product Comparison page with strict category/subcategory validation.
    Provides two views:
      1. Multi-Store Retailer Price Comparison (same product / model across stores)
      2. Head-to-Head Subcategory Spec Comparison (within identical subcategory)
    """
    raw_ids = request.args.get('ids', '')
    product_ids = parse_product_ids(raw_ids)

    if not product_ids:
        raw_list = request.args.getlist('id')
        product_ids = parse_product_ids(raw_list)

    # Validate compatibility using CompatibilityEngine
    validation = CompatibilityEngine.validate_comparison(product_ids)
    is_compatible = validation.get('is_compatible', True)
    compatibility_error = validation.get('error')
    suggestions = validation.get('suggestions', [])
    comparison_mode = validation.get('mode', 'category_compatible')

    # Fetch all catalog products for dropdown selector (grouped by subcategory)
    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT p.product_id, p.title, p.brand, p.model_number, p.current_price,
                       c.name AS category_name, s.name AS subcategory_name
                FROM products p
                JOIN categories c ON p.category_id = c.category_id
                LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
                ORDER BY c.name, s.name, p.title;
            """)
            catalog_products = cursor.fetchall()
    except Exception:
        from services.catalog_fallback_service import CatalogFallbackService
        catalog_products = CatalogFallbackService.get_products()

    products, lowest_id, history_map = fetch_comparison_data(product_ids)
    from services.image_normalizer import normalize_product_dict
    normalized_suggestions = [normalize_product_dict(s) for s in suggestions]

    return render_template(
        'compare.html',
        products=products,
        lowest_product_id=lowest_id,
        history_map=history_map,
        product_ids=product_ids,
        catalog_products=catalog_products,
        is_compatible=is_compatible,
        compatibility_error=compatibility_error,
        suggestions=normalized_suggestions,
        comparison_mode=comparison_mode
    )

@compare_bp.route('/api/compare')
def api_compare():
    """
    Returns JSON representation of compared products, compatibility status, and price history.
    """
    raw_ids = request.args.get('ids', '')
    product_ids = parse_product_ids(raw_ids)
    if not product_ids:
        raw_list = request.args.getlist('id')
        product_ids = parse_product_ids(raw_list)

    # Validate compatibility
    validation = CompatibilityEngine.validate_comparison(product_ids)

    # If strict query flag is passed and products are incompatible, return 400
    is_strict = request.args.get('strict') == '1'
    if is_strict and not validation['is_compatible']:
        return jsonify({
            'status': 'error',
            'is_compatible': False,
            'message': validation['error'],
            'suggestions': validation['suggestions']
        }), 400

    products, lowest_id, history_map = fetch_comparison_data(product_ids)

    return jsonify({
        'status': 'success',
        'is_compatible': validation.get('is_compatible', True),
        'compatibility_mode': validation.get('mode', 'category_compatible'),
        'compatibility_error': validation.get('error'),
        'suggestions': validation.get('suggestions', []),
        'count': len(products),
        'lowest_product_id': lowest_id,
        'products': products,
        'history_map': history_map
    })

@compare_bp.route('/api/compare/validate')
def api_validate_compare():
    """
    Endpoint specifically to check comparison compatibility for frontend pre-flight checks.
    """
    raw_ids = request.args.get('ids', '')
    product_ids = parse_product_ids(raw_ids)
    if not product_ids:
        raw_list = request.args.getlist('id')
        product_ids = parse_product_ids(raw_list)

    validation = CompatibilityEngine.validate_comparison(product_ids)
    status_code = 200 if validation['is_compatible'] else 400
    return jsonify({
        'status': 'success' if validation['is_compatible'] else 'incompatible',
        'is_compatible': validation['is_compatible'],
        'mode': validation.get('mode'),
        'category_name': validation.get('category_name'),
        'subcategory_name': validation.get('subcategory_name'),
        'error': validation.get('error'),
        'suggestions': validation.get('suggestions', [])
    }), status_code

@compare_bp.route('/api/compare/live-pricing')
def api_compare_live_pricing():
    """
    Live API endpoint: Returns real-time multi-retailer comparative pricing
    for multiple products simultaneously across Amazon India, Flipkart, and partner stores.
    """
    from datetime import datetime
    raw_ids = request.args.get('ids', '')
    product_ids = parse_product_ids(raw_ids)
    if not product_ids:
        raw_list = request.args.getlist('id')
        product_ids = parse_product_ids(raw_list)

    if not product_ids:
        return jsonify({'status': 'error', 'message': 'No product IDs provided'}), 400

    from services.live_pricing_service import LivePricingService
    comparison_data = {}
    for pid in product_ids:
        comparison_data[pid] = LivePricingService.get_live_comparison_summary(pid)

    return jsonify({
        'status': 'success',
        'product_count': len(product_ids),
        'comparison': comparison_data,
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })
