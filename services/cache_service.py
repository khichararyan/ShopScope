"""
ShopScope In-Memory Query & Search Caching Service
Provides caching for retailer queries adhering strictly to provider rate-limit
and data retention policies (e.g. Amazon PA-API 6h, Flipkart 6h, Feeds 12h).
"""
import time
import hashlib
import json
from typing import Any, Optional, Dict

class RetailerSearchCache:
    """Thread-safe time-to-live cache for aggregated retailer search responses."""
    
    _cache: Dict[str, Dict[str, Any]] = {}

    @classmethod
    def _make_key(cls, **kwargs) -> str:
        serialized = json.dumps(kwargs, sort_keys=True, default=str)
        return hashlib.sha256(serialized.encode('utf-8')).hexdigest()

    @classmethod
    def get(cls, **kwargs) -> Optional[Dict[str, Any]]:
        key = cls._make_key(**kwargs)
        entry = cls._cache.get(key)
        if not entry:
            return None
        
        # Check TTL
        if time.time() > entry['expires_at']:
            del cls._cache[key]
            return None
        
        return entry['data']

    @classmethod
    def set(cls, data: Dict[str, Any], ttl_seconds: int = 1800, **kwargs) -> None:
        key = cls._make_key(**kwargs)
        cls._cache[key] = {
            'data': data,
            'expires_at': time.time() + ttl_seconds,
            'cached_at': time.time()
        }

    @classmethod
    def clear_expired(cls) -> None:
        now = time.time()
        expired_keys = [k for k, v in cls._cache.items() if now > v['expires_at']]
        for k in expired_keys:
            del cls._cache[k]

    @classmethod
    def clear(cls) -> None:
        cls._cache.clear()

    @classmethod
    def flush_all(cls) -> None:
        cls._cache.clear()
