"""
ShopScope Price Alerts & In-App Notifications Blueprint
Routes for setting price alerts, toggling status, viewing notifications, and marking as read.
"""
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from services.alert_service import AlertService

alert_bp = Blueprint('alert', __name__)

def get_current_customer_id():
    """Extracts customer_id from session if logged in."""
    return session.get('customer_id')

@alert_bp.route('/alerts')
def alerts_page():
    """
    Renders customer's Price Alerts & In-App Notification Center.
    Requires customer login.
    """
    customer_id = get_current_customer_id()
    if not customer_id:
        return redirect(url_for('auth.login', next=request.path))

    alerts = AlertService.get_user_alerts(customer_id)
    notifications = AlertService.get_user_notifications(customer_id)
    unread_count = AlertService.get_unread_count(customer_id)

    return render_template(
        'alerts/index.html',
        alerts=alerts,
        notifications=notifications,
        unread_count=unread_count
    )

@alert_bp.route('/api/alerts/create', methods=['POST'])
def api_create_alert():
    """JSON API to create a new price alert."""
    customer_id = get_current_customer_id()
    if not customer_id:
        return jsonify({'status': 'error', 'message': 'Authentication required. Please login.'}), 401

    data = request.get_json(silent=True) or {}
    product_id = data.get('product_id')
    target_price = data.get('target_price')

    if not product_id or not target_price:
        return jsonify({'status': 'error', 'message': 'Product ID and Target Price are required.'}), 400

    try:
        result = AlertService.create_alert(customer_id, product_id, target_price)
        return jsonify({
            'status': 'success',
            'message': f"Alert set! We will notify you when price drops below {result['target_price_formatted']}.",
            'alert': result
        }), 201
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'message': 'Internal error creating alert.'}), 500

@alert_bp.route('/api/alerts/<int:alert_id>/toggle', methods=['POST'])
def api_toggle_alert(alert_id):
    """JSON API to toggle an alert on/off."""
    customer_id = get_current_customer_id()
    if not customer_id:
        return jsonify({'status': 'error', 'message': 'Authentication required.'}), 401

    try:
        is_active = AlertService.toggle_alert(alert_id, customer_id)
        return jsonify({
            'status': 'success',
            'is_active': is_active,
            'message': 'Alert activated.' if is_active else 'Alert paused.'
        })
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 404
    except Exception as e:
        return jsonify({'status': 'error', 'message': 'Internal error updating alert.'}), 500

@alert_bp.route('/api/alerts/<int:alert_id>/delete', methods=['POST', 'DELETE'])
def api_delete_alert(alert_id):
    """JSON API to delete an alert."""
    customer_id = get_current_customer_id()
    if not customer_id:
        return jsonify({'status': 'error', 'message': 'Authentication required.'}), 401

    success = AlertService.delete_alert(alert_id, customer_id)
    if success:
        return jsonify({'status': 'success', 'message': 'Price alert removed.'})
    return jsonify({'status': 'error', 'message': 'Alert not found or unauthorized.'}), 404

@alert_bp.route('/api/notifications')
def api_get_notifications():
    """JSON endpoint returning notifications and unread badge count."""
    customer_id = get_current_customer_id()
    if not customer_id:
        return jsonify({'status': 'success', 'unread_count': 0, 'notifications': []})

    unread_only = request.args.get('unread_only') == '1'
    notifs = AlertService.get_user_notifications(customer_id, unread_only=unread_only)
    unread_count = AlertService.get_unread_count(customer_id)

    return jsonify({
        'status': 'success',
        'unread_count': unread_count,
        'notifications': notifs
    })

@alert_bp.route('/api/notifications/<int:notification_id>/read', methods=['POST'])
def api_mark_notification_read(notification_id):
    """Marks a single notification as read."""
    customer_id = get_current_customer_id()
    if not customer_id:
        return jsonify({'status': 'error', 'message': 'Authentication required.'}), 401

    success = AlertService.mark_as_read(notification_id, customer_id)
    unread_count = AlertService.get_unread_count(customer_id)
    return jsonify({'status': 'success', 'unread_count': unread_count})

@alert_bp.route('/api/notifications/read-all', methods=['POST'])
def api_mark_all_read():
    """Marks all customer notifications as read."""
    customer_id = get_current_customer_id()
    if not customer_id:
        return jsonify({'status': 'error', 'message': 'Authentication required.'}), 401

    AlertService.mark_all_as_read(customer_id)
    return jsonify({'status': 'success', 'unread_count': 0})
