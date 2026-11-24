"""
ShopScope Retailer Connector Registry & Factory
Provides centralized access to official merchant connectors:
- Amazon India (Creators API & PA-API 5.0)
- Flipkart (Affiliate API)
- Croma (Partner Feed)
- Reliance Digital (Partner Feed)
"""
from typing import Dict, List, Optional
from services.retailers.base_connector import BaseRetailerConnector
from services.retailers.amazon_connector import AmazonCreatorsConnector
from services.retailers.flipkart_connector import FlipkartConnector
from services.retailers.croma_connector import CromaConnector
from services.retailers.reliance_connector import RelianceDigitalConnector

_CONNECTORS: Dict[str, BaseRetailerConnector] = {}

def reload_connectors():
    """Clears connector cache and reloads .env so updated credentials take effect immediately."""
    from dotenv import load_dotenv
    load_dotenv(override=True)
    _CONNECTORS.clear()

def get_connector(retailer_code: str) -> Optional[BaseRetailerConnector]:
    """Retrieves or instantiates the retailer connector for the given code."""
    code = retailer_code.lower()
    if code not in _CONNECTORS:
        if code == 'amazon_in':
            _CONNECTORS[code] = AmazonCreatorsConnector()
        elif code == 'flipkart':
            _CONNECTORS[code] = FlipkartConnector()
        elif code == 'croma':
            _CONNECTORS[code] = CromaConnector()
        elif code == 'reliance_digital':
            _CONNECTORS[code] = RelianceDigitalConnector()
    return _CONNECTORS.get(code)

def get_all_connectors() -> List[BaseRetailerConnector]:
    """Returns all registered retailer connectors."""
    codes = ['amazon_in', 'flipkart', 'croma', 'reliance_digital']
    return [get_connector(c) for c in codes if get_connector(c) is not None]

def search_across_all_retailers(query: str, selected_retailers: Optional[List[str]] = None, limit: int = 12) -> List[dict]:
    """
    Executes search across all selected retailer connectors and aggregates results.
    """
    all_results = []
    connectors = get_all_connectors()

    if selected_retailers:
        connectors = [c for c in connectors if c.get_retailer_code() in selected_retailers]

    for conn in connectors:
        try:
            items = conn.search_products(query, limit=limit)
            all_results.extend(items)
        except Exception as e:
            # Safe logging without leaking credentials
            print(f"[RETAILER] Error querying {conn.get_retailer_name()}: {e}")

    # Sort results by lowest selling price first
    all_results.sort(key=lambda x: x.get('selling_price', 9999999))
    return all_results
