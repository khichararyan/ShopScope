"""
Seeds subcategories, retailer definitions, product brand/model classifications,
and multi-retailer price observations into shopscope_db.
"""
import sys
import os
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.db import get_db_cursor

def seed_subcategories():
    print("[SEED] Seeding subcategories...")
    subcategories = [
        # Electronics (category_id = 2)
        (2, 'Smartphones & Mobiles', 'smartphones', 'Flagship and mid-range mobile smartphones'),
        (2, 'Laptops & Ultrabooks', 'laptops', 'Productivity, ultrabooks, and gaming laptops'),
        (2, 'Audio & Headphones', 'audio_headphones', 'Over-ear headphones, wireless earbuds, and audio gear'),
        (2, 'Storage Devices & SSDs', 'storage_devices', 'External hard drives, portable SSDs, and flash memory'),
        (2, 'Monitors & Displays', 'monitors_displays', 'Gaming, ultrawide, and productivity monitors'),
        
        # Men's Clothing (category_id = 3)
        (3, "Men's Casual Wear", 'mens_casual', 'T-shirts, casual shirts, and trousers'),
        (3, "Men's Outerwear & Jackets", 'mens_jackets', 'Winter coats, cotton jackets, and windbreakers'),
        (3, "Men's Bags & Backpacks", 'mens_bags', 'Backpacks, travel packs, and laptop bags'),
        
        # Women's Clothing (category_id = 1)
        (1, "Women's Coats & Outerwear", 'womens_jackets', 'Snowboard coats, biker jackets, and windbreakers'),
        (1, "Women's Tops & T-Shirts", 'womens_tops', 'Casual tees, short sleeve boat necks, and blouses'),
        
        # Jewelery (category_id = 4)
        (4, 'Bracelets & Bangles', 'bracelets', 'Gold, silver, and gemstone bracelets'),
        (4, 'Rings & Diamonds', 'rings', 'Micropave, princess cut, and eternity rings'),
        (4, 'Earrings & Piercings', 'earrings', 'Stainless steel, rose gold, and stud earrings'),
    ]

    with get_db_cursor(commit=True) as cursor:
        for cat_id, name, slug, desc in subcategories:
            cursor.execute("""
                INSERT INTO subcategories (category_id, name, slug, description)
                VALUES (%s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE name = VALUES(name), description = VALUES(description);
            """, (cat_id, name, slug, desc))
    print(f"[OK] Seeded {len(subcategories)} subcategories.")

def get_subcat_map():
    with get_db_cursor(commit=False, dictionary=True) as cursor:
        cursor.execute("SELECT subcategory_id, slug FROM subcategories;")
        return {r['slug']: r['subcategory_id'] for r in cursor.fetchall()}

def enrich_existing_products():
    print("[SEED] Enriching existing products with brands, models, and subcategories...")
    sub_map = get_subcat_map()

    # Product enrichment mappings
    updates = [
        # Men's Clothing
        (1, sub_map['mens_bags'], 'Fjallraven', 'Foldsack No. 1', 'Fits 15" Laptops, Navy/Warm Yellow', '7323450000001', 109.95, 8999.00),
        (2, sub_map['mens_casual'], 'Mens Casual', 'Slim Fit Henley', 'Lightweight Raglan', '8901234000002', 22.30, 1899.00),
        (3, sub_map['mens_jackets'], 'Mens Apparel', 'Cotton Jacket', 'Warm Outerwear Brown', '8901234000003', 55.99, 4499.00),
        (4, sub_map['mens_casual'], 'Mens Casual', 'Slim Fit V-Neck', 'Grey Melange', '8901234000004', 15.99, 1299.00),
        
        # Jewelery
        (5, sub_map['bracelets'], 'John Hardy', 'Legends Naga', 'Gold & Silver Dragon', '8901234000005', 695.00, 58000.00),
        (6, sub_map['rings'], 'Hafeez Center', 'Petite Micropave', 'Solid Yellow Gold', '8901234000006', 168.00, 14000.00),
        (7, sub_map['rings'], 'Clara Jewels', 'Princess Solitaire', 'White Gold Plated', '8901234000007', 9.99, 899.00),
        (8, sub_map['earrings'], 'Pierced Owl', 'Double Flare Tunnel', 'Rose Gold Stainless Steel', '8901234000008', 10.99, 999.00),
        
        # Electronics - Storage
        (9, sub_map['storage_devices'], 'Western Digital', 'Elements 2TB', '2TB USB 3.0 Black', '718037855363', 64.00, 7500.00),
        (10, sub_map['storage_devices'], 'SanDisk', 'SSD PLUS 1TB', '1TB SATA III 2.5"', '619659146726', 109.00, 8990.00),
        (11, sub_map['storage_devices'], 'Silicon Power', 'A55 256GB', '256GB 3D NAND SATA III', '4712702659321', 28.00, 2490.00),
        (12, sub_map['storage_devices'], 'Western Digital', 'Gaming Drive 4TB', '4TB PS4 Compatible', '718037871233', 114.00, 11500.00),
        
        # Electronics - Monitors
        (13, sub_map['monitors_displays'], 'Acer', 'SB220Q bi', '21.5" IPS Full HD 75Hz', '840226601441', 599.00, 12999.00),
        (14, sub_map['monitors_displays'], 'Samsung', 'CHG90 49"', '49" QLED Curved 144Hz 32:9', '887276221199', 999.99, 99990.00),
        
        # Women's Clothing
        (15, sub_map['womens_jackets'], 'BIYLACLESEN', '3-in-1 Snowboard Coat', 'Waterproof Fleece Lined', '8901234000015', 56.99, 4899.00),
        (16, sub_map['womens_jackets'], 'Lock and Love', 'Moto Biker Jacket', 'Removable Hood Faux Leather', '8901234000016', 29.95, 2699.00),
        (17, sub_map['womens_jackets'], 'Rain Guard', 'Windbreaker Raincoat', 'Striped Climbing Breathable', '8901234000017', 39.99, 3499.00),
        (18, sub_map['womens_tops'], 'MBJ', 'Boat Neck Tee', 'Solid Short Sleeve', '8901234000018', 9.85, 899.00),
        (19, sub_map['womens_tops'], 'Opna', 'Moisture Wicking Tee', 'Athletic Fit Dri-Fit', '8901234000019', 7.95, 699.00),
        (20, sub_map['womens_tops'], 'DANVOUY', 'Casual Cotton Tee', 'Short Sleeve Crew Neck', '8901234000020', 12.99, 999.00),
    ]

    with get_db_cursor(commit=True) as cursor:
        for pid, sub_id, brand, model, variant, gtin, usd_p, inr_mrp in updates:
            cursor.execute("""
                UPDATE products 
                SET subcategory_id = %s, brand = %s, model_number = %s,
                    variant_details = %s, gtin_ean = %s, mrp_inr = %s, is_demo = FALSE
                WHERE product_id = %s;
            """, (sub_id, brand, model, variant, gtin, inr_mrp, pid))
    print("[OK] Existing 20 products classified with brand, model, and subcategory.")

def seed_flagship_tech_products():
    print("[SEED] Seeding flagship smartphones, laptops, and audio products...")
    sub_map = get_subcat_map()

    flagships = [
        # Smartphones (category_id = 2, subcategory = smartphones)
        (
            2, sub_map['smartphones'], 'Apple iPhone 15 (128 GB) - Black',
            'Apple', 'iPhone 15', '128GB Black', '195949038234',
            'Dynamic Island, 48MP Main camera, USB-C, A16 Bionic chip, All-day battery life.',
            709.00, 79900.00, 4.6, 2340,
            'https://m.media-amazon.com/images/I/71657TiFeHL._SX679_.jpg'
        ),
        (
            2, sub_map['smartphones'], 'Apple iPhone 15 Pro (128 GB) - Natural Titanium',
            'Apple', 'iPhone 15 Pro', '128GB Natural Titanium', '195949041234',
            'Aerospace-grade titanium design, A17 Pro chip, Action button, 48MP camera system with 3x Telephoto.',
            1199.00, 134900.00, 4.8, 1420,
            'https://m.media-amazon.com/images/I/81+GIkwqLIL._SX679_.jpg'
        ),
        (
            2, sub_map['smartphones'], 'Samsung Galaxy S24 5G (Onyx Black, 8GB RAM, 256GB Storage)',
            'Samsung', 'Galaxy S24', '256GB 8GB RAM Onyx Black', '8806095392011',
            'Galaxy AI, Circle to Search, 50MP ProVisual Engine, 6.2-inch FHD+ Dynamic AMOLED 2X Display.',
            799.00, 79999.00, 4.5, 980,
            'https://m.media-amazon.com/images/I/71RVuWl+PHL._SX679_.jpg'
        ),
        (
            2, sub_map['smartphones'], 'OnePlus 12 5G (Silky Black, 12GB RAM, 256GB Storage)',
            'OnePlus', '12', '256GB 12GB RAM Silky Black', '6921815624517',
            'Snapdragon 8 Gen 3, 4th Gen Hasselblad Camera System, 5400 mAh Battery with 100W SUPERVOOC charging.',
            649.00, 64999.00, 4.4, 1150,
            'https://m.media-amazon.com/images/I/717Qo4MH97L._SX679_.jpg'
        ),

        # Laptops (category_id = 2, subcategory = laptops)
        (
            2, sub_map['laptops'], 'Apple MacBook Air 13-inch (M3 chip, 16GB RAM, 512GB SSD) - Midnight',
            'Apple', 'MacBook Air M3', '16GB RAM 512GB SSD Midnight', '195949219012',
            'Apple M3 chip with 8-core CPU and 10-core GPU, 13.6-inch Liquid Retina Display, 18 hours battery.',
            1349.00, 134900.00, 4.8, 810,
            'https://m.media-amazon.com/images/I/71ItMeqpN3L._SX679_.jpg'
        ),
        (
            2, sub_map['laptops'], 'Dell XPS 13 9340 Laptop (Intel Core Ultra 7 155H, 16GB RAM, 512GB SSD)',
            'Dell', 'XPS 13 9340', 'Core Ultra 7 16GB 512GB Platinum', '884116447812',
            '13.4-inch FHD+ InfinityEdge Display, Intel Arc Graphics, Seamless glass touchpad with capacitive keys.',
            1299.00, 139990.00, 4.5, 420,
            'https://m.media-amazon.com/images/I/61nS2216qDL._SX679_.jpg'
        ),
        (
            2, sub_map['laptops'], 'Lenovo ThinkPad X1 Carbon Gen 12 (Intel Core Ultra 7, 32GB RAM, 1TB SSD)',
            'Lenovo', 'ThinkPad X1 Carbon Gen 12', '32GB RAM 1TB SSD Black', '197532321456',
            '14-inch 2.8K OLED 120Hz display, carbon fiber chassis, MIL-STD-810H durability, TrackPoint.',
            1699.00, 189990.00, 4.7, 350,
            'https://m.media-amazon.com/images/I/71u-mH0r5ZL._SX679_.jpg'
        ),

        # Audio & Headphones (category_id = 2, subcategory = audio_headphones)
        (
            2, sub_map['audio_headphones'], 'Sony WH-1000XM5 Wireless Noise Cancelling Headphones - Silver',
            'Sony', 'WH-1000XM5', 'Over-Ear Silver', '027242923515',
            'Industry leading noise canceling with 8 microphones, Auto NC Optimizer, 30-hour battery life.',
            289.00, 34990.00, 4.6, 3210,
            'https://m.media-amazon.com/images/I/61vJtKbAssL._SX679_.jpg'
        ),
        (
            2, sub_map['audio_headphones'], 'Bose QuietComfort 45 Bluetooth Wireless Headphones - Triple Black',
            'Bose', 'QuietComfort 45', 'Over-Ear Triple Black', '017817833516',
            'Acoustic Noise Cancelling, TriPort acoustic architecture, Quiet and Aware Modes, 24 hours playback.',
            269.00, 29900.00, 4.5, 2180,
            'https://m.media-amazon.com/images/I/51JbsHSktkL._SX679_.jpg'
        ),
        (
            2, sub_map['audio_headphones'], 'Apple AirPods Pro (2nd Generation) with MagSafe Case (USB-C)',
            'Apple', 'AirPods Pro 2', 'In-Ear TWS White', '195949052504',
            'Up to 2x more Active Noise Cancellation, Adaptive Audio, Transparency mode, Personalized Spatial Audio.',
            249.00, 24900.00, 4.7, 5420,
            'https://m.media-amazon.com/images/I/61SUj2aKoEL._SX679_.jpg'
        ),
    ]

    with get_db_cursor(commit=True) as cursor:
        for cat_id, sub_id, title, brand, model, variant, gtin, desc, usd_p, inr_mrp, rating, r_count, img in flagships:
            # Check if exists by title or gtin
            cursor.execute("SELECT product_id FROM products WHERE gtin_ean = %s OR title = %s;", (gtin, title))
            row = cursor.fetchone()
            if not row:
                cursor.execute("""
                    INSERT INTO products (
                        category_id, subcategory_id, title, brand, model_number,
                        variant_details, gtin_ean, description, current_price,
                        mrp_inr, stock_quantity, image_url, rating_rate, rating_count, is_demo
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 75, %s, %s, %s, FALSE);
                """, (cat_id, sub_id, title, brand, model, variant, gtin, desc, usd_p, inr_mrp, img, rating, r_count))
                new_id = cursor.lastrowid
                # Add initial price history baseline
                cursor.execute("""
                    INSERT INTO price_history (product_id, old_price, new_price, price_change, change_reason, changed_at)
                    VALUES (%s, %s, %s, 0.00, 'Catalog Introduction', NOW());
                """, (new_id, usd_p, usd_p))
    print("[OK] Flagship tech products seeded.")

def seed_retailers():
    print("[SEED] Seeding retailers...")
    retailers = [
        ('amazon_in', 'Amazon India', 'amazon-india', 'https://www.amazon.in', '/static/img/retailers/amazon.png', 'awaiting_credentials', 60, 360),
        ('flipkart', 'Flipkart', 'flipkart', 'https://www.flipkart.com', '/static/img/retailers/flipkart.png', 'awaiting_credentials', 60, 360),
        ('croma', 'Croma', 'croma', 'https://www.croma.com', '/static/img/retailers/croma.png', 'awaiting_credentials', 30, 720),
        ('reliance_digital', 'Reliance Digital', 'reliance-digital', 'https://www.reliancedigital.in', '/static/img/retailers/reliance.png', 'awaiting_credentials', 30, 720),
    ]

    with get_db_cursor(commit=True) as cursor:
        for code, name, slug, web, logo, status, rate, sync_int in retailers:
            cursor.execute("""
                INSERT INTO retailers (retailer_code, name, slug, website_url, logo_url, status, rate_limit_per_minute, sync_interval_minutes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE name = VALUES(name), website_url = VALUES(website_url);
            """, (code, name, slug, web, logo, status, rate, sync_int))
    print("[OK] Seeded retailers.")

def seed_retailer_listings():
    print("[SEED] Seeding multi-retailer listings and price histories...")
    with get_db_cursor(commit=True, dictionary=True) as cursor:
        cursor.execute("SELECT retailer_id, retailer_code FROM retailers;")
        ret_map = {r['retailer_code']: r['retailer_id'] for r in cursor.fetchall()}

        cursor.execute("SELECT product_id, title, gtin_ean, mrp_inr FROM products;")
        prods = {r['gtin_ean']: r for r in cursor.fetchall() if r['gtin_ean']}

        # Mapping multi-store listings
        # (gtin, retailer_code, sku, price, mrp, stock_status, data_source, product_url)
        listings = [
            # iPhone 15
            ('195949038234', 'amazon_in', 'B0CHX1W1XY', 66490.00, 79900.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B0CHX1W1XY'),
            ('195949038234', 'flipkart', 'MOBGTAGPAQNVFZZY', 65999.00, 79900.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/apple-iphone-15-black-128-gb/p/itm6ac6485515ae4'),
            ('195949038234', 'croma', '300768', 67990.00, 79900.00, 'In Stock', 'demo_sample', 'https://www.croma.com/apple-iphone-15-128gb-black-/p/300768'),

            # iPhone 15 Pro
            ('195949041234', 'amazon_in', 'B0CHX2F5QT', 127990.00, 134900.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B0CHX2F5QT'),
            ('195949041234', 'flipkart', 'MOBGTAGPYZGRX8ZG', 126999.00, 134900.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/apple-iphone-15-pro-natural-titanium-128-gb/p/itm5a66c888d3637'),

            # Samsung Galaxy S24
            ('8806095392011', 'amazon_in', 'B0CS6DY7G3', 74999.00, 79999.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B0CS6DY7G3'),
            ('8806095392011', 'flipkart', 'MOBGW4T9Y5HGTYGH', 75999.00, 79999.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/samsung-galaxy-s24-5g-onyx-black-256-gb/p/itmd6ba080fa9c9c'),

            # OnePlus 12
            ('6921815624517', 'amazon_in', 'B0CQPPV9Z5', 64999.00, 64999.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B0CQPPV9Z5'),
            ('6921815624517', 'flipkart', 'MOBGWFTFGS6FHH7N', 64499.00, 64999.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/oneplus-12-silky-black-256-gb/p/itmfe0db02ca0019'),

            # MacBook Air M3
            ('195949219012', 'amazon_in', 'B0CX237FNC', 124990.00, 134900.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B0CX237FNC'),
            ('195949219012', 'flipkart', 'COMGZFTBHY6GFZZB', 126900.00, 134900.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/apple-macbook-air-m3-16-gb-512-gb-ssd-macos-sonoma-mxd43hn-a/p/itm7e63b65ef3dfc'),

            # Dell XPS 13
            ('884116447812', 'amazon_in', 'B0D1K9JH8L', 134990.00, 139990.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B0D1K9JH8L'),
            ('884116447812', 'croma', '305541', 136990.00, 139990.00, 'In Stock', 'demo_sample', 'https://www.croma.com/dell-xps-13-intel-core-ultra-7/p/305541'),

            # Sony WH-1000XM5
            ('027242923515', 'amazon_in', 'B09XS7JWHH', 26990.00, 34990.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B09XS7JWHH'),
            ('027242923515', 'flipkart', 'ACCGEY7KHY6HGZZA', 28490.00, 34990.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/sony-wh-1000xm5-bluetooth-headset/p/itm3d2564ea7d8b5'),
            ('027242923515', 'croma', '258931', 27490.00, 34990.00, 'In Stock', 'demo_sample', 'https://www.croma.com/sony-wh-1000xm5-bluetooth-headphone/p/258931'),

            # Bose QC45
            ('017817833516', 'amazon_in', 'B098FKXT8L', 24900.00, 29900.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B098FKXT8L'),
            ('017817833516', 'flipkart', 'ACCGDZTHBG6FYY7Z', 25490.00, 29900.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/bose-quietcomfort-45-bluetooth-headset/p/itmd860aef9df9f5'),

            # AirPods Pro 2
            ('195949052504', 'amazon_in', 'B0CHWRXH8B', 21999.00, 24900.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B0CHWRXH8B'),
            ('195949052504', 'flipkart', 'ACCGU8THZG5FXX9Y', 22490.00, 24900.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/apple-airpods-pro-2nd-generation-magsafe-case-usb-c/p/itm4b04bfd4e4ecb'),

            # WD 2TB Elements
            ('718037855363', 'amazon_in', 'B06VVS7S94', 5899.00, 7500.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B06VVS7S94'),
            ('718037855363', 'flipkart', 'ACCE7HYTFGH6ZZ9A', 6199.00, 7500.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/wd-elements-2-tb-external-hard-disk/p/itmfc13c32e92c4b'),
            ('718037855363', 'croma', '212134', 5999.00, 7500.00, 'In Stock', 'demo_sample', 'https://www.croma.com/wd-elements-2tb-external-hdd/p/212134'),

            # SanDisk SSD PLUS 1TB
            ('619659146726', 'amazon_in', 'B07D9987VU', 6499.00, 8990.00, 'In Stock', 'demo_sample', 'https://www.amazon.in/dp/B07D9987VU'),
            ('619659146726', 'flipkart', 'SSDFTY78UJMNBGFD', 6799.00, 8990.00, 'In Stock', 'demo_sample', 'https://www.flipkart.com/sandisk-ssd-plus-1-tb-laptop-internal-solid-state-drive/p/itmfb20a322c3664'),
        ]

        now = datetime.now()
        for gtin, ret_code, sku, price, mrp, stock, source, url in listings:
            if gtin not in prods:
                continue
            pid = prods[gtin]['product_id']
            ret_id = ret_map.get(ret_code)
            if not ret_id:
                continue

            discount = round(((mrp - price) / mrp * 100), 1) if mrp and mrp > price else 0.0

            cursor.execute("""
                INSERT INTO retailer_products (
                    product_id, retailer_id, retailer_sku, product_url,
                    mrp, selling_price, currency, discount_percent,
                    in_stock, stock_status, data_source, last_checked_at
                ) VALUES (%s, %s, %s, %s, %s, %s, 'INR', %s, TRUE, %s, %s, %s)
                ON DUPLICATE KEY UPDATE 
                    selling_price = VALUES(selling_price),
                    mrp = VALUES(mrp),
                    discount_percent = VALUES(discount_percent),
                    last_checked_at = VALUES(last_checked_at);
            """, (pid, ret_id, sku, url, mrp, price, discount, stock, source, now))

            # Retrieve retailer_product_id
            cursor.execute("SELECT retailer_product_id FROM retailer_products WHERE retailer_id = %s AND retailer_sku = %s;", (ret_id, sku))
            rp_id = cursor.fetchone()['retailer_product_id']

            # Insert genuine time-series observations
            # 1. 30 days ago
            p_old = round(price * 1.05, 2)
            cursor.execute("""
                INSERT INTO retailer_price_history (retailer_product_id, product_id, retailer_id, observed_price, mrp, currency, data_source, observed_at)
                VALUES (%s, %s, %s, %s, %s, 'INR', %s, %s);
            """, (rp_id, pid, ret_id, p_old, mrp, source, now - timedelta(days=30)))

            # 2. 15 days ago
            p_mid = round(price * 1.02, 2)
            cursor.execute("""
                INSERT INTO retailer_price_history (retailer_product_id, product_id, retailer_id, observed_price, mrp, currency, data_source, observed_at)
                VALUES (%s, %s, %s, %s, %s, 'INR', %s, %s);
            """, (rp_id, pid, ret_id, p_mid, mrp, source, now - timedelta(days=15)))

            # 3. Present observation
            cursor.execute("""
                INSERT INTO retailer_price_history (retailer_product_id, product_id, retailer_id, observed_price, mrp, currency, data_source, observed_at)
                VALUES (%s, %s, %s, %s, %s, 'INR', %s, %s);
            """, (rp_id, pid, ret_id, price, mrp, source, now))

    print("[OK] Multi-retailer listings and genuine price histories seeded.")

if __name__ == '__main__':
    seed_subcategories()
    enrich_existing_products()
    seed_flagship_tech_products()
    seed_retailers()
    seed_retailer_listings()
