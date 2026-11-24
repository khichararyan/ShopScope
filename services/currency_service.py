"""
ShopScope Currency Service
Handles USD to INR live exchange rate fetching, local MySQL caching,
fallback detection, and Indian Number System formatting (e.g. ₹1,25,000.00).
"""
import os
import requests
from datetime import datetime, timedelta
from database.db import get_db_cursor

# Default fallback rate if network and cache are completely inaccessible
DEFAULT_BASELINE_RATE = 93.929192
CACHE_MAX_AGE_HOURS = 6
OUTDATED_THRESHOLD_HOURS = 24
EXCHANGE_API_URL = "https://open.er-api.com/v6/latest/USD"

def format_inr(amount, symbol="₹"):
    """
    Formats a numeric amount according to the Indian Numbering System:
    e.g., 125000 -> ₹1,25,000.00
          1234567.89 -> ₹12,34,567.89
          999 -> ₹999.00
    """
    if amount is None:
        return f"{symbol}0.00"
    try:
        val = float(amount)
    except (ValueError, TypeError):
        return f"{symbol}0.00"

    is_negative = val < 0
    val = abs(val)
    parts = f"{val:.2f}".split(".")
    integer_part = parts[0]
    decimal_part = parts[1]

    if len(integer_part) <= 3:
        formatted = integer_part
    else:
        last_three = integer_part[-3:]
        remaining = integer_part[:-3]
        groups = []
        while remaining:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        groups.reverse()
        formatted = ",".join(groups) + "," + last_three

    sign = "-" if is_negative else ""
    return f"{sign}{symbol}{formatted}.{decimal_part}"

def get_usd_to_inr_info():
    """
    Retrieves the USD to INR conversion rate from MySQL cache or live API.
    Returns:
        dict: {
            'rate': float,
            'rate_formatted': str,
            'last_updated': datetime,
            'last_updated_str': str,
            'is_outdated': bool,
            'source': str
        }
    """
    cached = None
    try:
        with get_db_cursor(commit=False, dictionary=True) as cursor:
            cursor.execute("""
                SELECT rate, last_updated, source, is_outdated
                FROM currency_cache
                WHERE base_currency = 'USD' AND target_currency = 'INR'
                ORDER BY cache_id DESC LIMIT 1;
            """)
            cached = cursor.fetchone()
    except Exception as e:
        # If DB query fails, fall back to memory
        pass

    now = datetime.now()
    needs_refresh = False

    if not cached:
        needs_refresh = True
    else:
        last_updated = cached['last_updated']
        age = now - last_updated
        if age > timedelta(hours=CACHE_MAX_AGE_HOURS):
            needs_refresh = True

    if needs_refresh:
        try:
            resp = requests.get(EXCHANGE_API_URL, timeout=4)
            if resp.status_code == 200:
                data = resp.json()
                api_rate = float(data.get('rates', {}).get('INR', DEFAULT_BASELINE_RATE))
                source_label = "open.er-api.com (Live)"
                
                # Update database cache
                try:
                    with get_db_cursor(commit=True) as cursor:
                        cursor.execute("""
                            INSERT INTO currency_cache (base_currency, target_currency, rate, last_updated, source, is_outdated)
                            VALUES ('USD', 'INR', %s, %s, %s, %s);
                        """, (api_rate, now, source_label, False))
                except Exception:
                    pass

                return {
                    'rate': api_rate,
                    'rate_formatted': f"₹{api_rate:.2f}",
                    'last_updated': now,
                    'last_updated_str': now.strftime("%d %b %Y, %I:%M %p"),
                    'is_outdated': False,
                    'source': source_label
                }
        except Exception:
            # API failure, proceed to fallback
            pass

    # Use cached record if available
    if cached:
        rate = float(cached['rate'])
        last_updated = cached['last_updated']
        is_outdated = (now - last_updated) > timedelta(hours=OUTDATED_THRESHOLD_HOURS)
        return {
            'rate': rate,
            'rate_formatted': f"₹{rate:.2f}",
            'last_updated': last_updated,
            'last_updated_str': last_updated.strftime("%d %b %Y, %I:%M %p"),
            'is_outdated': is_outdated,
            'source': f"{cached['source']} (Cached)"
        }

    # Ultimate fallback if cache is empty and network down
    return {
        'rate': DEFAULT_BASELINE_RATE,
        'rate_formatted': f"₹{DEFAULT_BASELINE_RATE:.2f}",
        'last_updated': now,
        'last_updated_str': now.strftime("%d %b %Y, %I:%M %p"),
        'is_outdated': True,
        'source': "Default Baseline (Offline)"
    }

def usd_to_inr(usd_amount):
    """
    Converts a USD numeric amount to INR.
    Guards against duplicate/double conversion if an already-converted INR amount is passed.
    """
    if usd_amount is None:
        return 0.00
    try:
        val = float(usd_amount)
    except (ValueError, TypeError):
        return 0.00
    # If the value is already in standard INR scale (e.g. >= 2500), return as-is to prevent double-conversion
    if val >= 2500.0:
        return round(val, 2)
    info = get_usd_to_inr_info()
    return round(val * info['rate'], 2)

def convert_and_format_inr(usd_amount, symbol="₹"):
    """Converts a USD amount to INR and formats it using the Indian Numbering System."""
    inr_val = usd_to_inr(usd_amount)
    return format_inr(inr_val, symbol=symbol)
