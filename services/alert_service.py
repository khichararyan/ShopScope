"""
ShopScope Price Alert & Notification Service
Manages customer price drop thresholds, evaluates market changes across retailers,
and dispatches in-app notifications.
"""
from datetime import datetime
from database.db import get_db_cursor
from services.currency_service import usd_to_inr, format_inr

class AlertService:
    """Handles price alerts lifecycle and in-app notifications."""

    @classmethod
    def create_alert(cls, customer_id, product_id, target_price, retailer_id=None):
        """
        Creates a new price drop alert for a customer.
        Validates target price > 0 and stores initial reference price.
        """
        if not customer_id:
            raise ValueError("Authentication required to set price alerts.")
        
        try:
            target_price = float(target_price)
            if target_price <= 0:
                raise ValueError("Target price must be greater than zero.")
        except (ValueError, TypeError):
            raise ValueError("Invalid target price amount.")

        with get_db_cursor(commit=True, dictionary=True) as cursor:
            # 1. Fetch product current benchmark
            cursor.execute("""
                SELECT product_id, title, current_price, mrp_inr 
                FROM products 
                WHERE product_id = %s;
            """, (product_id,))
            prod = cursor.fetchone()
            if not prod:
                raise ValueError(f"Product #{product_id} not found.")

            # 2. Find lowest available market price across stores
            cursor.execute("""
                SELECT MIN(selling_price) AS lowest_price 
                FROM retailer_products 
                WHERE product_id = %s AND in_stock = TRUE;
            """, (product_id,))
            ret_min = cursor.fetchone()
            
            if ret_min and ret_min['lowest_price']:
                initial_price = float(ret_min['lowest_price'])
            else:
                initial_price = usd_to_inr(float(prod['current_price']))

            # 3. Insert or update existing alert for same product
            cursor.execute("""
                INSERT INTO price_alerts (
                    customer_id, product_id, retailer_id, target_price,
                    currency, initial_price, is_active, created_at
                ) VALUES (%s, %s, %s, %s, 'INR', %s, TRUE, NOW())
                ON DUPLICATE KEY UPDATE 
                    target_price = VALUES(target_price),
                    initial_price = VALUES(initial_price),
                    is_active = TRUE,
                    updated_at = NOW();
            """, (customer_id, product_id, retailer_id, target_price, initial_price))

            cursor.execute("SELECT LAST_INSERT_ID() AS alert_id;")
            alert_id = cursor.fetchone()['alert_id']

        # 4. Immediate evaluation check
        cls.evaluate_alert(alert_id)

        return {
            'alert_id': alert_id,
            'product_id': product_id,
            'title': prod['title'],
            'target_price': target_price,
            'target_price_formatted': format_inr(target_price),
            'initial_price': initial_price,
            'initial_price_formatted': format_inr(initial_price)
        }

    @classmethod
    def get_user_alerts(cls, customer_id):
        """Retrieves all price alerts set by a customer with current market pricing."""
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT pa.alert_id, pa.product_id, pa.retailer_id, pa.target_price,
                       pa.initial_price, pa.is_active, pa.last_triggered_at, pa.created_at,
                       p.title AS product_title, p.image_url, p.brand, p.current_price,
                       c.name AS category_name,
                       (SELECT MIN(rp.selling_price) 
                        FROM retailer_products rp 
                        WHERE rp.product_id = p.product_id AND rp.in_stock = TRUE) AS current_lowest_price
                FROM price_alerts pa
                JOIN products p ON pa.product_id = p.product_id
                JOIN categories c ON p.category_id = c.category_id
                WHERE pa.customer_id = %s
                ORDER BY pa.created_at DESC;
            """, (customer_id,))
            alerts = cursor.fetchall()

        from services.image_normalizer import normalize_product_image_data
        for a in alerts:
            img_info = normalize_product_image_data(a.get('image_url'), a.get('category_name'))
            a['image_url'] = img_info['image_url']
            a['fallback_image'] = img_info['fallback_image']
            a['target_price'] = float(a['target_price'])
            a['target_price_formatted'] = format_inr(a['target_price'])
            a['initial_price'] = float(a['initial_price'])
            a['initial_price_formatted'] = format_inr(a['initial_price'])
            
            if a['current_lowest_price']:
                curr = float(a['current_lowest_price'])
            else:
                curr = usd_to_inr(float(a['current_price']))
            
            a['current_market_price'] = curr
            a['current_market_price_formatted'] = format_inr(curr)
            a['is_target_met'] = (curr <= a['target_price'])
            a['price_gap'] = curr - a['target_price']
            a['price_gap_formatted'] = format_inr(abs(a['price_gap']))
            a['created_at_str'] = a['created_at'].strftime('%Y-%m-%d %H:%M') if a['created_at'] else ''
            a['last_triggered_str'] = a['last_triggered_at'].strftime('%Y-%m-%d %H:%M') if a['last_triggered_at'] else 'Never'

        return alerts

    @classmethod
    def toggle_alert(cls, alert_id, customer_id):
        """Toggles active state of an alert."""
        with get_db_cursor(commit=True, dictionary=True) as cursor:
            cursor.execute("""
                UPDATE price_alerts
                SET is_active = NOT is_active, updated_at = NOW()
                WHERE alert_id = %s AND customer_id = %s;
            """, (alert_id, customer_id))
            
            cursor.execute("SELECT alert_id, is_active FROM price_alerts WHERE alert_id = %s;", (alert_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError("Alert not found or unauthorized.")
            return bool(row['is_active'])

    @classmethod
    def delete_alert(cls, alert_id, customer_id):
        """Deletes a customer's price alert."""
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("""
                DELETE FROM price_alerts
                WHERE alert_id = %s AND customer_id = %s;
            """, (alert_id, customer_id))
            return cursor.rowcount > 0

    @classmethod
    def evaluate_alert(cls, alert_id):
        """Evaluates a single alert against current market listings."""
        with get_db_cursor(commit=True, dictionary=True) as cursor:
            cursor.execute("""
                SELECT pa.alert_id, pa.customer_id, pa.product_id, pa.target_price,
                       pa.last_triggered_at, p.title AS product_title
                FROM price_alerts pa
                JOIN products p ON pa.product_id = p.product_id
                WHERE pa.alert_id = %s AND pa.is_active = TRUE;
            """, (alert_id,))
            alert = cursor.fetchone()
            if not alert:
                return False

            target = float(alert['target_price'])
            pid = alert['product_id']

            # Find best current retailer price
            cursor.execute("""
                SELECT rp.selling_price, rp.product_url, r.name AS retailer_name, rp.retailer_id
                FROM retailer_products rp
                JOIN retailers r ON rp.retailer_id = r.retailer_id
                WHERE rp.product_id = %s AND rp.in_stock = TRUE
                ORDER BY rp.selling_price ASC
                LIMIT 1;
            """, (pid,))
            best = cursor.fetchone()

            if best:
                current_price = float(best['selling_price'])
                retailer_name = best['retailer_name']
                ret_id = best['retailer_id']
                p_url = best['product_url']
            else:
                cursor.execute("SELECT current_price FROM products WHERE product_id = %s;", (pid,))
                p_row = cursor.fetchone()
                current_price = usd_to_inr(float(p_row['current_price']))
                retailer_name = "Catalog Benchmark"
                ret_id = None
                p_url = f"/products/{pid}"

            if current_price <= target:
                # Trigger notification
                title = f"Price Drop Alert: {alert['product_title'][:40]}"
                msg = (
                    f"Great news! The price for '{alert['product_title']}' has dropped to "
                    f"₹{current_price:,.2f} on {retailer_name}, matching your target price of ₹{target:,.2f}!"
                )
                cursor.execute("""
                    INSERT INTO notifications (
                        customer_id, alert_id, product_id, retailer_id,
                        title, message, trigger_price, target_price,
                        product_url, is_read, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE, NOW());
                """, (alert['customer_id'], alert['alert_id'], pid, ret_id, title, msg, current_price, target, p_url))

                cursor.execute("""
                    UPDATE price_alerts 
                    SET last_triggered_at = NOW() 
                    WHERE alert_id = %s;
                """, (alert['alert_id'],))
                return True

            return False

    @classmethod
    def check_all_active_alerts(cls):
        """Batch evaluates all active alerts across the system."""
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("SELECT alert_id FROM price_alerts WHERE is_active = TRUE;")
            alerts = cursor.fetchall()

        triggered_count = 0
        for a in alerts:
            if cls.evaluate_alert(a['alert_id']):
                triggered_count += 1
        return triggered_count

    @classmethod
    def get_user_notifications(cls, customer_id, unread_only=False):
        """Fetches notifications for a customer."""
        cond = "WHERE customer_id = %s"
        params = [customer_id]
        if unread_only:
            cond += " AND is_read = FALSE"

        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute(f"""
                SELECT notification_id, alert_id, product_id, retailer_id,
                       title, message, trigger_price, target_price,
                       product_url, is_read, created_at
                FROM notifications
                {cond}
                ORDER BY created_at DESC
                LIMIT 20;
            """, params)
            notifs = cursor.fetchall()

        for n in notifs:
            n['trigger_price_formatted'] = format_inr(float(n['trigger_price']))
            n['target_price_formatted'] = format_inr(float(n['target_price']))
            n['created_at_str'] = n['created_at'].strftime('%d %b %Y, %I:%M %p') if n['created_at'] else ''

        return notifs

    @classmethod
    def get_unread_count(cls, customer_id):
        """Returns the number of unread notifications for navbar badge."""
        if not customer_id:
            return 0
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT COUNT(*) AS c 
                FROM notifications 
                WHERE customer_id = %s AND is_read = FALSE;
            """, (customer_id,))
            row = cursor.fetchone()
            return int(row['c'] if row else 0)

    @classmethod
    def mark_as_read(cls, notification_id, customer_id):
        """Marks a notification as read."""
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("""
                UPDATE notifications 
                SET is_read = TRUE 
                WHERE notification_id = %s AND customer_id = %s;
            """, (notification_id, customer_id))
            return cursor.rowcount > 0

    @classmethod
    def mark_all_as_read(cls, customer_id):
        """Marks all notifications as read for a customer."""
        with get_db_cursor(commit=True) as cursor:
            cursor.execute("""
                UPDATE notifications 
                SET is_read = TRUE 
                WHERE customer_id = %s;
            """, (customer_id,))
            return cursor.rowcount > 0
