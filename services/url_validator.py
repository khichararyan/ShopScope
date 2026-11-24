"""
ShopScope Product URL Validation & Sanitization Service
Ensures all outbound retailer links point to genuine, product-specific URLs
on official retailer websites (Amazon India, Flipkart, Croma, Reliance Digital).
Rejects generic homepages, search landing pages, malformed schemes, empty links,
and known broken/mismatched links (such as Amazon Error 22 ASINs and Croma mismatched SKUs).
"""
import re
from typing import Optional
from urllib.parse import urlparse

GENERIC_HOMEPAGES = {
    'amazon.in',
    'www.amazon.in',
    'flipkart.com',
    'www.flipkart.com',
    'croma.com',
    'www.croma.com',
    'reliancedigital.in',
    'www.reliancedigital.in'
}

def is_valid_product_url(url: Optional[str], retailer_code: Optional[str] = None) -> bool:
    """
    Validates whether a URL is a well-formed, product-specific outbound link.
    Returns True for valid product URLs and False for bare homepages, search pages,
    known non-existent Amazon Error 22 ASINs, and malformed/mismatched Croma links.
    """
    if not url or not isinstance(url, str):
        return False
    
    trimmed = url.strip()
    if not trimmed or trimmed in ('#', '/') or not (trimmed.startswith('http://') or trimmed.startswith('https://')):
        return False

    try:
        parsed = urlparse(trimmed)
        if not parsed.netloc:
            return False
        
        host = parsed.netloc.lower()
        path = parsed.path.strip()

        # Reject bare homepages
        if host in GENERIC_HOMEPAGES and (not path or path == '/'):
            return False
        
        if not path or path == '/':
            return False

        # Reject search landing pages
        if any(tok in path.lower() for tok in ('/search', '/s/')):
            return False

        # If it is Amazon India, reject known Error 22 non-existent ASINs
        if 'amazon.in' in host:
            from services.product_link_validator import KNOWN_ERROR_22_ASINS
            asin_match = re.search(r'/(?:dp|gp/product)/([A-Z0-9]{10})', path, re.IGNORECASE)
            if asin_match and asin_match.group(1).upper() in KNOWN_ERROR_22_ASINS:
                return False

        # If it is Flipkart, reject known generic category redirect FSNs
        if 'flipkart.com' in host:
            from services.product_link_validator import KNOWN_GENERIC_CATEGORY_FSNS
            fsn_match = re.search(r'/p/(itm[a-zA-Z0-9]+)', path, re.IGNORECASE)
            if fsn_match and fsn_match.group(1).lower() in KNOWN_GENERIC_CATEGORY_FSNS:
                return False

        # If it is Croma, reject mismatched SKU 300768
        if 'croma.com' in host:
            if '300768' in path:
                return False

        return True
    except Exception:
        return False

def sanitize_product_url(url: Optional[str], retailer_code: Optional[str] = None) -> Optional[str]:
    """Returns the validated, stripped product URL, or None if invalid."""
    if is_valid_product_url(url, retailer_code):
        return url.strip()
    return None
