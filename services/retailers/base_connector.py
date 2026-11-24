"""
ShopScope Base Retailer Connector
Defines the standard abstract contract for all e-commerce retailer integrations.
"""
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from datetime import datetime

class BaseRetailerConnector(ABC):
    """
    Abstract Base Class for e-commerce retailer integrations.
    Guarantees consistent data structures across Amazon, Flipkart, Croma,
    Reliance Digital, and verified partner feeds.
    """

    @abstractmethod
    def get_retailer_code(self) -> str:
        """Returns unique retailer identifier (e.g. 'amazon_in')."""
        pass

    @abstractmethod
    def get_retailer_name(self) -> str:
        """Returns user-facing display name (e.g. 'Amazon India')."""
        pass

    def get_api_type(self) -> str:
        """Returns description of the API protocol or feed specification."""
        return "Standard Catalog Integration"

    @abstractmethod
    def is_configured(self) -> bool:
        """Returns True only if all required server-side credentials exist."""
        pass

    def get_missing_credentials(self) -> List[str]:
        """
        Returns list of human-readable missing credential labels.
        Never returns secrets or raw environment variable values.
        """
        return []

    @abstractmethod
    def get_connection_status(self) -> Dict[str, Any]:
        """
        Returns connection diagnostics:
        {
            'status': 'connected' | 'configuration_required' | 'awaiting_approval' | 'connection_failed' | 'not_connected',
            'status_label': str,
            'badge_color': 'success' | 'warning' | 'info' | 'danger' | 'secondary',
            'is_configured': bool,
            'message': str,
            'rate_limit': str,
            'last_sync': datetime or None
        }
        """
        pass

    @abstractmethod
    def test_connection(self) -> Dict[str, Any]:
        """
        Executes a safe real network test to verify live connectivity.
        Never simulates success; reports actual responses, timeouts, or missing credentials.
        """
        pass

    @abstractmethod
    def search_products(self, query: str, category: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Searches retailer catalog and returns standardized product dictionaries.
        """
        pass

    @abstractmethod
    def fetch_product_by_id(self, item_id: str) -> Optional[Dict[str, Any]]:
        """
        Looks up pricing, stock, and specs for a specific SKU/ASIN.
        """
        pass

    @abstractmethod
    def get_rate_limit_policy(self) -> Dict[str, Any]:
        """Returns rate-limiting and quota specifications."""
        pass
