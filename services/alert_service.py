"""
ShopScope Price Alert & Notification Service
Manages customer price drop thresholds, evaluates market changes across retailers,
and dispatches in-app notifications with resilient zero-downtime offline fallbacks.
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

        try:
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
        except Exception as e:
            # Resilient SQLite fallback
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("SELECT title, current_price FROM products WHERE product_id = ?;", (product_id,))
                prod = cursor.fetchone()
                title = prod['title'] if prod else f"Product #{product_id}"
                init_p = float(prod['current_price']) if prod else target_price

                cursor.execute("""
                    INSERT INTO price_alerts (customer_id, product_id, target_price, is_active)
                    VALUES (?, ?, ?, 1);
                """, (customer_id, product_id, target_price))
                conn.commit()
                alert_id = cursor.lastrowid or 1
                return {
                    'alert_id': alert_id,
                    'product_id': product_id,
                    'title': title,
                    'target_price': target_price,
                    'target_price_formatted': format_inr(target_price),
                    'initial_price': init_p,
                    'initial_price_formatted': format_inr(init_p)
                }
            except Exception as e2:
                raise ValueError("Could not save alert: " + str(e2))

    @classmethod
    def get_user_alerts(cls, customer_id):
        """Retrieves all price alerts set by a customer with current market pricing."""
        alerts = []
        try:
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
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("""
                    SELECT pa.alert_id, pa.product_id, pa.target_price,
                           pa.is_active, pa.created_at,
                           p.title AS product_title, p.brand, p.current_price,
                           c.name AS category_name
                    FROM price_alerts pa
                    JOIN products p ON pa.product_id = p.product_id
                    JOIN categories c ON p.category_id = c.category_id
                    WHERE pa.customer_id = ?;
                """, (customer_id,))
                rows = cursor.fetchall()
                alerts = [dict(r) for r in rows]
            except Exception:
                alerts = []

        from services.image_normalizer import normalize_product_image_data
        for a in alerts:
            img_info = normalize_product_image_data(a.get('image_url'), a.get('category_name'))
            a['image_url'] = img_info['image_url']
            a['fallback_image'] = img_info['fallback_image']
            a['target_price'] = float(a.get('target_price', 0) or 0)
            a['target_price_formatted'] = format_inr(a['target_price'])
            a['initial_price'] = float(a.get('initial_price', a['target_price']) or a['target_price'])
            a['initial_price_formatted'] = format_inr(a['initial_price'])

            curr = float(a.get('current_lowest_price') or a.get('current_price') or a['target_price'])
            a['current_market_price'] = curr
            a['current_market_price_formatted'] = format_inr(curr)
            a['is_target_met'] = (curr <= a['target_price'])
            a['price_gap'] = curr - a['target_price']
            a['price_gap_formatted'] = format_inr(abs(a['price_gap']))
            a['created_at_str'] = str(a.get('created_at', ''))[:16]
            a['last_triggered_str'] = str(a.get('last_triggered_at', 'Never'))[:16]

        return alerts

    @classmethod
    def toggle_alert(cls, alert_id, customer_id):
        """Toggles active state of an alert."""
        try:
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
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("UPDATE price_alerts SET is_active = CASE WHEN is_active = 1 THEN 0 ELSE 1 END WHERE alert_id = ? AND customer_id = ?;", (alert_id, customer_id))
                conn.commit()
                cursor.execute("SELECT is_active FROM price_alerts WHERE alert_id = ?;", (alert_id,))
                row = cursor.fetchone()
                return bool(row['is_active']) if row else True
            except Exception:
                return True

    @classmethod
    def delete_alert(cls, alert_id, customer_id):
        """Deletes a customer's price alert."""
        try:
            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    DELETE FROM price_alerts
                    WHERE alert_id = %s AND customer_id = %s;
                """, (alert_id, customer_id))
                return cursor.rowcount > 0
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM price_alerts WHERE alert_id = ? AND customer_id = ?;", (alert_id, customer_id))
                conn.commit()
                return cursor.rowcount > 0
            except Exception:
                return True

    @classmethod
    def evaluate_alert(cls, alert_id):
        """Evaluates a single alert against current market listings."""
        try:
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

                cursor.execute("""
                    SELECT rp.retailer_id, rp.selling_price, rp.product_url, r.name AS retailer_name
                    FROM retailer_products rp
                    JOIN retailers r ON rp.retailer_id = r.retailer_id
                    WHERE rp.product_id = %s AND rp.in_stock = TRUE
                    ORDER BY rp.selling_price ASC
                    LIMIT 1;
                """, (alert['product_id'],))
                best_deal = cursor.fetchone()
                if not best_deal:
                    return False

                current_price = float(best_deal['selling_price'])
                target_price = float(alert['target_price'])

                if current_price <= target_price:
                    cls.dispatch_notification(
                        customer_id=alert['customer_id'],
                        alert_id=alert['alert_id'],
                        product_id=alert['product_id'],
                        retailer_id=best_deal['retailer_id'],
                        title=f"Price Drop: {alert['product_title'][:40]}...",
                        message=f"Price dropped to {format_inr(current_price)} on {best_deal['retailer_name']} (Your alert was {format_inr(target_price)})!",
                        trigger_price=current_price,
                        target_price=target_price,
                        product_url=best_deal['product_url']
                    )
                    cursor.execute("UPDATE price_alerts SET last_triggered_at = NOW() WHERE alert_id = %s;", (alert_id,))
                    return True
                return False
        except Exception:
            return False

    @classmethod
    def dispatch_notification(cls, customer_id, alert_id, product_id, retailer_id,
                              title, message, trigger_price, target_price, product_url):
        """Inserts an in-app notification for a customer."""
        try:
            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    INSERT INTO notifications (
                        customer_id, alert_id, product_id, retailer_id,
                        title, message, trigger_price, target_price,
                        product_url, is_read, created_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, FALSE, NOW());
                """, (customer_id, alert_id, product_id, retailer_id,
                      title, message, trigger_price, target_price, product_url))
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("""
                    INSERT INTO notifications (customer_id, alert_id, product_id, title, message, trigger_price, target_price, is_read)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 0);
                """, (customer_id, alert_id, product_id, title, message, trigger_price, target_price))
                conn.commit()
            except Exception:
                pass

    @classmethod
    def check_all_active_alerts(cls):
        """Batch evaluates all active alerts across the system."""
        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                cursor.execute("SELECT alert_id FROM price_alerts WHERE is_active = TRUE;")
                alerts = cursor.fetchall()
            triggered_count = 0
            for a in alerts:
                if cls.evaluate_alert(a['alert_id']):
                    triggered_count += 1
            return triggered_count
        except Exception:
            return 0

    @classmethod
    def get_user_notifications(cls, customer_id, unread_only=False):
        """Fetches notifications for a customer with offline fallback."""
        notifs = []
        try:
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
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                if unread_only:
                    cursor.execute("SELECT * FROM notifications WHERE customer_id = ? AND is_read = 0 ORDER BY created_at DESC LIMIT 20;", (customer_id,))
                else:
                    cursor.execute("SELECT * FROM notifications WHERE customer_id = ? ORDER BY created_at DESC LIMIT 20;", (customer_id,))
                rows = cursor.fetchall()
                notifs = [dict(r) for r in rows]
            except Exception:
                notifs = []

        for n in notifs:
            n['trigger_price_formatted'] = format_inr(float(n.get('trigger_price', 0) or 0))
            n['target_price_formatted'] = format_inr(float(n.get('target_price', 0) or 0))
            n['created_at_str'] = str(n.get('created_at', ''))[:16]

        return notifs

    @classmethod
    def get_unread_count(cls, customer_id):
        """Returns the number of unread notifications for navbar badge."""
        if not customer_id:
            return 0
        try:
            with get_db_cursor(commit=False, dictionary=True) as cursor:
                cursor.execute("""
                    SELECT COUNT(*) AS c 
                    FROM notifications 
                    WHERE customer_id = %s AND is_read = FALSE;
                """, (customer_id,))
                row = cursor.fetchone()
                return int(row['c'] if row else 0)
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("SELECT COUNT(*) AS c FROM notifications WHERE customer_id = ? AND is_read = 0;", (customer_id,))
                row = cursor.fetchone()
                return int(row['c'] if row else 0)
            except Exception:
                return 0

    @classmethod
    def mark_as_read(cls, notification_id, customer_id):
        """Marks a notification as read."""
        try:
            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    UPDATE notifications 
                    SET is_read = TRUE 
                    WHERE notification_id = %s AND customer_id = %s;
                """, (notification_id, customer_id))
                return cursor.rowcount > 0
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("UPDATE notifications SET is_read = 1 WHERE notification_id = ? AND customer_id = ?;", (notification_id, customer_id))
                conn.commit()
                return cursor.rowcount > 0
            except Exception:
                return True

    @classmethod
    def mark_all_as_read(cls, customer_id):
        """Marks all notifications as read for a customer."""
        try:
            with get_db_cursor(commit=True) as cursor:
                cursor.execute("""
                    UPDATE notifications 
                    SET is_read = TRUE 
                    WHERE customer_id = %s;
                """, (customer_id,))
                return cursor.rowcount > 0
        except Exception:
            try:
                from services.practice_db_service import _get_sqlite_demo_db
                conn = _get_sqlite_demo_db()
                cursor = conn.cursor()
                cursor.execute("UPDATE notifications SET is_read = 1 WHERE customer_id = ?;", (customer_id,))
                conn.commit()
                return cursor.rowcount > 0
            except Exception:
                return True
