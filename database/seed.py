import os
import sys
import requests
from datetime import datetime
from werkzeug.security import generate_password_hash

# Ensure project root is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from database.db import get_connection

FAKE_STORE_API_URL = "https://fakestoreapi.com/products"

# Fallback dataset in case external network request fails or is offline
FALLBACK_PRODUCTS = [
    {
        "id": 1,
        "title": "Fjallraven - Foldsack No. 1 Backpack, Fits 15 Laptops",
        "price": 109.95,
        "description": "Your perfect pack for everyday use and walks in the forest. Stash your laptop (up to 15 inches) in the padded sleeve, your everyday",
        "category": "men's clothing",
        "image": "https://fakestoreapi.com/img/81fPKd-2AYL._AC_SL1500_.jpg",
        "rating": {"rate": 3.9, "count": 120}
    },
    {
        "id": 2,
        "title": "Mens Casual Premium Slim Fit T-Shirts",
        "price": 22.3,
        "description": "Slim-fitting style, contrast raglan long sleeve, three-button henley placket, light weight & soft fabric for breathable and comfortable wearing.",
        "category": "men's clothing",
        "image": "https://fakestoreapi.com/img/71-3HjGNDUL._AC_SY879._SX._UX._SY._UT_.jpg",
        "rating": {"rate": 4.1, "count": 259}
    },
    {
        "id": 3,
        "title": "Mens Cotton Jacket",
        "price": 55.99,
        "description": "great outerwear jackets for Spring/Autumn/Winter, suitable for many occasions, such as working, hiking, camping, mountain/rock climbing, cycling, traveling.",
        "category": "men's clothing",
        "image": "https://fakestoreapi.com/img/71li-ujtlUL._AC_UX679_.jpg",
        "rating": {"rate": 4.7, "count": 500}
    },
    {
        "id": 4,
        "title": "Mens Casual Slim Fit",
        "price": 15.99,
        "description": "The color could be slightly different between on the screen and in practice. / Please note that body builds vary by person, therefore, detailed size information should be reviewed below on the product description.",
        "category": "men's clothing",
        "image": "https://fakestoreapi.com/img/71YXzeOuslL._AC_UY879_.jpg",
        "rating": {"rate": 2.1, "count": 430}
    },
    {
        "id": 5,
        "title": "John Hardy Women's Legends Naga Gold & Silver Dragon Station Chain Bracelet",
        "price": 695.0,
        "description": "From our Legends Collection, the Naga was inspired by the mythical water dragon that protects the ocean's pearl. Wear facing inward to be bestowed with love and abundance, or outward for protection.",
        "category": "jewelery",
        "image": "https://fakestoreapi.com/img/71pWzhdJNwL._AC_UL640_QL65_ML3_.jpg",
        "rating": {"rate": 4.6, "count": 400}
    },
    {
        "id": 6,
        "title": "Solid Gold Petite Micropave",
        "price": 168.0,
        "description": "Satisfaction Guaranteed. Return or exchange any order within 30 days. Designed and sold by Hafeez Center in the United States. Satisfaction Guaranteed. Return or exchange any order within 30 days.",
        "category": "jewelery",
        "image": "https://fakestoreapi.com/img/61sbMiUnoGL._AC_UL640_QL65_ML3_.jpg",
        "rating": {"rate": 3.9, "count": 70}
    },
    {
        "id": 7,
        "title": "White Gold Plated Princess",
        "price": 9.99,
        "description": "Classic Created Wedding Engagement Solitaire Diamond Promise Ring for Her. Gifts to spoil your love more for Engagement, Wedding, Anniversary, Valentine's Day...",
        "category": "jewelery",
        "image": "https://fakestoreapi.com/img/71YAIFU48IL._AC_UL640_QL65_ML3_.jpg",
        "rating": {"rate": 3.0, "count": 400}
    },
    {
        "id": 8,
        "title": "Pierced Owl Rose Gold Plated Stainless Steel Double",
        "price": 10.99,
        "description": "Rose Gold Plated Double Flared Tunnel Plug Earrings. Made of 316L Stainless Steel",
        "category": "jewelery",
        "image": "https://fakestoreapi.com/img/51UDEzMJVpL._AC_UL640_QL65_ML3_.jpg",
        "rating": {"rate": 1.9, "count": 100}
    },
    {
        "id": 9,
        "title": "WD 2TB Elements Portable External Hard Drive - USB 3.0",
        "price": 64.0,
        "description": "USB 3.0 and USB 2.0 Compatibility Fast data transfers Improve PC Performance High Capacity; Compatibility Formatted NTFS for Windows 10, Windows 8.1, Windows 7",
        "category": "electronics",
        "image": "https://fakestoreapi.com/img/61IBBVJvSDL._AC_SY879_.jpg",
        "rating": {"rate": 3.3, "count": 203}
    },
    {
        "id": 10,
        "title": "SanDisk SSD PLUS 1TB Internal SSD - SATA III 6 Gb/s",
        "price": 109.0,
        "description": "Easy upgrade for faster boot up, shutdown, application load and response (As compared to 5400 RPM SATA 2.5” hard drive; Based on published specifications and internal benchmarking tests using PCMark vantage scores)",
        "category": "electronics",
        "image": "https://fakestoreapi.com/img/61U7T1koQqL._AC_SX679_.jpg",
        "rating": {"rate": 2.9, "count": 470}
    },
    {
        "id": 11,
        "title": "Silicon Power 256GB SSD 3D NAND A55 SLC Cache Performance Boost SATA III 2.5",
        "price": 109.0,
        "description": "3D NAND flash are applied to deliver high transfer speeds Remarkable transfer speeds that enable faster bootup and improved overall system performance. The advanced SLC Cache Technology allows performance boost and longer lifespan",
        "category": "electronics",
        "image": "https://fakestoreapi.com/img/71kWymZ+c+L._AC_SX679_.jpg",
        "rating": {"rate": 4.8, "count": 319}
    },
    {
        "id": 12,
        "title": "WD 4TB Gaming Drive Works with Playstation 4 Portable External Hard Drive",
        "price": 114.0,
        "description": "Expand your PS4 gaming experience, Play anywhere Fast and easy, setup Sleek design with high capacity, 3-year manufacturer's limited warranty",
        "category": "electronics",
        "image": "https://fakestoreapi.com/img/61mtL65D4cL._AC_SX679_.jpg",
        "rating": {"rate": 4.8, "count": 400}
    },
    {
        "id": 13,
        "title": "Acer SB220Q bi 21.5 inches Full HD (1920 x 1080) IPS Ultra-Thin",
        "price": 599.0,
        "description": "21. 5 inches Full HD (1920 x 1080) widescreen IPS display And Radeon free Sync technology. No compatibility for VESA Mount Refresh Rate: 75Hz - Using HDMI port Zero-frame design | ultra-thin | 4ms response time | IPS panel",
        "category": "electronics",
        "image": "https://fakestoreapi.com/img/81QpkIctqPL._AC_SX679_.jpg",
        "rating": {"rate": 2.9, "count": 250}
    },
    {
        "id": 14,
        "title": "Samsung 49-Inch CHG90 144Hz Curved Gaming Monitor (LC49HG90DMNXZA) – Super Ultrawide Screen QLED",
        "price": 999.99,
        "description": "49 INCH SUPER ULTRAWIDE 32:9 CURVED GAMING MONITOR with dual 27 inch screen side by side QUANTUM DOT (QLED) TECHNOLOGY, HDR support and factory calibration provides stunningly realistic and accurate color and contrast",
        "category": "electronics",
        "image": "https://fakestoreapi.com/img/81Zt42ioCgL._AC_SX679_.jpg",
        "rating": {"rate": 2.2, "count": 140}
    },
    {
        "id": 15,
        "title": "BIYLACLESEN Women's 3-in-1 Snowboard Jacket Winter Coats",
        "price": 56.99,
        "description": "Note:The Jackets is US standard size, Please choose size as your usual wear Material: 100% Polyester; Detachable Liner Fabric: Warm Fleece. Detachable Functional Liner: Skin Friendly, Lightweigt and Warm.",
        "category": "women's clothing",
        "image": "https://fakestoreapi.com/img/51Y5NI-I5jL._AC_UX679_.jpg",
        "rating": {"rate": 2.6, "count": 235}
    },
    {
        "id": 16,
        "title": "Lock and Love Women's Removable Hooded Faux Leather Moto Biker Jacket",
        "price": 29.95,
        "description": "100% POLYURETHANE(shell) 100% POLYESTER(lining) 75% POLYESTER 25% COTTON (SWEATER), Faux leather material for style and comfort / 2 pockets of front, 2-For-One Hooded denim style faux leather jacket, Button detail on waist",
        "category": "women's clothing",
        "image": "https://fakestoreapi.com/img/81XH0e8fefL._AC_UY879_.jpg",
        "rating": {"rate": 2.9, "count": 340}
    },
    {
        "id": 17,
        "title": "Rain Jacket Women Windbreaker Striped Climbing Raincoats",
        "price": 39.99,
        "description": "Lightweight perfet for trip or casual wear---Long sleeve with hooded, adjustable drawstring waist design. Button and zipper front closure raincoat, fully stripes Lined and The Raincoat has 2 side pockets are a good size to hold all kinds of things",
        "category": "women's clothing",
        "image": "https://fakestoreapi.com/img/71HblAHs5xL._AC_UY879_-2.jpg",
        "rating": {"rate": 3.8, "count": 679}
    },
    {
        "id": 18,
        "title": "MBJ Women's Solid Short Sleeve Boat Neck V",
        "price": 9.85,
        "description": "95% RAYON 5% SPANDEX, Made in USA or Imported, Do Not Bleach, Lightweight fabric with great stretch for comfort, Ribbed on sleeves and neckline / Double stitching on bottom hem",
        "category": "women's clothing",
        "image": "https://fakestoreapi.com/img/71z3kpMAYUL._AC_UY879_.jpg",
        "rating": {"rate": 4.7, "count": 130}
    },
    {
        "id": 19,
        "title": "Opna Women's Short Sleeve Moisture",
        "price": 7.95,
        "description": "100% Polyester, Machine wash, 100% cationic polyester interlock, Machine Wash & Pre Shrunk for a Great Fit, Lightweight, roomy and highly breathable with moisture wicking fabric which helps to keep moisture away",
        "category": "women's clothing",
        "image": "https://fakestoreapi.com/img/51eg55uWmdL._AC_UX679_.jpg",
        "rating": {"rate": 4.5, "count": 146}
    },
    {
        "id": 20,
        "title": "DANVOUY Womens T Shirt Casual Cotton Short",
        "price": 12.99,
        "description": "95%Cotton,5%Spandex, Features: Casual, Short Sleeve, Letter Print,V-Neck,Fashion Tees, The fabric is soft and has some stretch. Occasion: Casual/Office/Beach/School/Home/Street. Season: Spring,Summer,Autumn,Winter.",
        "category": "women's clothing",
        "image": "https://fakestoreapi.com/img/61pHAEJ4NML._AC_UX679_.jpg",
        "rating": {"rate": 3.6, "count": 145}
    }
]

def slugify(text):
    """Simple slug generator for category slugs."""
    import re
    text = text.lower().strip()
    text = re.sub(r'[^\w\s-]', '', text)
    return re.sub(r'[-\s]+', '-', text)

def fetch_fake_store_products():
    """Fetches catalog items from Fake Store API or returns fallback on network error."""
    try:
        print("[INFO] Fetching live products from Fake Store API (https://fakestoreapi.com/products)...")
        response = requests.get(FAKE_STORE_API_URL, timeout=8)
        if response.status_code == 200:
            data = response.json()
            if isinstance(data, list) and len(data) > 0:
                print(f"[OK] Successfully fetched {len(data)} products from API.")
                return data
    except Exception as e:
        print(f"[WARN] Failed to fetch from external API ({e}). Using bundled fallback dataset.")
    return FALLBACK_PRODUCTS

def seed_categories(cursor, products_data):
    """Extracts and inserts normalized categories."""
    print("[INFO] Seeding categories...")
    category_map = {}
    unique_categories = set(p['category'] for p in products_data)

    category_descriptions = {
        "men's clothing": "Contemporary and classic apparel, outerwear, and essentials for men.",
        "women's clothing": "Trendy and elegant dresses, jackets, activewear, and tops for women.",
        "jewelery": "Fine precious metal and handcrafted jewelry, rings, necklaces, and bracelets.",
        "electronics": "High-performance tech gadgets, monitors, storage drives, and computing peripherals."
    }

    for cat_name in unique_categories:
        slug = slugify(cat_name)
        desc = category_descriptions.get(cat_name, f"All products in {cat_name}")
        cursor.execute("""
            INSERT INTO categories (name, slug, description)
            VALUES (%s, %s, %s)
            ON DUPLICATE KEY UPDATE description = VALUES(description);
        """, (cat_name, slug, desc))

    # Retrieve mapped IDs
    cursor.execute("SELECT category_id, name FROM categories;")
    for row in cursor.fetchall():
        if isinstance(row, dict):
            category_map[row['name']] = row['category_id']
        else:
            category_map[row[1]] = row[0]

    print(f"[OK] Seeded {len(category_map)} categories.")
    return category_map

def seed_products(cursor, products_data, category_map):
    """Inserts products into products table and records initial baseline listing in price_history."""
    print("[INFO] Seeding products from Fake Store API...")

    for item in products_data:
        cat_id = category_map[item['category']]
        title = item['title']
        desc = item['description']
        price = float(item['price'])
        img = item['image']
        rating_rate = float(item.get('rating', {}).get('rate', 4.0))
        rating_count = int(item.get('rating', {}).get('count', 50))
        stock_qty = 50  # Clean default inventory

        # Check if product with this title already exists
        cursor.execute("SELECT product_id FROM products WHERE title = %s;", (title,))
        existing_row = cursor.fetchone()

        if existing_row:
            product_id = existing_row['product_id'] if isinstance(existing_row, dict) else existing_row[0]
            cursor.execute("""
                UPDATE products
                SET category_id = %s, description = %s, current_price = %s,
                    image_url = %s, rating_rate = %s, rating_count = %s, is_demo = TRUE
                WHERE product_id = %s;
            """, (cat_id, desc, price, img, rating_rate, rating_count, product_id))
        else:
            cursor.execute("""
                INSERT INTO products (
                    category_id, title, description, current_price,
                    stock_quantity, image_url, rating_rate, rating_count, is_demo
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, TRUE);
            """, (cat_id, title, desc, price, stock_qty, img, rating_rate, rating_count))
            product_id = cursor.lastrowid

        # Record initial baseline listing price in price_history if no history exists for this product
        if product_id:
            cursor.execute("SELECT COUNT(*) AS c FROM price_history WHERE product_id = %s;", (product_id,))
            hist_row = cursor.fetchone()
            hist_count = hist_row['c'] if isinstance(hist_row, dict) else hist_row[0]
            if hist_count == 0:
                cursor.execute("""
                    INSERT INTO price_history (
                        product_id, old_price, new_price, price_change, change_reason, changed_at
                    ) VALUES (%s, %s, %s, %s, %s, %s);
                """, (product_id, price, price, 0.00, "Initial Catalog Listing", datetime.now()))

    cursor.execute("SELECT product_id, title, current_price FROM products;")
    products_db = cursor.fetchall()
    print(f"[OK] Seeded {len(products_db)} products into database.")
    return products_db

def seed_customers_and_admin(cursor):
    """Inserts an administrator account and initial customer accounts with hashed passwords."""
    print("[INFO] Seeding initial admin and customer accounts...")
    users = [
        ("System Administrator", "admin@shopscope.com", "admin123", "+1-800-555-0199", "ShopScope HQ, Suite 400, New York, NY", "admin"),
        ("Alex Turner", "alex@example.com", "alex123", "+1-555-0123", "742 Evergreen Terrace, Springfield, OR", "customer"),
        ("Priya Sharma", "priya@example.com", "priya123", "+1-555-0145", "104 Victoria Lane, San Jose, CA", "customer"),
        ("Rahul Verma", "rahul@example.com", "rahul123", "+1-555-0167", "500 Lakeview Blvd, Austin, TX", "customer")
    ]

    for full_name, email, plain_pw, phone, addr, role in users:
        pw_hash = generate_password_hash(plain_pw)
        cursor.execute("""
            INSERT INTO customers (full_name, email, password_hash, phone, address, role)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                full_name = VALUES(full_name),
                address = VALUES(address),
                role = VALUES(role);
        """, (full_name, email, pw_hash, phone, addr, role))

    cursor.execute("SELECT COUNT(*) FROM customers;")
    total_customers = cursor.fetchone()[0]
    print(f"[OK] Seeded initial accounts. Total accounts in database: {total_customers}.")

def run_seeder():
    """Main ETL and seeding runner."""
    print("=" * 60)
    print("ShopScope ETL & Data Seeder")
    print("=" * 60)
    conn = get_connection(include_db=True)
    cursor = conn.cursor()

    try:
        products_data = fetch_fake_store_products()
        category_map = seed_categories(cursor, products_data)
        products_db = seed_products(cursor, products_data, category_map)
        seed_customers_and_admin(cursor)

        conn.commit()
        print("\n[SUCCESS] Product extraction and seeding completed successfully!")
    except Exception as e:
        conn.rollback()
        print(f"\n[ERROR] Seeding failed: {e}")
        raise e
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    run_seeder()
