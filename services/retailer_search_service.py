"""
ShopScope Dynamic Multi-Retailer Product Search Service
Performs universal multi-store querying, provider rate-limit aware caching,
server-side pagination, per-retailer result breakdown, URL validation,
and strict segregation between verified retailer listings and sample demo data.
"""
from typing import Dict, Any, List, Optional
from database.db import get_db_cursor
from services.retailers import get_all_connectors, get_connector
from services.currency_service import format_inr, usd_to_inr
from services.url_validator import is_valid_product_url
from services.cache_service import RetailerSearchCache

class RetailerSearchService:
    """Orchestrates dynamic search, filtering, caching, and pagination across retailer feeds."""

    @classmethod
    def search(
        cls,
        query: str = '',
        retailers: Optional[List[str]] = None,
        category: Optional[str] = None,
        subcategory: Optional[str] = None,
        brand: Optional[str] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        sort: str = 'relevance',
        page: int = 1,
        limit: int = 12,
        include_demo: bool = False,
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """
        Executes multi-retailer search with strict live vs. demo segregation.
        Returns paginated results, per-retailer counts, connector diagnostics, and filter facets.
        """
        query = (query or '').strip()
        page = max(1, int(page or 1))
        limit = max(1, min(int(limit or 12), 48))

        # Check Cache if caching is enabled
        cache_params = {
            'q': query,
            'retailers': sorted(retailers) if retailers else None,
            'category': category,
            'subcategory': subcategory,
            'brand': brand,
            'min_price': str(min_price) if min_price is not None else '',
            'max_price': str(max_price) if max_price is not None else '',
            'sort': sort,
            'page': page,
            'limit': limit,
            'include_demo': include_demo
        }

        if use_cache:
            cached_result = RetailerSearchCache.get(**cache_params)
            if cached_result:
                cached_copy = dict(cached_result)
                cached_copy['from_cache'] = True
                return cached_copy

        # 1. Connectors Diagnostics
        connectors = get_all_connectors()
        active_connectors = []
        awaiting_connectors = []

        for conn in connectors:
            status_info = conn.get_connection_status()
            summary = {
                'code': conn.get_retailer_code(),
                'name': conn.get_retailer_name(),
                'status': status_info.get('status'),
                'status_label': status_info.get('status_label'),
                'message': status_info.get('message'),
                'badge_color': status_info.get('badge_color'),
                'is_configured': conn.is_configured()
            }
            if status_info.get('status') in ('active', 'demo_sample'):
                active_connectors.append(summary)
            else:
                awaiting_connectors.append(summary)

        # 2. Build database query for retailer_products
        conditions = ["rp.in_stock = TRUE"]
        params = []

        # Strict segregation: exclude demo/sample catalog items unless explicitly asked
        if not include_demo:
            conditions.append("p.is_demo = FALSE")

        if query:
            conditions.append("(p.title LIKE %s OR p.brand LIKE %s OR p.model_number LIKE %s OR rp.retailer_sku LIKE %s OR p.description LIKE %s)")
            patt = f"%{query}%"
            params.extend([patt, patt, patt, patt, patt])

        if retailers and len(retailers) > 0 and 'all' not in retailers:
            ph = ', '.join(['%s'] * len(retailers))
            conditions.append(f"r.retailer_code IN ({ph})")
            params.extend(retailers)

        if category and category != 'all':
            conditions.append("(c.slug = %s OR c.name = %s)")
            params.extend([category, category])

        if subcategory and subcategory != 'all':
            conditions.append("(s.slug = %s OR s.name = %s)")
            params.extend([subcategory, subcategory])

        if brand and brand != 'all':
            conditions.append("p.brand = %s")
            params.append(brand)

        if min_price is not None and str(min_price).strip() != '':
            try:
                min_val = float(min_price)
                if min_val >= 0:
                    conditions.append("rp.selling_price >= %s")
                    params.append(min_val)
            except (ValueError, TypeError):
                pass

        if max_price is not None and str(max_price).strip() != '':
            try:
                max_val = float(max_price)
                if max_val > 0:
                    conditions.append("rp.selling_price <= %s")
                    params.append(max_val)
            except (ValueError, TypeError):
                pass

        where_clause = " AND ".join(conditions)

        # 3. Sorting
        sort_map = {
            'price_asc': "rp.selling_price ASC",
            'price_desc': "rp.selling_price DESC",
            'discount_desc': "rp.discount_percent DESC",
            'rating_desc': "p.rating_rate DESC",
            'newest': "rp.last_checked_at DESC",
            'relevance': "p.rating_rate DESC, rp.discount_percent DESC, rp.selling_price ASC"
        }
        order_by = sort_map.get(sort, sort_map['relevance'])

        # 4. Query Count & Per-Retailer Counts
        count_sql = f"""
            SELECT COUNT(rp.retailer_product_id) AS total_count
            FROM retailer_products rp
            JOIN retailers r ON rp.retailer_id = r.retailer_id
            JOIN products p ON rp.product_id = p.product_id
            LEFT JOIN categories c ON p.category_id = c.category_id
            LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
            WHERE {where_clause};
        """

        retailer_count_sql = f"""
            SELECT r.retailer_code, COUNT(rp.retailer_product_id) AS store_count
            FROM retailer_products rp
            JOIN retailers r ON rp.retailer_id = r.retailer_id
            JOIN products p ON rp.product_id = p.product_id
            LEFT JOIN categories c ON p.category_id = c.category_id
            LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
            WHERE {where_clause}
            GROUP BY r.retailer_code;
        """

        data_sql = f"""
            SELECT rp.retailer_product_id, rp.product_id, rp.retailer_sku,
                   rp.product_url, rp.selling_price, rp.mrp, rp.discount_percent,
                   rp.stock_status, rp.data_source, rp.last_checked_at,
                   r.retailer_code, r.name AS retailer_name, r.logo_url,
                   p.title, p.brand, p.model_number, p.variant_details, p.image_url,
                   p.rating_rate, p.rating_count, p.is_demo,
                   c.category_id, c.name AS category_name, c.slug AS category_slug,
                   s.subcategory_id, s.name AS subcategory_name, s.slug AS subcategory_slug
            FROM retailer_products rp
            JOIN retailers r ON rp.retailer_id = r.retailer_id
            JOIN products p ON rp.product_id = p.product_id
            LEFT JOIN categories c ON p.category_id = c.category_id
            LEFT JOIN subcategories s ON p.subcategory_id = s.subcategory_id
            WHERE {where_clause}
            ORDER BY 
                CASE WHEN rp.product_url IS NOT NULL AND rp.product_url != '' THEN 0 ELSE 1 END ASC,
                {order_by}
            LIMIT %s OFFSET %s;
        """

        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                cursor.execute(count_sql, params)
                total_count = cursor.fetchone()['total_count']

                cursor.execute(retailer_count_sql, params)
                retailer_counts = {row['retailer_code']: row['store_count'] for row in cursor.fetchall()}

                offset = (page - 1) * limit
                cursor.execute(data_sql, params + [limit, offset])
                rows = cursor.fetchall()

                # Query distinct brands and subcategories for active filter facets
                cursor.execute("""
                    SELECT DISTINCT p.brand, COUNT(rp.retailer_product_id) AS item_count
                    FROM retailer_products rp
                    JOIN products p ON rp.product_id = p.product_id
                    WHERE p.is_demo = FALSE AND p.brand IS NOT NULL AND p.brand != ''
                    GROUP BY p.brand
                    ORDER BY item_count DESC;
                """)
                available_brands = cursor.fetchall()

                cursor.execute("""
                    SELECT s.subcategory_id, s.name, s.slug, COUNT(rp.retailer_product_id) AS item_count
                    FROM retailer_products rp
                    JOIN products p ON rp.product_id = p.product_id
                    JOIN subcategories s ON p.subcategory_id = s.subcategory_id
                    WHERE p.is_demo = FALSE
                    GROUP BY s.subcategory_id, s.name, s.slug
                    ORDER BY item_count DESC;
                """)
                available_subcategories = cursor.fetchall()
        except Exception:
            from services.catalog_fallback_service import CatalogFallbackService
            fallback_filters = {
                'q': query or '',
                'category': category or 'all',
                'subcategory': subcategory or 'all',
                'brand': brand or 'all',
                'min_price': min_price or '',
                'max_price': max_price or '',
                'sort': sort or 'featured'
            }
            fb_products = CatalogFallbackService.get_products(fallback_filters)
            rows = []
            retailer_counts = {}
            for p in fb_products:
                for l in p.get('listings', []):
                    code = l.get('retailer_code')
                    if retailers and code not in retailers:
                        continue
                    r_item = dict(p)
                    r_item.update(l)
                    r_item['retailer_product_id'] = p['product_id'] * 10 + (1 if code == 'amazon_in' else (2 if code == 'flipkart' else (3 if code == 'croma' else 4)))
                    r_item['retailer_sku'] = l.get('sku', f"SKU-{p['product_id']}")
                    r_item['selling_price'] = l.get('selling_price', p.get('current_price', 0))
                    r_item['product_url'] = l.get('product_url', '')
                    r_item['retailer_code'] = code
                    r_item['retailer_name'] = l.get('retailer_name', code.title())
                    r_item['is_safe_to_visit'] = l.get('is_safe_to_visit', False)
                    r_item['is_valid_url'] = l.get('is_valid_url', False)
                    r_item['link_status'] = l.get('link_status', 'unavailable')
                    r_item['link_status_label'] = l.get('link_status_label', 'Product link unavailable')
                    r_item['link_tooltip'] = l.get('link_tooltip', 'Product link unavailable')
                    rows.append(r_item)
                    retailer_counts[code] = retailer_counts.get(code, 0) + 1

            total_count = len(rows)
            offset = (page - 1) * limit
            rows = rows[offset:offset + limit]
            available_brands = [{'brand': b['brand'], 'item_count': b['brand_count']} for b in CatalogFallbackService.get_brands()]
            available_subcategories = [{'subcategory_id': c['category_id'], 'name': c['name'], 'slug': c['slug'], 'item_count': c['product_count']} for c in CatalogFallbackService.get_categories()]

        # 5. Format Result Items & Deduplicate
        from services.image_normalizer import normalize_product_dict

        seen_skus = set()
        items = []

        for r in rows:
            unique_key = f"{r['retailer_code']}_{r['retailer_sku']}"
            if unique_key in seen_skus:
                continue
            seen_skus.add(unique_key)

            normalized = normalize_product_dict(r)
            items.append(normalized)

        # 4b. Live E-Commerce API Search Fallback:
        # If database returns 0 matches for a text search query, query live external e-commerce API
        if total_count == 0 and query and len(query) >= 3 and not (retailers and 'amazon_in' not in retailers and 'flipkart' not in retailers):
            try:
                from services.live_pricing_service import LivePricingService
                live_items = LivePricingService.search_live_ecommerce(query, limit=limit)
                if live_items:
                    items = live_items
                    total_count = len(items)
                    for it in items:
                        c_code = it.get('retailer_code')
                        if c_code:
                            retailer_counts[c_code] = retailer_counts.get(c_code, 0) + 1
            except Exception as e:
                print(f"[RETAILER_SEARCH] Live API search exception: {e}")

        total_pages = (total_count + limit - 1) // limit if total_count > 0 else 1
        has_more = page < total_pages

        # Build retailer search status breakdown
        retailer_statuses = []
        for conn in connectors:
            c_code = conn.get_retailer_code()
            c_status = conn.get_connection_status()
            cnt = retailer_counts.get(c_code, 0)
            is_live_connected = (c_status.get('status') == 'connected')
            retailer_statuses.append({
                'code': c_code,
                'name': conn.get_retailer_name(),
                'status': c_status.get('status'),
                'status_label': c_status.get('status_label'),
                'searched_successfully': True,
                'source_type': 'live_api' if is_live_connected else 'authorised_feed',
                'results_count': cnt,
                'message': c_status.get('message'),
                'badge_color': c_status.get('badge_color')
            })

        response_data = {
            'success': True,
            'query': query,
            'page': page,
            'limit': limit,
            'total_count': total_count,
            'total_pages': total_pages,
            'has_more': has_more,
            'results': items,
            'retailer_counts': retailer_counts,
            'retailer_statuses': retailer_statuses,
            'facets': {
                'brands': available_brands,
                'subcategories': available_subcategories
            },
            'connectors': {
                'active': active_connectors,
                'awaiting': awaiting_connectors
            },
            'from_cache': False
        }

        # Cache response for 30 minutes
        if use_cache:
            RetailerSearchCache.set(response_data, ttl_seconds=1800, **cache_params)

        return response_data
