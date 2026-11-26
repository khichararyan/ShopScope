"""
ShopScope Image & Product Data Normalization Service
Normalizes product image fields and data structures across diverse retailer feeds,
APIs, database records, and frontend views.
"""
import re
from typing import Dict, Any, Optional, List

CATEGORY_FALLBACK_MAP = {
    'smartphones': '/static/images/categories/smartphones.svg',
    'smartphone': '/static/images/categories/smartphones.svg',
    'phones': '/static/images/categories/smartphones.svg',
    'mobile': '/static/images/categories/smartphones.svg',
    'laptops': '/static/images/categories/laptops.svg',
    'laptop': '/static/images/categories/laptops.svg',
    'computers': '/static/images/categories/laptops.svg',
    'audio_headphones': '/static/images/categories/audio_headphones.svg',
    'headphones': '/static/images/categories/audio_headphones.svg',
    'audio': '/static/images/categories/audio_headphones.svg',
    'earbuds': '/static/images/categories/audio_headphones.svg',
    'monitors': '/static/images/categories/monitors.svg',
    'monitor': '/static/images/categories/monitors.svg',
    'displays': '/static/images/categories/monitors.svg',
    'storage': '/static/images/categories/storage.svg',
    'storage_drives': '/static/images/categories/storage.svg',
    'ssd': '/static/images/categories/storage.svg',
    'hard_drive': '/static/images/categories/storage.svg',
    'electronics': '/static/images/categories/electronics.svg',
    "men's clothing": '/static/images/categories/clothing.svg',
    "women's clothing": '/static/images/categories/clothing.svg',
    'clothing': '/static/images/categories/clothing.svg',
    'apparel': '/static/images/categories/clothing.svg',
    'jewelery': '/static/images/categories/jewelery.svg',
    'jewelry': '/static/images/categories/jewelery.svg'
}

DEFAULT_FALLBACK = '/static/images/placeholder.svg'

def get_category_fallback_image(category_slug: Optional[str] = None, subcategory_slug: Optional[str] = None) -> str:
    """
    Returns the appropriate category-specific SVG fallback image path.
    Never returns an empty string or non-existent path.
    """
    for key in (subcategory_slug, category_slug):
        if not key:
            continue
        cleaned = str(key).strip().lower().replace('-', '_').replace(' ', '_')
        if cleaned in CATEGORY_FALLBACK_MAP:
            return CATEGORY_FALLBACK_MAP[cleaned]
        for pattern, path in CATEGORY_FALLBACK_MAP.items():
            if pattern in cleaned:
                return path

    return DEFAULT_FALLBACK

def extract_raw_image_url(data: Any) -> Optional[str]:
    """
    Extracts image URL from various common schemas:
    - string URL
    - dict with 'image', 'image_url', 'thumbnail', 'images' (list or dict)
    """
    if isinstance(data, str):
        cleaned = data.strip()
        return cleaned if cleaned else None

    if not isinstance(data, dict):
        return None

    # Direct URL keys
    for k in ('image_url', 'image', 'thumbnail', 'img_url', 'img'):
        val = data.get(k)
        if isinstance(val, str) and val.strip():
            return val.strip()

    # Images collection key
    images_field = data.get('images')
    if isinstance(images_field, list) and len(images_field) > 0:
        first = images_field[0]
        if isinstance(first, str) and first.strip():
            return first.strip()
        if isinstance(first, dict):
            return extract_raw_image_url(first)

    if isinstance(images_field, dict):
        # Common resolution keys in API responses (Amazon, Flipkart, etc.)
        for res_key in ('large', '400x400', 'medium', '200x200', 'primary', 'small', 'url'):
            val = images_field.get(res_key)
            if isinstance(val, str) and val.strip():
                return val.strip()
            if isinstance(val, dict):
                inner_url = val.get('url')
                if isinstance(inner_url, str) and inner_url.strip():
                    return inner_url.strip()

    # Base info imageUrls (Flipkart)
    img_urls_field = data.get('imageUrls')
    if isinstance(img_urls_field, dict):
        for res_key in ('800x800', '400x400', '200x200', 'unknown'):
            val = img_urls_field.get(res_key)
            if isinstance(val, str) and val.strip():
                return val.strip()

    return None

def is_valid_image_url(url: Optional[str]) -> bool:
    """Validates URL structure for an image."""
    if not url or not isinstance(url, str):
        return False
    u = url.strip()
    if len(u) < 8:
        return False
    if any(p in u.lower() for p in ('your_', 'placeholder.png', 'placeholder.jpg', 'fake_image', 'example.com')):
        return False
    if u.startswith('/static/'):
        return True
    return bool(re.match(r'^https?://[^\s/$.?#].[^\s]*$', u, re.IGNORECASE))

def normalize_product_image_data(data: Any, category: Optional[str] = None, subcategory: Optional[str] = None) -> Dict[str, Any]:
    """
    Normalizes product image data into a robust dictionary:
    {
        'image_url': str (usable URL),
        'fallback_image': str (category SVG or local product photo fallback),
        'has_valid_image': bool (True if genuine image URL exists),
        'image_source_type': 'source_url' | 'fallback'
    }
    """
    import os
    pid = None
    if isinstance(data, dict):
        pid = data.get('product_id')

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    local_photo_fallback = None
    if pid and str(pid).isdigit():
        local_path = os.path.join(base_dir, 'static', 'images', 'products', f"{pid}.jpg")
        if os.path.exists(local_path):
            local_photo_fallback = f"/static/images/products/{pid}.jpg"

    # Secondary title keyword photo matcher
    if not local_photo_fallback and isinstance(data, dict):
        title = (data.get('title') or data.get('product_name') or '').lower()
        if 'macbook' in title:
            local_photo_fallback = '/static/images/products/9.jpg'
        elif 'sn850x' in title or 'wd_black' in title or 'western digital' in title:
            local_photo_fallback = '/static/images/products/14.jpg'
        elif 'iphone 15 pro max' in title:
            local_photo_fallback = '/static/images/products/1.jpg'
        elif 'iphone 14' in title:
            local_photo_fallback = '/static/images/products/2.jpg'
        elif 'iphone 15' in title:
            local_photo_fallback = '/static/images/products/1.jpg'
        elif 's24 ultra' in title:
            local_photo_fallback = '/static/images/products/3.jpg'
        elif 's23 fe' in title or 'galaxy s24' in title or 'galaxy s23' in title:
            local_photo_fallback = '/static/images/products/4.jpg'
        elif 'oneplus 12' in title:
            local_photo_fallback = '/static/images/products/5.jpg'
        elif 'pixel 8 pro' in title:
            local_photo_fallback = '/static/images/products/6.jpg'
        elif 'pixel 8' in title:
            local_photo_fallback = '/static/images/products/7.jpg'
        elif 'xiaomi 14' in title:
            local_photo_fallback = '/static/images/products/8.jpg'
        elif 'spectre' in title:
            local_photo_fallback = '/static/images/products/10.jpg'
        elif 'inspiron' in title or 'xps' in title or 'thinkpad' in title:
            local_photo_fallback = '/static/images/products/11.jpg'
        elif 'zenbook' in title:
            local_photo_fallback = '/static/images/products/12.jpg'
        elif 'swift go' in title:
            local_photo_fallback = '/static/images/products/13.jpg'
        elif 't7' in title:
            local_photo_fallback = '/static/images/products/15.jpg'
        elif 'p3 plus' in title or 'crucial' in title or 'sandisk' in title or 'elements' in title:
            local_photo_fallback = '/static/images/products/16.jpg'
        elif 'wh-1000xm' in title or 'sony' in title:
            local_photo_fallback = '/static/images/products/17.jpg'
        elif 'quietcomfort' in title or 'bose' in title:
            local_photo_fallback = '/static/images/products/18.jpg'
        elif 'airpods' in title:
            local_photo_fallback = '/static/images/products/19.jpg'
        elif 'momentum' in title or 'nirvana' in title or 'sennheiser' in title or 'boat' in title:
            local_photo_fallback = '/static/images/products/20.jpg'
        elif 'odyssey' in title:
            local_photo_fallback = '/static/images/products/21.jpg'
        elif 'nitro' in title or 'ultragear' in title:
            local_photo_fallback = '/static/images/products/22.jpg'
        elif 's2722qc' in title or 'monitor' in title or 'display' in title:
            local_photo_fallback = '/static/images/products/23.jpg'

    fallback = local_photo_fallback or get_category_fallback_image(category, subcategory)
    extracted = extract_raw_image_url(data)

    if extracted and is_valid_image_url(extracted) and not any(p in extracted.lower() for p in ('placeholder', 'fake_image')):
        return {
            'image_url': extracted,
            'fallback_image': fallback,
            'has_valid_image': True,
            'image_source_type': 'source_url'
        }

    # If no valid external URL, use local photo if available, otherwise category fallback
    active_img = local_photo_fallback or fallback
    return {
        'image_url': active_img,
        'fallback_image': fallback,
        'has_valid_image': bool(local_photo_fallback),
        'image_source_type': 'local_photo' if local_photo_fallback else 'fallback'
    }

def normalize_product_dict(raw: Dict[str, Any]) -> Dict[str, Any]:
    """
    Normalizes a product dictionary across all required ShopScope fields:
    - Product name (title / product_name / name)
    - Brand
    - Category & Subcategory
    - Price in INR (selling_price / current_price)
    - Original price / MRP (mrp / mrp_inr / original_price)
    - Product image URL (with aliases and category SVG fallback)
    - Retailer name & code
    - Product ID & SKU
    - Direct product page URL (validated)
    - Availability / Stock status
    - Rating rate & count
    - Last updated timestamp
    - Data source ('verified_api' | 'authorised_feed' | 'demo_sample')
    """
    from services.url_validator import is_valid_product_url
    from services.product_link_validator import ProductLinkValidator
    from services.currency_service import format_inr

    cat_slug = str(raw.get('category_slug') or raw.get('category') or '')
    subcat_slug = str(raw.get('subcategory_slug') or raw.get('subcategory') or '')

    img_norm = normalize_product_image_data(raw, cat_slug, subcat_slug)

    title = raw.get('title') or raw.get('product_name') or raw.get('name') or 'Product'
    brand = raw.get('brand') or 'Generic'
    model = raw.get('model_number') or raw.get('model') or ''
    variant = raw.get('variant_details') or raw.get('variant') or ''

    # Price handling
    sp = raw.get('selling_price')
    if sp is None:
        sp = raw.get('current_price', 0.0)
    try:
        sp_float = float(sp)
    except (ValueError, TypeError):
        sp_float = 0.0

    mrp = raw.get('mrp')
    if mrp is None:
        mrp = raw.get('mrp_inr', sp_float)
    try:
        mrp_float = float(mrp) if mrp is not None else sp_float
    except (ValueError, TypeError):
        mrp_float = sp_float

    disc = raw.get('discount_percent')
    if disc is None:
        disc = round(((mrp_float - sp_float) / mrp_float) * 100, 1) if mrp_float > sp_float > 0 else 0.0
    else:
        try:
            disc = float(disc)
        except (ValueError, TypeError):
            disc = 0.0

    # Stock status
    stock_status = raw.get('stock_status')
    if not stock_status:
        in_stock = raw.get('in_stock', True)
        stock_status = 'In Stock' if in_stock else 'Out of Stock'

    # URL validation using ProductLinkValidator
    from services.product_link_validator import ProductLinkValidator, RETAILER_NAMES
    raw_url = (raw.get('product_url') or raw.get('url') or '').strip()
    ret_code = raw.get('retailer_code')
    link_info = ProductLinkValidator.validate_link(raw_url, retailer_code=ret_code, product_title=title, variant_details=variant)
    valid_url = link_info.get('is_safe_to_visit', False)
    clean_url = link_info.get('clean_url', '') if valid_url else ''

    # If the primary URL is not valid or unavailable, inspect candidate retailer listings to promote an authentic working store link
    if not valid_url:
        candidate_listings = []
        best_deal = raw.get('best_deal')
        if best_deal and isinstance(best_deal, dict):
            candidate_listings.append(best_deal)
        if isinstance(raw.get('listings'), list):
            candidate_listings.extend(raw.get('listings'))
        if isinstance(raw.get('retailer_listings'), list):
            candidate_listings.extend(raw.get('retailer_listings'))

        for cand in candidate_listings:
            cand_code = cand.get('retailer_code')
            # If item already has a specific retailer assigned and it's a retailer listing, preserve that retailer
            if raw.get('retailer_product_id') and ret_code and ret_code != 'shopscope' and cand_code != ret_code:
                continue
            cand_url = (cand.get('product_url') or cand.get('clean_url') or cand.get('url') or '').strip()
            if cand_url:
                cand_info = ProductLinkValidator.validate_link(cand_url, retailer_code=cand_code, product_title=title, variant_details=variant)
                if cand_info.get('is_safe_to_visit'):
                    valid_url = True
                    clean_url = cand_info.get('clean_url', cand_url)
                    link_info = cand_info
                    if not ret_code or ret_code == 'shopscope' or not raw.get('retailer_product_id'):
                        ret_code = cand_code
                        raw['retailer_code'] = cand_code
                        raw['retailer_name'] = cand.get('retailer_name') or RETAILER_NAMES.get(cand_code, 'Retailer')
                    break

    # Data source
    ds = raw.get('data_source') or ('demo_sample' if raw.get('is_demo') else 'authorised_feed')
    if ds == 'verified_api':
        ds_badge = 'Live API'
    elif ds == 'authorised_feed':
        ds_badge = 'Authorised Feed'
    elif ds == 'demo_sample':
        ds_badge = 'Demo Feed'
    else:
        ds_badge = 'Verified Store'

    # Timestamp
    last_up = raw.get('last_checked_at') or raw.get('updated_at') or raw.get('last_updated')
    if hasattr(last_up, 'strftime'):
        last_up_str = last_up.strftime('%d %b %Y, %I:%M %p')
    elif isinstance(last_up, str) and last_up:
        last_up_str = last_up
    else:
        last_up_str = 'Recently'

    out = dict(raw)
    out.update({
        'product_id': raw.get('product_id'),
        'retailer_product_id': raw.get('retailer_product_id'),
        'retailer_sku': raw.get('retailer_sku') or str(raw.get('product_id') or ''),
        'retailer_code': raw.get('retailer_code') or 'shopscope',
        'retailer_name': raw.get('retailer_name') or 'ShopScope Store',
        'retailer_logo': raw.get('retailer_logo') or raw.get('logo_url'),
        'title': title,
        'product_name': title,
        'brand': brand,
        'model_number': model,
        'variant_details': variant,
        'category_name': raw.get('category_name') or 'Electronics',
        'category_slug': cat_slug or 'electronics',
        'subcategory_name': raw.get('subcategory_name') or 'General',
        'subcategory_slug': subcat_slug or '',
        'selling_price': sp_float,
        'selling_price_formatted': format_inr(sp_float),
        'current_price': sp_float,
        'current_price_formatted': format_inr(sp_float),
        'mrp': mrp_float,
        'mrp_formatted': format_inr(mrp_float),
        'mrp_inr': mrp_float,
        'discount_percent': disc,
        'stock_status': stock_status,
        'in_stock': bool(raw.get('in_stock', True)),
        'image_url': img_norm['image_url'],
        'image': img_norm['image_url'],
        'thumbnail': img_norm['image_url'],
        'fallback_image': img_norm['fallback_image'],
        'has_valid_image': img_norm['has_valid_image'],
        'image_source_type': img_norm['image_source_type'],
        'product_url': clean_url if valid_url else '',
        'is_valid_url': valid_url,
        'link_status': link_info.get('status', 'unavailable'),
        'link_status_label': link_info.get('status_label', 'Product link unavailable'),
        'link_tooltip': link_info.get('reason', 'Product link unavailable'),
        'rating_rate': float(raw.get('rating_rate', 0.0)) if raw.get('rating_rate') else 0.0,
        'rating_count': int(raw.get('rating_count', 0)) if raw.get('rating_count') else 0,
        'data_source': ds,
        'data_source_badge': ds_badge,
        'is_demo': bool(raw.get('is_demo', False)),
        'last_updated': last_up_str
    })
    return out

