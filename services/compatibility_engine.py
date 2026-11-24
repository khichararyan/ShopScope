"""
ShopScope Compatibility Engine
Enforces strict category and subcategory boundaries for product comparisons.
Prevents comparing items from different categories or incompatible subcategories
(e.g., smartphones vs laptops, apparel vs storage drives).
"""
from database.db import get_db_cursor

class CompatibilityEngine:
    """
    Validates product compatibility for side-by-side comparisons
    and suggests compatible alternatives within the same subcategory.
    """

    @classmethod
    def validate_comparison(cls, product_ids):
        """
        Validates whether a given list of product IDs can be compared.
        
        Returns:
            dict: {
                'is_compatible': bool,
                'mode': 'multi_store' | 'category_compatible' | 'single',
                'category_id': int,
                'category_name': str,
                'subcategory_id': int,
                'subcategory_name': str,
                'products': list,
                'error': str or None,
                'suggestions': list
            }
        """
        if not product_ids:
            return {
                'is_compatible': True,
                'mode': 'empty',
                'products': [],
                'error': None,
                'suggestions': []
            }

        placeholders = ', '.join(['%s'] * len(product_ids))
        query = f"""
            SELECT p.product_id, p.title, p.brand, p.model_number, p.variant_details,
                   p.gtin_ean, p.current_price, p.mrp_inr, p.image_url, p.rating_rate,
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
        except Exception:
            from services.catalog_fallback_service import CatalogFallbackService
            products = [CatalogFallbackService.get_product_by_id(pid) for pid in product_ids]
            products = [dict(p) for p in products if p]

        if not products:
            return {
                'is_compatible': False,
                'mode': 'error',
                'products': [],
                'error': 'None of the requested products were found in the catalog.',
                'suggestions': []
            }

        if len(products) == 1:
            p = products[0]
            suggestions = cls.get_compatible_products(p['product_id'], limit=4)
            return {
                'is_compatible': True,
                'mode': 'single',
                'category_id': p['category_id'],
                'category_name': p['category_name'],
                'subcategory_id': p['subcategory_id'],
                'subcategory_name': p['subcategory_name'] or p['category_name'],
                'products': products,
                'error': None,
                'suggestions': suggestions
            }

        # 1. Main Category Validation (Rule 1)
        first_cat_id = products[0]['category_id']
        first_cat_name = products[0]['category_name']
        for p in products[1:]:
            if p['category_id'] != first_cat_id:
                return {
                    'is_compatible': False,
                    'mode': 'incompatible_category',
                    'products': products,
                    'error': (
                        f"Incompatible Categories: Cannot compare '{products[0]['title']}' "
                        f"({first_cat_name}) with '{p['title']}' ({p['category_name']}). "
                        "Products must belong to the exact same category and subcategory."
                    ),
                    'suggestions': cls.get_compatible_products(products[0]['product_id'], limit=4)
                }

        # 2. Subcategory Validation (Rule 2)
        # Tech subcategories (Electronics) must strictly match:
        # Smartphones only with smartphones, Laptops only with laptops, Headphones only with headphones
        is_electronics = (products[0].get('category_slug') == 'electronics' or first_cat_id == 2)
        first_sub_id = products[0]['subcategory_id']
        first_sub_name = products[0]['subcategory_name'] or first_cat_name

        for p in products[1:]:
            p_sub_name = p['subcategory_name'] or p['category_name']
            if is_electronics and p['subcategory_id'] != first_sub_id:
                return {
                    'is_compatible': False,
                    'mode': 'incompatible_subcategory',
                    'products': products,
                    'error': (
                        f"Incompatible Subcategories: {first_sub_name} cannot be compared with {p_sub_name}. "
                        f"'{products[0]['title']}' and '{p['title']}' serve different use cases. "
                        f"Smartphones must be compared with smartphones, laptops with laptops, and headphones with headphones."
                    ),
                    'suggestions': cls.get_compatible_products(products[0]['product_id'], limit=4)
                }

        # 3. Determine Mode (Exact Model Multi-Store vs In-Category Head-to-Head)
        # If all items share exact model_number (or same product_id), it's multi-store comparison
        models = [p['model_number'] for p in products if p['model_number']]
        if len(models) == len(products) and len(set(models)) == 1:
            mode = 'multi_store'
        else:
            mode = 'category_compatible'

        return {
            'is_compatible': True,
            'mode': mode,
            'category_id': first_cat_id,
            'category_name': first_cat_name,
            'subcategory_id': first_sub_id,
            'subcategory_name': first_sub_name,
            'products': products,
            'error': None,
            'suggestions': []
        }

    @classmethod
    def get_compatible_products(cls, product_id, limit=6):
        """
        Retrieves other products in the catalog that belong to the exact same subcategory
        and are therefore guaranteed to be compatible for comparison.
        """
        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                # First get subcategory of given product
                cursor.execute("SELECT subcategory_id, category_id FROM products WHERE product_id = %s;", (product_id,))
                prod = cursor.fetchone()
                if not prod:
                    return []

                sub_id = prod['subcategory_id']
                cat_id = prod['category_id']

                if sub_id:
                    cursor.execute("""
                        SELECT p.product_id, p.title, p.brand, p.model_number, p.current_price,
                               p.mrp_inr, p.image_url, p.rating_rate, s.name AS subcategory_name
                        FROM products p
                        JOIN subcategories s ON p.subcategory_id = s.subcategory_id
                        WHERE p.subcategory_id = %s AND p.product_id != %s
                        ORDER BY p.rating_rate DESC
                        LIMIT %s;
                    """, (sub_id, product_id, limit))
                else:
                    cursor.execute("""
                        SELECT p.product_id, p.title, p.brand, p.model_number, p.current_price,
                               p.mrp_inr, p.image_url, p.rating_rate, c.name AS subcategory_name
                        FROM products p
                        JOIN categories c ON p.category_id = c.category_id
                        WHERE p.category_id = %s AND p.product_id != %s
                        ORDER BY p.rating_rate DESC
                        LIMIT %s;
                    """, (cat_id, product_id, limit))

                from services.image_normalizer import normalize_product_dict
                rows = cursor.fetchall()
                return [normalize_product_dict(r) for r in rows]
        except Exception:
            from services.catalog_fallback_service import CatalogFallbackService
            from services.image_normalizer import normalize_product_dict
            prod = CatalogFallbackService.get_product_by_id(product_id)
            if not prod:
                return []
            cat_id = prod.get('category_id')
            all_prods = CatalogFallbackService.get_products()
            compatible = [
                normalize_product_dict(dict(p)) for p in all_prods
                if p['product_id'] != product_id and p.get('category_id') == cat_id
            ][:limit]
            return compatible
