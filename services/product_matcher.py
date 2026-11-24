"""
ShopScope Product Matcher & Variant Disambiguation Engine
Accurately identifies identical or compatible products across multiple retailers
using deterministic GTIN/EAN barcodes, Brand + Model normalization,
and strict Variant Guard rules (preventing cross-variant confusion like 128GB vs 256GB).
"""
import re
import difflib

class ProductMatcher:
    """
    Evaluates product compatibility and cross-retailer listing equivalence.
    """

    VARIANT_STORAGE_REGEX = re.compile(r'\b(32\s?gb|64\s?gb|128\s?gb|256\s?gb|512\s?gb|1\s?tb|2\s?tb|4\s?tb)\b', re.IGNORECASE)
    VARIANT_RAM_REGEX = re.compile(r'\b(4\s?gb|8\s?gb|12\s?gb|16\s?gb|24\s?gb|32\s?gb)\s?ram\b', re.IGNORECASE)
    VARIANT_SIZE_REGEX = re.compile(r'\b(xs|small|medium|large|xl|xxl|xxxl|\d{2}\s?inch|\d{2}\.[\d]\s?inch)\b', re.IGNORECASE)

    @classmethod
    def extract_variants(cls, text):
        """
        Extracts key variant attributes (storage, RAM, size) from a product title or spec string.
        """
        if not text:
            return {'storage': None, 'ram': None, 'size': None}

        storage_match = cls.VARIANT_STORAGE_REGEX.search(text)
        ram_match = cls.VARIANT_RAM_REGEX.search(text)
        size_match = cls.VARIANT_SIZE_REGEX.search(text)

        return {
            'storage': storage_match.group(1).replace(' ', '').upper() if storage_match else None,
            'ram': ram_match.group(1).replace(' ', '').upper() if ram_match else None,
            'size': size_match.group(1).replace(' ', '').upper() if size_match else None
        }

    @classmethod
    def normalize_brand(cls, brand):
        """Standardizes brand names for reliable comparison."""
        if not brand:
            return ''
        b = brand.strip().lower()
        replacements = {
            'apple inc.': 'apple',
            'apple india': 'apple',
            'samsung electronics': 'samsung',
            'sony corporation': 'sony',
            'western digital': 'wd',
            'oneplus technology': 'oneplus',
            'hewlett packard': 'hp',
            'dell technologies': 'dell'
        }
        return replacements.get(b, b)

    @classmethod
    def match_listings(cls, listing_a, listing_b):
        """
        Determines whether two retailer product listings represent the exact same item.
        
        Returns:
            dict: {
                'is_match': bool,
                'tier': 'GTIN_EXACT' | 'MODEL_EXACT' | 'TITLE_SIMILARITY' | 'NONE',
                'confidence': float (0.0 to 1.0),
                'reason': str,
                'variant_conflict': bool
            }
        """
        # Tier 1: Deterministic GTIN / EAN Check
        gtin_a = str(listing_a.get('gtin_ean', '')).strip()
        gtin_b = str(listing_b.get('gtin_ean', '')).strip()
        if gtin_a and gtin_b and len(gtin_a) >= 8 and len(gtin_b) >= 8:
            if gtin_a == gtin_b:
                return {
                    'is_match': True,
                    'tier': 'GTIN_EXACT',
                    'confidence': 1.0,
                    'reason': f'Exact barcode match (GTIN: {gtin_a})',
                    'variant_conflict': False
                }
            else:
                return {
                    'is_match': False,
                    'tier': 'GTIN_MISMATCH',
                    'confidence': 0.0,
                    'reason': f'Different barcodes ({gtin_a} vs {gtin_b})',
                    'variant_conflict': True
                }

        # Check Variant Guard
        title_a = listing_a.get('title', '')
        title_b = listing_b.get('title', '')
        var_a = cls.extract_variants(f"{title_a} {listing_a.get('variant_details', '')}")
        var_b = cls.extract_variants(f"{title_b} {listing_b.get('variant_details', '')}")

        # If both specify storage and they differ -> strict rejection
        if var_a['storage'] and var_b['storage'] and var_a['storage'] != var_b['storage']:
            return {
                'is_match': False,
                'tier': 'VARIANT_CONFLICT',
                'confidence': 0.2,
                'reason': f"Storage capacity conflict: {var_a['storage']} vs {var_b['storage']}",
                'variant_conflict': True
            }

        # If both specify RAM and they differ -> strict rejection
        if var_a['ram'] and var_b['ram'] and var_a['ram'] != var_b['ram']:
            return {
                'is_match': False,
                'tier': 'VARIANT_CONFLICT',
                'confidence': 0.2,
                'reason': f"RAM configuration conflict: {var_a['ram']} vs {var_b['ram']}",
                'variant_conflict': True
            }

        # Tier 2: Brand + Model Code Matching
        brand_a = cls.normalize_brand(listing_a.get('brand', ''))
        brand_b = cls.normalize_brand(listing_b.get('brand', ''))
        model_a = str(listing_a.get('model_number', '')).strip().lower()
        model_b = str(listing_b.get('model_number', '')).strip().lower()

        if brand_a and brand_b and brand_a == brand_b:
            if model_a and model_b and model_a == model_b:
                return {
                    'is_match': True,
                    'tier': 'MODEL_EXACT',
                    'confidence': 0.95,
                    'reason': f"Exact brand ({brand_a.title()}) and model ({model_a.upper()}) match",
                    'variant_conflict': False
                }

        # Tier 3: Tokenized Similarity with Category Lock
        cat_a = listing_a.get('category_id') or listing_a.get('subcategory_id')
        cat_b = listing_b.get('category_id') or listing_b.get('subcategory_id')
        if cat_a and cat_b and cat_a != cat_b:
            return {
                'is_match': False,
                'tier': 'CATEGORY_MISMATCH',
                'confidence': 0.0,
                'reason': 'Products belong to different categories',
                'variant_conflict': False
            }

        # String similarity
        seq = difflib.SequenceMatcher(None, title_a.lower(), title_b.lower())
        sim_ratio = round(seq.ratio(), 3)

        if sim_ratio >= 0.88 and brand_a == brand_b:
            return {
                'is_match': True,
                'tier': 'TITLE_SIMILARITY',
                'confidence': sim_ratio,
                'reason': f'High-confidence title similarity ({int(sim_ratio*100)}%)',
                'variant_conflict': False
            }

        return {
            'is_match': False,
            'tier': 'INSUFFICIENT_SIMILARITY',
            'confidence': sim_ratio,
            'reason': 'Insufficient match confidence between listings',
            'variant_conflict': False
        }
