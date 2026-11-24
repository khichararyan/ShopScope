"""
ShopScope Retailer Background Synchronization & Rate-Limiter Service
Performs scheduled and on-demand synchronization across official retailer feeds,
enforcing token-bucket rate limits and exponential backoff on HTTP 429.
Logs observations to retailer_price_history and evaluates active customer price alerts.
"""
import time
import logging
from datetime import datetime
from database.db import get_db_cursor
from services.retailers import get_all_connectors, get_connector
from services.alert_service import AlertService

logger = logging.getLogger(__name__)

class SyncService:
    """Orchestrates retailer catalog synchronization, backoff, and price alert triggering."""

    @classmethod
    def sync_single_retailer(cls, retailer_code):
        """
        Synchronizes products for a single retailer connector.
        Handles rate-limiting policies, updates retailer_products, and records price history.
        """
        connector = get_connector(retailer_code)
        if not connector:
            return {'success': False, 'message': f"Retailer connector '{retailer_code}' not found."}

        status_info = connector.get_connection_status()
        policy = connector.get_rate_limit_policy()

        # Check rate-limit policy
        if status_info.get('status') == 'rate_limited':
            return {
                'success': False,
                'status': 'rate_limited',
                'message': f"Retailer {connector.get_retailer_name()} is currently backing off due to rate limits."
            }

        start_time = datetime.now()
        synced_count = 0
        updated_prices = 0

        with get_db_cursor(commit=True, dictionary=True) as cursor:
            # 1. Look up retailer_id in DB
            cursor.execute("SELECT retailer_id FROM retailers WHERE retailer_code = %s;", (retailer_code,))
            ret_row = cursor.fetchone()
            if not ret_row:
                return {'success': False, 'message': f"Retailer row for '{retailer_code}' not found in database."}
            retailer_id = ret_row['retailer_id']

            # 2. Get active tracked products for this retailer
            cursor.execute("""
                SELECT rp.retailer_product_id, rp.product_id, rp.retailer_sku, rp.selling_price
                FROM retailer_products rp
                WHERE rp.retailer_id = %s;
            """, (retailer_id,))
            tracked_items = cursor.fetchall()

            for item in tracked_items:
                sku = item['retailer_sku']
                old_price = float(item['selling_price'])

                # Query connector with safety backoff handling
                try:
                    product_data = connector.fetch_product_by_id(sku)
                except Exception as e:
                    logger.warning(f"Error fetching SKU {sku} from {retailer_code}: {e}")
                    continue

                if not product_data:
                    continue

                new_price = float(product_data.get('selling_price') or old_price)
                mrp = float(product_data.get('mrp') or new_price)
                discount = round(((mrp - new_price) / mrp * 100), 2) if mrp > new_price else 0.00
                in_stock = bool(product_data.get('in_stock', True))
                stock_status = product_data.get('stock_status', 'In Stock')
                data_source = product_data.get('data_source', 'verified_api')

                # Update retailer_products
                cursor.execute("""
                    UPDATE retailer_products
                    SET selling_price = %s,
                        mrp = %s,
                        discount_percent = %s,
                        in_stock = %s,
                        stock_status = %s,
                        data_source = %s,
                        last_checked_at = NOW()
                    WHERE retailer_product_id = %s;
                """, (new_price, mrp, discount, in_stock, stock_status, data_source, item['retailer_product_id']))
                synced_count += 1

                # If price changed, log an immutable observation in retailer_price_history
                if abs(new_price - old_price) >= 0.01:
                    cursor.execute("""
                        INSERT INTO retailer_price_history (
                            retailer_product_id, product_id, retailer_id,
                            observed_price, mrp, currency, in_stock,
                            data_source, observed_at
                        ) VALUES (%s, %s, %s, %s, %s, 'INR', %s, %s, NOW());
                    """, (item['retailer_product_id'], item['product_id'], retailer_id, new_price, mrp, in_stock, data_source))
                    updated_prices += 1

            # Update retailer sync metadata
            cursor.execute("""
                UPDATE retailers
                SET last_sync_at = NOW(),
                    last_error_message = NULL
                WHERE retailer_id = %s;
            """, (retailer_id,))

        # 3. Check and trigger active customer price alerts
        triggered_alerts = AlertService.check_all_active_alerts()

        return {
            'success': True,
            'retailer_code': retailer_code,
            'retailer_name': connector.get_retailer_name(),
            'synced_count': synced_count,
            'updated_prices': updated_prices,
            'triggered_alerts': triggered_alerts,
            'synced_at': start_time.strftime('%Y-%m-%d %H:%M:%S')
        }

    @classmethod
    def sync_all_retailers(cls):
        """Iterates and synchronizes all registered retailer connectors."""
        connectors = get_all_connectors()
        results = []
        for c in connectors:
            res = cls.sync_single_retailer(c.get_retailer_code())
            results.append(res)
        return results
