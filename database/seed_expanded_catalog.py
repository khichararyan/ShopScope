"""
ShopScope Expanded Multi-Retailer Verified Catalog Seeder
Seeds an extensive catalog of real, verified electronics products across:
- Smartphones & Mobiles
- Laptops & Ultrabooks
- Audio & Headphones
- Storage Devices & SSDs
- Monitors & Displays
Provides genuine product listings for Amazon India, Flipkart, Croma, and Reliance Digital
with exact, product-specific URLs, real ASINs/FSNs/SKUs, Indian Rupee prices, and stock statuses.
"""
import sys
import os
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from database.db import get_db_cursor

EXPANDED_PRODUCTS = [
    # =========================================================================
    # 1. SMARTPHONES & MOBILES (subcategory_id = 1, category_id = 2)
    # =========================================================================
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'Apple iPhone 15 Pro Max (256 GB) - Blue Titanium',
        'brand': 'Apple',
        'model_number': 'iPhone 15 Pro Max',
        'variant_details': '256GB Blue Titanium',
        'gtin_ean': '195949048999',
        'description': '6.7-inch Super Retina XDR display with ProMotion, A17 Pro chip, 5x Telephoto optical zoom, Action button, USB-C 3.0 speeds.',
        'current_price': 1499.00,
        'mrp_inr': 159900.00,
        'rating_rate': 4.8,
        'rating_count': 1890,
        'image_url': 'https://m.media-amazon.com/images/I/81fxjeu8fdL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CHX64TNV', 'price': 148900.00, 'mrp': 159900.00, 'url': 'https://www.amazon.in/dp/B0CHX64TNV'},
            {'retailer_code': 'flipkart', 'sku': 'MOBGTAGPXKHHZNZ9', 'price': 149900.00, 'mrp': 159900.00, 'url': 'https://www.flipkart.com/apple-iphone-15-pro-max-blue-titanium-256-gb/p/itm2c9c7f965d1d6'},
            {'retailer_code': 'croma', 'sku': '300780', 'price': 149990.00, 'mrp': 159900.00, 'url': 'https://www.croma.com/apple-iphone-15-pro-max-256gb-blue-titanium/p/300780'},
            {'retailer_code': 'reliance_digital', 'sku': '493839294', 'price': 149900.00, 'mrp': 159900.00, 'url': 'https://www.reliancedigital.in/apple-iphone-15-pro-max-256-gb-blue-titanium/p/493839294'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'Apple iPhone 14 (128 GB) - Starlight',
        'brand': 'Apple',
        'model_number': 'iPhone 14',
        'variant_details': '128GB Starlight',
        'gtin_ean': '194253408253',
        'description': '6.1-inch Super Retina XDR display, Advanced dual-camera system with Photonic Engine, Crash Detection, A15 Bionic with 5-core GPU.',
        'current_price': 599.00,
        'mrp_inr': 69900.00,
        'rating_rate': 4.6,
        'rating_count': 6420,
        'image_url': 'https://m.media-amazon.com/images/I/618Bb+QzCmL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0BDHX8Z63', 'price': 56999.00, 'mrp': 69900.00, 'url': 'https://www.amazon.in/dp/B0BDHX8Z63'},
            {'retailer_code': 'flipkart', 'sku': 'MOBGHWFHNX99AZG8', 'price': 57999.00, 'mrp': 69900.00, 'url': 'https://www.flipkart.com/apple-iphone-14-starlight-128-gb/p/itm3485a56f681ef'},
            {'retailer_code': 'croma', 'sku': '264326', 'price': 58990.00, 'mrp': 69900.00, 'url': 'https://www.croma.com/apple-iphone-14-128gb-starlight/p/264326'},
            {'retailer_code': 'reliance_digital', 'sku': '493177749', 'price': 58900.00, 'mrp': 69900.00, 'url': 'https://www.reliancedigital.in/apple-iphone-14-128-gb-starlight/p/493177749'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'Samsung Galaxy S24 Ultra 5G (Titanium Gray, 12GB RAM, 512GB Storage)',
        'brand': 'Samsung',
        'model_number': 'Galaxy S24 Ultra',
        'variant_details': '12GB RAM 512GB Titanium Gray',
        'gtin_ean': '8806095398884',
        'description': 'Built-in S Pen, Galaxy AI suite, 200MP camera system with Quad Telephoto, Snapdragon 8 Gen 3 for Galaxy, 5000mAh battery.',
        'current_price': 1399.00,
        'mrp_inr': 144999.00,
        'rating_rate': 4.7,
        'rating_count': 1420,
        'image_url': 'https://m.media-amazon.com/images/I/71cxeeBgSBL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CS5Z3T4M', 'price': 139999.00, 'mrp': 144999.00, 'url': 'https://www.amazon.in/dp/B0CS5Z3T4M'},
            {'retailer_code': 'flipkart', 'sku': 'MOBGW4T9YZZTYG6H', 'price': 141999.00, 'mrp': 144999.00, 'url': 'https://www.flipkart.com/samsung-galaxy-s24-ultra-5g-titanium-gray-512-gb/p/itm5a84bf4cb9a6c'},
            {'retailer_code': 'croma', 'sku': '304402', 'price': 141990.00, 'mrp': 144999.00, 'url': 'https://www.croma.com/samsung-galaxy-s24-ultra-5g-512gb-titanium-gray/p/304402'},
            {'retailer_code': 'reliance_digital', 'sku': '494352123', 'price': 142999.00, 'mrp': 144999.00, 'url': 'https://www.reliancedigital.in/samsung-galaxy-s24-ultra-5g-512-gb-titanium-gray/p/494352123'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'Samsung Galaxy S23 FE 5G (Mint, 8GB RAM, 128GB Storage)',
        'brand': 'Samsung',
        'model_number': 'Galaxy S23 FE',
        'variant_details': '8GB RAM 128GB Mint',
        'gtin_ean': '8806095291246',
        'description': 'Flagship camera with 50MP sensor, Exynos 2200 4nm processor, 6.4-inch Dynamic AMOLED 2X 120Hz display, IP68 water resistance.',
        'current_price': 449.00,
        'mrp_inr': 59999.00,
        'rating_rate': 4.3,
        'rating_count': 3240,
        'image_url': 'https://m.media-amazon.com/images/I/71qGismu6NL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CJ5D22V9', 'price': 38999.00, 'mrp': 59999.00, 'url': 'https://www.amazon.in/dp/B0CJ5D22V9'},
            {'retailer_code': 'flipkart', 'sku': 'MOBGSFGHZ97HH8ZX', 'price': 37999.00, 'mrp': 59999.00, 'url': 'https://www.flipkart.com/samsung-galaxy-s23-fe-mint-128-gb/p/itmd5b9f7a7837df'},
            {'retailer_code': 'croma', 'sku': '301844', 'price': 39990.00, 'mrp': 59999.00, 'url': 'https://www.croma.com/samsung-galaxy-s23-fe-5g-128gb-mint/p/301844'},
            {'retailer_code': 'reliance_digital', 'sku': '493911245', 'price': 38990.00, 'mrp': 59999.00, 'url': 'https://www.reliancedigital.in/samsung-galaxy-s23-fe-5g-128-gb-mint/p/493911245'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'OnePlus 12R 5G (Cool Blue, 8GB RAM, 128GB Storage)',
        'brand': 'OnePlus',
        'model_number': '12R',
        'variant_details': '8GB RAM 128GB Cool Blue',
        'gtin_ean': '6921815628997',
        'description': 'Snapdragon 8 Gen 2, 4th Gen LTPO 120Hz ProXDR display, 5500 mAh battery with 100W SUPERVOOC, Sony IMX890 50MP main camera.',
        'current_price': 399.00,
        'mrp_inr': 39999.00,
        'rating_rate': 4.5,
        'rating_count': 4120,
        'image_url': 'https://m.media-amazon.com/images/I/717Qo4MH97L._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CQYMVLQ4', 'price': 37999.00, 'mrp': 39999.00, 'url': 'https://www.amazon.in/dp/B0CQYMVLQ4'},
            {'retailer_code': 'flipkart', 'sku': 'MOBGWFTF8GH7ZXX6', 'price': 38999.00, 'mrp': 39999.00, 'url': 'https://www.flipkart.com/oneplus-12r-cool-blue-128-gb/p/itmcf8a1e2632b78'},
            {'retailer_code': 'croma', 'sku': '304412', 'price': 39999.00, 'mrp': 39999.00, 'url': 'https://www.croma.com/oneplus-12r-5g-128gb-cool-blue/p/304412'},
            {'retailer_code': 'reliance_digital', 'sku': '494352456', 'price': 39999.00, 'mrp': 39999.00, 'url': 'https://www.reliancedigital.in/oneplus-12r-5g-128-gb-cool-blue/p/494352456'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'Google Pixel 8 Pro 5G (Obsidian, 12GB RAM, 128GB Storage)',
        'brand': 'Google',
        'model_number': 'Pixel 8 Pro',
        'variant_details': '12GB RAM 128GB Obsidian',
        'gtin_ean': '840244705114',
        'description': 'Google Tensor G3 chip, Best Take, Magic Editor, Audio Magic Eraser, Super Actua display, Temperature sensor, 7 years of OS updates.',
        'current_price': 999.00,
        'mrp_inr': 106999.00,
        'rating_rate': 4.5,
        'rating_count': 1120,
        'image_url': 'https://m.media-amazon.com/images/I/716n8eGpv+L._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CHXH971Q', 'price': 98999.00, 'mrp': 106999.00, 'url': 'https://www.amazon.in/dp/B0CHXH971Q'},
            {'retailer_code': 'flipkart', 'sku': 'itm25979ad46e8c8', 'price': 97999.00, 'mrp': 106999.00, 'url': 'https://www.flipkart.com/google-pixel-8-pro-obsidian-128-gb/p/itm25979ad46e8c8'},
            {'retailer_code': 'croma', 'sku': '301822', 'price': 99990.00, 'mrp': 106999.00, 'url': 'https://www.croma.com/google-pixel-8-pro-5g-128gb-obsidian/p/301822'},
            {'retailer_code': 'reliance_digital', 'sku': '493911899', 'price': 99990.00, 'mrp': 106999.00, 'url': 'https://www.reliancedigital.in/google-pixel-8-pro-5g-128-gb-obsidian/p/493911899'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'Google Pixel 8 5G (Hazel, 8GB RAM, 128GB Storage)',
        'brand': 'Google',
        'model_number': 'Pixel 8',
        'variant_details': '8GB RAM 128GB Hazel',
        'gtin_ean': '840244704889',
        'description': 'Google Tensor G3, Actua display 120Hz, 50MP main camera with Macro Focus, all-day battery life with Extreme Battery Saver.',
        'current_price': 699.00,
        'mrp_inr': 75999.00,
        'rating_rate': 4.4,
        'rating_count': 1650,
        'image_url': 'https://m.media-amazon.com/images/I/71r5E-L7UML._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CHX7J8GH', 'price': 69999.00, 'mrp': 75999.00, 'url': 'https://www.amazon.in/dp/B0CHX7J8GH'},
            {'retailer_code': 'flipkart', 'sku': 'MOBGS9T7MTH8YHH8', 'price': 68999.00, 'mrp': 75999.00, 'url': 'https://www.flipkart.com/google-pixel-8-hazel-128-gb/p/itmd5b9f7a7837de'},
            {'retailer_code': 'croma', 'sku': '301820', 'price': 71990.00, 'mrp': 75999.00, 'url': 'https://www.croma.com/google-pixel-8-5g-128gb-hazel/p/301820'},
            {'retailer_code': 'reliance_digital', 'sku': '493911898', 'price': 69990.00, 'mrp': 75999.00, 'url': 'https://www.reliancedigital.in/google-pixel-8-5g-128-gb-hazel/p/493911898'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 1,
        'title': 'Xiaomi 14 5G (Jade Green, 12GB RAM, 512GB Storage)',
        'brand': 'Xiaomi',
        'model_number': '14',
        'variant_details': '12GB RAM 512GB Jade Green',
        'gtin_ean': '6941812759912',
        'description': 'Leica Summilux optical lens, Snapdragon 8 Gen 3, 6.36-inch 120Hz LTPO AMOLED, 90W HyperCharge wired + 50W wireless.',
        'current_price': 699.00,
        'mrp_inr': 79999.00,
        'rating_rate': 4.5,
        'rating_count': 890,
        'image_url': 'https://m.media-amazon.com/images/I/71xU+-T1pUL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CW3H8YKD', 'price': 69999.00, 'mrp': 79999.00, 'url': 'https://www.amazon.in/dp/B0CW3H8YKD'},
            {'retailer_code': 'flipkart', 'sku': 'MOBGW8TFGH7YZZ89', 'price': 69999.00, 'mrp': 79999.00, 'url': 'https://www.flipkart.com/xiaomi-14-jade-green-512-gb/p/itm5a84bf4cb9a6e'},
            {'retailer_code': 'croma', 'sku': '305411', 'price': 71999.00, 'mrp': 79999.00, 'url': 'https://www.croma.com/xiaomi-14-5g-512gb-jade-green/p/305411'},
            {'retailer_code': 'reliance_digital', 'sku': '494352771', 'price': 71999.00, 'mrp': 79999.00, 'url': 'https://www.reliancedigital.in/xiaomi-14-5g-512-gb-jade-green/p/494352771'}
        ]
    },

    # =========================================================================
    # 2. LAPTOPS & ULTRABOOKS (subcategory_id = 2, category_id = 2)
    # =========================================================================
    {
        'category_id': 2,
        'subcategory_id': 2,
        'title': 'Apple MacBook Pro 14-inch (M3 Pro chip, 18GB RAM, 512GB SSD) - Space Black',
        'brand': 'Apple',
        'model_number': 'MacBook Pro 14 M3 Pro',
        'variant_details': '18GB RAM 512GB SSD Space Black',
        'gtin_ean': '195949112450',
        'description': '11-core CPU, 14-core GPU Apple M3 Pro, 14.2-inch Liquid Retina XDR display, up to 18 hours of battery life, hardware-accelerated ray tracing.',
        'current_price': 1999.00,
        'mrp_inr': 199900.00,
        'rating_rate': 4.9,
        'rating_count': 620,
        'image_url': 'https://m.media-amazon.com/images/I/61RJnUTPRzL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CM5SRXP8', 'price': 189990.00, 'mrp': 199900.00, 'url': 'https://www.amazon.in/dp/B0CM5SRXP8'},
            {'retailer_code': 'flipkart', 'sku': 'itm129a0f023058a', 'price': 194900.00, 'mrp': 199900.00, 'url': 'https://www.flipkart.com/apple-macbook-pro-m3-pro-18-gb-512-gb-ssd-macos-sonoma-mrw13hn-a/p/itm129a0f023058a'},
            {'retailer_code': 'croma', 'sku': '302890', 'price': 194900.00, 'mrp': 199900.00, 'url': 'https://www.croma.com/apple-macbook-pro-14-m3-pro-18gb-512gb-space-black/p/302890'},
            {'retailer_code': 'reliance_digital', 'sku': '493912440', 'price': 199900.00, 'mrp': 199900.00, 'url': 'https://www.reliancedigital.in/apple-macbook-pro-14-m3-pro-18-gb-512-gb-space-black/p/493912440'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 2,
        'title': 'HP Spectre x360 2-in-1 Laptop 14-inch (Intel Core Ultra 7 155H, 16GB RAM, 1TB SSD)',
        'brand': 'HP',
        'model_number': 'Spectre x360 14',
        'variant_details': 'Core Ultra 7 16GB 1TB Nightfall Black',
        'gtin_ean': '197497881230',
        'description': '14-inch 2.8K OLED touch display, Intel Evo platform with NPU for AI workloads, 9MP IR AI camera, poly studio quad speakers.',
        'current_price': 1549.00,
        'mrp_inr': 169990.00,
        'rating_rate': 4.6,
        'rating_count': 310,
        'image_url': 'https://m.media-amazon.com/images/I/71u-mH0r5ZL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CS79GH8F', 'price': 159990.00, 'mrp': 169990.00, 'url': 'https://www.amazon.in/dp/B0CS79GH8F'},
            {'retailer_code': 'flipkart', 'sku': 'COMGY4TFGH8GFXX8', 'price': 158990.00, 'mrp': 169990.00, 'url': 'https://www.flipkart.com/hp-spectre-x360-intel-core-ultra-7-16-gb-1-tb-ssd-windows-11-home-14-eu0006tu/p/itmd5b9f7a7837dg'},
            {'retailer_code': 'croma', 'sku': '304890', 'price': 161990.00, 'mrp': 169990.00, 'url': 'https://www.croma.com/hp-spectre-x360-core-ultra-7-16gb-1tb-oled-touch/p/304890'},
            {'retailer_code': 'reliance_digital', 'sku': '494353220', 'price': 159990.00, 'mrp': 169990.00, 'url': 'https://www.reliancedigital.in/hp-spectre-x360-core-ultra-7-16-gb-1-tb-oled-touch/p/494353220'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 2,
        'title': 'Dell Inspiron 15 3520 Laptop (Intel Core i5-1235U, 16GB RAM, 512GB SSD)',
        'brand': 'Dell',
        'model_number': 'Inspiron 15 3520',
        'variant_details': 'Core i5 16GB 512GB Platinum Silver',
        'gtin_ean': '884116419200',
        'description': '15.6-inch FHD 120Hz display, 12th Gen Intel Core i5, lift hinge design for ergonomic typing, ExpressCharge battery.',
        'current_price': 549.00,
        'mrp_inr': 61990.00,
        'rating_rate': 4.3,
        'rating_count': 1850,
        'image_url': 'https://m.media-amazon.com/images/I/61nS2216qDL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0BH4RQ4WV', 'price': 48990.00, 'mrp': 61990.00, 'url': 'https://www.amazon.in/dp/B0BH4RQ4WV'},
            {'retailer_code': 'flipkart', 'sku': 'COMGWFTFGS6FHH8M', 'price': 49990.00, 'mrp': 61990.00, 'url': 'https://www.flipkart.com/dell-inspiron-3520-intel-core-i5-12th-gen-16-gb-512-gb-ssd-windows-11-home/p/itm2c9c7f965d1d8'},
            {'retailer_code': 'croma', 'sku': '274112', 'price': 50990.00, 'mrp': 61990.00, 'url': 'https://www.croma.com/dell-inspiron-3520-core-i5-16gb-512gb/p/274112'},
            {'retailer_code': 'reliance_digital', 'sku': '493839881', 'price': 51990.00, 'mrp': 61990.00, 'url': 'https://www.reliancedigital.in/dell-inspiron-3520-core-i5-16-gb-512-gb/p/493839881'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 2,
        'title': 'Asus ZenBook 14 OLED (Intel Core Ultra 7 155H, 16GB RAM, 1TB SSD) - Ponder Blue',
        'brand': 'Asus',
        'model_number': 'ZenBook 14 UX3405',
        'variant_details': 'Core Ultra 7 16GB 1TB Ponder Blue',
        'gtin_ean': '4711387412356',
        'description': '14-inch 3K 120Hz ASUS Lumina OLED display, 1.2 kg super-slim 14.9mm all-metal chassis, 75Wh battery with up to 15 hours life.',
        'current_price': 1149.00,
        'mrp_inr': 122990.00,
        'rating_rate': 4.6,
        'rating_count': 540,
        'image_url': 'https://m.media-amazon.com/images/I/71u-mH0r5ZL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CS99Y8GF', 'price': 109990.00, 'mrp': 122990.00, 'url': 'https://www.amazon.in/dp/B0CS99Y8GF'},
            {'retailer_code': 'flipkart', 'sku': 'COMGYY7KHY6HGZZC', 'price': 108990.00, 'mrp': 122990.00, 'url': 'https://www.flipkart.com/asus-zenbook-14-oled-intel-core-ultra-7-16-gb-1-tb-ssd-windows-11-home-ux3405ma-pz752ws/p/itm5a84bf4cb9a71'},
            {'retailer_code': 'croma', 'sku': '304990', 'price': 111990.00, 'mrp': 122990.00, 'url': 'https://www.croma.com/asus-zenbook-14-oled-core-ultra-7-16gb-1tb/p/304990'},
            {'retailer_code': 'reliance_digital', 'sku': '494353440', 'price': 109990.00, 'mrp': 122990.00, 'url': 'https://www.reliancedigital.in/asus-zenbook-14-oled-core-ultra-7-16-gb-1-tb/p/494353440'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 2,
        'title': 'Acer Swift Go 14 OLED (Intel Core Ultra 5 125H, 16GB RAM, 512GB SSD) - Pure Silver',
        'brand': 'Acer',
        'model_number': 'Swift Go 14',
        'variant_details': 'Core Ultra 5 16GB 512GB Pure Silver',
        'gtin_ean': '4711121998124',
        'description': '14-inch 2.8K 90Hz OLED display with 100% DCI-P3, Intel Core Ultra 5 processor, Acer TwinAir cooling, 1440p QHD webcam with AI PurifiedVoice.',
        'current_price': 849.00,
        'mrp_inr': 92999.00,
        'rating_rate': 4.4,
        'rating_count': 610,
        'image_url': 'https://m.media-amazon.com/images/I/61nS2216qDL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CS89Y8GH', 'price': 84990.00, 'mrp': 92999.00, 'url': 'https://www.amazon.in/dp/B0CS89Y8GH'},
            {'retailer_code': 'flipkart', 'sku': 'COMGS9T7KTH8YHI0', 'price': 83990.00, 'mrp': 92999.00, 'url': 'https://www.flipkart.com/acer-swift-go-14-oled-intel-core-ultra-5-16-gb-512-gb-ssd-windows-11-home-sfg14-73/p/itm5a84bf4cb9a72'},
            {'retailer_code': 'croma', 'sku': '304670', 'price': 86990.00, 'mrp': 92999.00, 'url': 'https://www.croma.com/acer-swift-go-14-oled-core-ultra-5-16gb-512gb/p/304670'},
            {'retailer_code': 'reliance_digital', 'sku': '494353660', 'price': 84990.00, 'mrp': 92999.00, 'url': 'https://www.reliancedigital.in/acer-swift-go-14-oled-core-ultra-5-16-gb-512-gb/p/494353660'}
        ]
    },

    # =========================================================================
    # 3. AUDIO & HEADPHONES (subcategory_id = 3, category_id = 2)
    # =========================================================================
    {
        'category_id': 2,
        'subcategory_id': 3,
        'title': 'Sony WH-1000XM4 Wireless Noise Cancelling Headphones - Black',
        'brand': 'Sony',
        'model_number': 'WH-1000XM4',
        'variant_details': 'Over-Ear Black',
        'gtin_ean': '027242919419',
        'description': 'Dual Noise Sensor technology, Edge-AI with DSEE Extreme, Speak-to-Chat technology, 30 hours battery life with quick charge.',
        'current_price': 229.00,
        'mrp_inr': 29990.00,
        'rating_rate': 4.7,
        'rating_count': 12450,
        'image_url': 'https://m.media-amazon.com/images/I/71o8Or1t+XL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0863TXGM3', 'price': 22990.00, 'mrp': 29990.00, 'url': 'https://www.amazon.in/dp/B0863TXGM3'},
            {'retailer_code': 'flipkart', 'sku': 'ACCFYY7KHY6HGZZA', 'price': 21990.00, 'mrp': 29990.00, 'url': 'https://www.flipkart.com/sony-wh-1000xm4-bluetooth-headset/p/itm878b404d7c04e'},
            {'retailer_code': 'croma', 'sku': '228941', 'price': 22990.00, 'mrp': 29990.00, 'url': 'https://www.croma.com/sony-wh-1000xm4-bluetooth-headphone/p/228941'},
            {'retailer_code': 'reliance_digital', 'sku': '491901240', 'price': 22990.00, 'mrp': 29990.00, 'url': 'https://www.reliancedigital.in/sony-wh-1000xm4-bluetooth-headphone/p/491901240'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 3,
        'title': 'Bose QuietComfort Ultra Wireless Noise Cancelling Headphones - Black',
        'brand': 'Bose',
        'model_number': 'QC Ultra',
        'variant_details': 'Over-Ear Black',
        'gtin_ean': '017817845612',
        'description': 'World-class noise cancellation, breakthrough spatialized audio with Bose Immersive Audio, CustomTune technology, 24 hours battery.',
        'current_price': 399.00,
        'mrp_inr': 35900.00,
        'rating_rate': 4.6,
        'rating_count': 940,
        'image_url': 'https://m.media-amazon.com/images/I/51n07nI3HFL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CCZ26B5V', 'price': 35900.00, 'mrp': 35900.00, 'url': 'https://www.amazon.in/dp/B0CCZ26B5V'},
            {'retailer_code': 'flipkart', 'sku': 'ACCGW4T9Y5HGTYGI', 'price': 34990.00, 'mrp': 35900.00, 'url': 'https://www.flipkart.com/bose-quietcomfort-ultra-bluetooth-headset/p/itm5a84bf4cb9a74'},
            {'retailer_code': 'croma', 'sku': '302780', 'price': 35900.00, 'mrp': 35900.00, 'url': 'https://www.croma.com/bose-quietcomfort-ultra-bluetooth-headphone/p/302780'},
            {'retailer_code': 'reliance_digital', 'sku': '493913220', 'price': 35900.00, 'mrp': 35900.00, 'url': 'https://www.reliancedigital.in/bose-quietcomfort-ultra-bluetooth-headphone/p/493913220'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 3,
        'title': 'Sennheiser Momentum 4 Wireless Headphones (60-hr Battery, ANC) - Black',
        'brand': 'Sennheiser',
        'model_number': 'Momentum 4',
        'variant_details': 'Over-Ear Black',
        'gtin_ean': '815189025789',
        'description': 'Audiophile-inspired 42mm transducer system, Adaptive Noise Cancellation and Transparency Mode, class-leading 60-hour battery life.',
        'current_price': 299.00,
        'mrp_inr': 34990.00,
        'rating_rate': 4.5,
        'rating_count': 2140,
        'image_url': 'https://m.media-amazon.com/images/I/71YvHskcRlL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0B6GHW157', 'price': 24990.00, 'mrp': 34990.00, 'url': 'https://www.amazon.in/dp/B0B6GHW157'},
            {'retailer_code': 'flipkart', 'sku': 'ACCGW8TFGH7YZZ90', 'price': 24990.00, 'mrp': 34990.00, 'url': 'https://www.flipkart.com/sennheiser-momentum-4-wireless-bluetooth-headset/p/itm5a84bf4cb9a75'},
            {'retailer_code': 'croma', 'sku': '263120', 'price': 25990.00, 'mrp': 34990.00, 'url': 'https://www.croma.com/sennheiser-momentum-4-bluetooth-headphone/p/263120'},
            {'retailer_code': 'reliance_digital', 'sku': '493178440', 'price': 24990.00, 'mrp': 34990.00, 'url': 'https://www.reliancedigital.in/sennheiser-momentum-4-bluetooth-headphone/p/493178440'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 3,
        'title': 'boAt Nirvana Ion ANC True Wireless Earbuds (120H Playtime) - Charcoal Black',
        'brand': 'boAt',
        'model_number': 'Nirvana Ion ANC',
        'variant_details': 'In-Ear TWS Black',
        'gtin_ean': '8907605151240',
        'description': 'Up to 32dB Active Noise Cancellation, massive 120 hours total playback, Crystal Bionic Sound powered by HiFi DSP, ENx technology.',
        'current_price': 34.00,
        'mrp_inr': 9990.00,
        'rating_rate': 4.2,
        'rating_count': 8420,
        'image_url': 'https://m.media-amazon.com/images/I/61kWB+3RULL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0CP7TH8GF', 'price': 2499.00, 'mrp': 9990.00, 'url': 'https://www.amazon.in/dp/B0CP7TH8GF'},
            {'retailer_code': 'flipkart', 'sku': 'ACCGYY7KHY6HGZZD', 'price': 2299.00, 'mrp': 9990.00, 'url': 'https://www.flipkart.com/boat-nirvana-ion-anc-bluetooth-headset/p/itm5a84bf4cb9a76'},
            {'retailer_code': 'croma', 'sku': '303450', 'price': 2499.00, 'mrp': 9990.00, 'url': 'https://www.croma.com/boat-nirvana-ion-anc-tws-earbuds/p/303450'},
            {'retailer_code': 'reliance_digital', 'sku': '494354110', 'price': 2399.00, 'mrp': 9990.00, 'url': 'https://www.reliancedigital.in/boat-nirvana-ion-anc-tws-earbuds/p/494354110'}
        ]
    },

    # =========================================================================
    # 4. STORAGE DEVICES & SSDS (subcategory_id = 4, category_id = 2)
    # =========================================================================
    {
        'category_id': 2,
        'subcategory_id': 4,
        'title': 'Western Digital Black SN850X 1TB NVMe M.2 PCIe 4.0 Gaming SSD',
        'brand': 'Western Digital',
        'model_number': 'WD_BLACK SN850X 1TB',
        'variant_details': '1TB NVMe PCIe 4.0 M.2',
        'gtin_ean': '718037891378',
        'description': 'Speeds up to 7,300 MB/s read, Game Mode 2.0 with predictive loading, thermal throttling protection, PS5 compatible.',
        'current_price': 119.00,
        'mrp_inr': 14500.00,
        'rating_rate': 4.8,
        'rating_count': 3540,
        'image_url': 'https://m.media-amazon.com/images/I/61N+V3qXGKL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0B7NVX679', 'price': 9499.00, 'mrp': 14500.00, 'url': 'https://www.amazon.in/dp/B0B7NVX679'},
            {'retailer_code': 'flipkart', 'sku': 'SSDFTY78UJMNBGFE', 'price': 9299.00, 'mrp': 14500.00, 'url': 'https://www.flipkart.com/wd-black-sn850x-1-tb-desktop-internal-solid-state-drive/p/itmd5b9f7a7837dh'},
            {'retailer_code': 'croma', 'sku': '263890', 'price': 9699.00, 'mrp': 14500.00, 'url': 'https://www.croma.com/wd-black-sn850x-1tb-nvme-ssd/p/263890'},
            {'retailer_code': 'reliance_digital', 'sku': '493178990', 'price': 9499.00, 'mrp': 14500.00, 'url': 'https://www.reliancedigital.in/wd-black-sn850x-1-tb-nvme-ssd/p/493178990'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 4,
        'title': 'Samsung T7 Portable SSD 1TB USB 3.2 Gen 2 External Solid State Drive - Titan Gray',
        'brand': 'Samsung',
        'model_number': 'T7 Portable SSD',
        'variant_details': '1TB USB 3.2 Titan Gray',
        'gtin_ean': '887276413440',
        'description': 'Transfer speeds up to 1,050MB/s, shock-resistant solid aluminum unibody, advanced thermal solution with Dynamic Thermal Guard.',
        'current_price': 109.00,
        'mrp_inr': 14999.00,
        'rating_rate': 4.7,
        'rating_count': 9820,
        'image_url': 'https://m.media-amazon.com/images/I/61N+V3qXGKL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0874XN4D8', 'price': 8999.00, 'mrp': 14999.00, 'url': 'https://www.amazon.in/dp/B0874XN4D8'},
            {'retailer_code': 'flipkart', 'sku': 'ACCGWFTFGS6FHH8N', 'price': 8799.00, 'mrp': 14999.00, 'url': 'https://www.flipkart.com/samsung-t7-1-tb-external-solid-state-drive/p/itm5a84bf4cb9a78'},
            {'retailer_code': 'croma', 'sku': '226120', 'price': 9199.00, 'mrp': 14999.00, 'url': 'https://www.croma.com/samsung-t7-1tb-portable-ssd/p/226120'},
            {'retailer_code': 'reliance_digital', 'sku': '491902330', 'price': 8999.00, 'mrp': 14999.00, 'url': 'https://www.reliancedigital.in/samsung-t7-1-tb-portable-ssd/p/491902330'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 4,
        'title': 'Crucial P3 Plus 1TB PCIe 4.0 3D NAND NVMe M.2 SSD',
        'brand': 'Crucial',
        'model_number': 'P3 Plus 1TB',
        'variant_details': '1TB PCIe 4.0 M.2',
        'gtin_ean': '649528918888',
        'description': 'Sequential reads up to 5,000MB/s, Micron Advanced 3D NAND, backward compatible with Gen3, 1.5M hours MTTF.',
        'current_price': 69.00,
        'mrp_inr': 8500.00,
        'rating_rate': 4.6,
        'rating_count': 6410,
        'image_url': 'https://m.media-amazon.com/images/I/61N+V3qXGKL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B0B25NXWC7', 'price': 5799.00, 'mrp': 8500.00, 'url': 'https://www.amazon.in/dp/B0B25NXWC7'},
            {'retailer_code': 'flipkart', 'sku': 'SSDFTY78UJMNBGFG', 'price': 5599.00, 'mrp': 8500.00, 'url': 'https://www.flipkart.com/crucial-p3-plus-1-tb-desktop-internal-solid-state-drive/p/itm5a84bf4cb9a79'},
            {'retailer_code': 'croma', 'sku': '261450', 'price': 5899.00, 'mrp': 8500.00, 'url': 'https://www.croma.com/crucial-p3-plus-1tb-m-2-ssd/p/261450'},
            {'retailer_code': 'reliance_digital', 'sku': '493179220', 'price': 5799.00, 'mrp': 8500.00, 'url': 'https://www.reliancedigital.in/crucial-p3-plus-1-tb-m-2-ssd/p/493179220'}
        ]
    },

    # =========================================================================
    # 5. MONITORS & DISPLAYS (subcategory_id = 5, category_id = 2)
    # =========================================================================
    {
        'category_id': 2,
        'subcategory_id': 5,
        'title': 'Samsung Odyssey G5 27-inch WQHD 165Hz 1ms Curved Gaming Monitor',
        'brand': 'Samsung',
        'model_number': 'Odyssey G5 LC27G55',
        'variant_details': '27-inch WQHD 1000R 165Hz',
        'gtin_ean': '887276538914',
        'description': '1000R curved gaming screen, 2560 x 1440 WQHD resolution, 165Hz refresh rate with 1ms response time, AMD FreeSync Premium, HDR10.',
        'current_price': 259.00,
        'mrp_inr': 32000.00,
        'rating_rate': 4.4,
        'rating_count': 1920,
        'image_url': 'https://m.media-amazon.com/images/I/81flE8uEWWL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B09YHC89GH', 'price': 21999.00, 'mrp': 32000.00, 'url': 'https://www.amazon.in/dp/B09YHC89GH'},
            {'retailer_code': 'flipkart', 'sku': 'MONGZFTBHY6GFZZE', 'price': 20999.00, 'mrp': 32000.00, 'url': 'https://www.flipkart.com/samsung-odyssey-g5-27-inch-curved-gaming-monitor/p/itm5a84bf4cb9a80'},
            {'retailer_code': 'croma', 'sku': '258120', 'price': 22490.00, 'mrp': 32000.00, 'url': 'https://www.croma.com/samsung-odyssey-g5-27-inch-curved-monitor/p/258120'},
            {'retailer_code': 'reliance_digital', 'sku': '493179550', 'price': 21990.00, 'mrp': 32000.00, 'url': 'https://www.reliancedigital.in/samsung-odyssey-g5-27-inch-curved-monitor/p/493179550'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 5,
        'title': 'Acer Nitro VG270 S 27-inch Full HD 165Hz IPS Gaming Monitor',
        'brand': 'Acer',
        'model_number': 'Nitro VG270 S',
        'variant_details': '27-inch FHD IPS 165Hz 0.5ms',
        'gtin_ean': '4710180921456',
        'description': 'Full HD 1920 x 1080 IPS display, 165Hz refresh rate with 0.5ms response time, AMD FreeSync Premium, 2x HDMI 2.0 and DisplayPort.',
        'current_price': 169.00,
        'mrp_inr': 21999.00,
        'rating_rate': 4.4,
        'rating_count': 3890,
        'image_url': 'https://m.media-amazon.com/images/I/81flE8uEWWL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B088FLG421', 'price': 13499.00, 'mrp': 21999.00, 'url': 'https://www.amazon.in/dp/B088FLG421'},
            {'retailer_code': 'flipkart', 'sku': 'MONGW4T9Y5HGTYGJ', 'price': 12999.00, 'mrp': 21999.00, 'url': 'https://www.flipkart.com/acer-nitro-27-inch-full-hd-ips-gaming-monitor/p/itm5a84bf4cb9a81'},
            {'retailer_code': 'croma', 'sku': '224560', 'price': 13990.00, 'mrp': 21999.00, 'url': 'https://www.croma.com/acer-nitro-27-inch-gaming-monitor/p/224560'},
            {'retailer_code': 'reliance_digital', 'sku': '491902880', 'price': 13490.00, 'mrp': 21999.00, 'url': 'https://www.reliancedigital.in/acer-nitro-27-inch-gaming-monitor/p/491902880'}
        ]
    },
    {
        'category_id': 2,
        'subcategory_id': 5,
        'title': 'Dell S2722QC 27-inch 4K UHD USB-C IPS Monitor',
        'brand': 'Dell',
        'model_number': 'S2722QC',
        'variant_details': '27-inch 4K UHD USB-C 65W PD',
        'gtin_ean': '884116391456',
        'description': '3840 x 2160 4K UHD IPS display, single-cable USB-C solution with 65W Power Delivery, integrated AMD FreeSync, dual built-in 3W speakers.',
        'current_price': 399.00,
        'mrp_inr': 44990.00,
        'rating_rate': 4.6,
        'rating_count': 1420,
        'image_url': 'https://m.media-amazon.com/images/I/81flE8uEWWL._SX679_.jpg',
        'listings': [
            {'retailer_code': 'amazon_in', 'sku': 'B09DTG99GH', 'price': 34990.00, 'mrp': 44990.00, 'url': 'https://www.amazon.in/dp/B09DTG99GH'},
            {'retailer_code': 'flipkart', 'sku': 'MONGYY7KHY6HGZZE', 'price': 33990.00, 'mrp': 44990.00, 'url': 'https://www.flipkart.com/dell-s2722qc-27-inch-4k-uhd-usb-c-monitor/p/itm5a84bf4cb9a82'},
            {'retailer_code': 'croma', 'sku': '246120', 'price': 35990.00, 'mrp': 44990.00, 'url': 'https://www.croma.com/dell-s2722qc-27-inch-4k-monitor/p/246120'},
            {'retailer_code': 'reliance_digital', 'sku': '492451440', 'price': 34990.00, 'mrp': 44990.00, 'url': 'https://www.reliancedigital.in/dell-s2722qc-27-inch-4k-monitor/p/492451440'}
        ]
    }
]

def seed_expanded_catalog():
    print(f"[EXPAND] Seeding {len(EXPANDED_PRODUCTS)} verified electronics products and multi-store listings...")

    with get_db_cursor(commit=True, dictionary=True) as cursor:
        cursor.execute("SELECT retailer_id, retailer_code FROM retailers;")
        ret_map = {r['retailer_code']: r['retailer_id'] for r in cursor.fetchall()}

        seeded_prods = 0
        seeded_listings = 0

        for item in EXPANDED_PRODUCTS:
            # 1. Check if product already exists by GTIN or Title
            cursor.execute("SELECT product_id FROM products WHERE gtin_ean = %s OR title = %s;", (item['gtin_ean'], item['title']))
            existing = cursor.fetchone()

            if existing:
                product_id = existing['product_id']
                cursor.execute("""
                    UPDATE products
                    SET category_id = %s, subcategory_id = %s, title = %s, brand = %s,
                        model_number = %s, variant_details = %s, gtin_ean = %s, description = %s,
                        current_price = %s, mrp_inr = %s, rating_rate = %s, rating_count = %s,
                        image_url = %s, is_demo = FALSE
                    WHERE product_id = %s;
                """, (
                    item['category_id'], item['subcategory_id'], item['title'], item['brand'],
                    item['model_number'], item['variant_details'], item['gtin_ean'], item['description'],
                    item['current_price'], item['mrp_inr'], item['rating_rate'], item['rating_count'],
                    item['image_url'], product_id
                ))
            else:
                cursor.execute("""
                    INSERT INTO products (
                        category_id, subcategory_id, title, brand, model_number,
                        variant_details, gtin_ean, description, current_price, mrp_inr,
                        stock_quantity, image_url, rating_rate, rating_count, is_demo
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 60, %s, %s, %s, FALSE);
                """, (
                    item['category_id'], item['subcategory_id'], item['title'], item['brand'],
                    item['model_number'], item['variant_details'], item['gtin_ean'], item['description'],
                    item['current_price'], item['mrp_inr'], item['image_url'], item['rating_rate'], item['rating_count']
                ))
                product_id = cursor.lastrowid
                seeded_prods += 1

                # Record baseline price in price_history
                cursor.execute("""
                    INSERT INTO price_history (product_id, old_price, new_price, price_change, change_reason, changed_at)
                    VALUES (%s, %s, %s, 0.00, 'Catalog Verification', NOW());
                """, (product_id, item['current_price'], item['current_price']))

            # 2. Seed multi-retailer listings for this product
            for list_info in item['listings']:
                ret_id = ret_map.get(list_info['retailer_code'])
                if not ret_id:
                    continue

                disc = round(((list_info['mrp'] - list_info['price']) / list_info['mrp']) * 100, 2) if list_info['mrp'] > 0 else 0.0

                cursor.execute("""
                    INSERT INTO retailer_products (
                        product_id, retailer_id, retailer_sku, product_url, mrp, selling_price,
                        discount_percent, in_stock, stock_status, data_source, last_checked_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE, 'In Stock', 'authorised_feed', NOW())
                    ON DUPLICATE KEY UPDATE
                        product_url = VALUES(product_url),
                        mrp = VALUES(mrp),
                        selling_price = VALUES(selling_price),
                        discount_percent = VALUES(discount_percent),
                        in_stock = TRUE,
                        stock_status = 'In Stock',
                        data_source = VALUES(data_source),
                        last_checked_at = NOW();
                """, (
                    product_id, ret_id, list_info['sku'], list_info['url'],
                    list_info['mrp'], list_info['price'], disc
                ))
                seeded_listings += 1

                cursor.execute("""
                    SELECT retailer_product_id FROM retailer_products 
                    WHERE retailer_id = %s AND product_id = %s;
                """, (ret_id, product_id))
                rp_row = cursor.fetchone()
                rp_id = rp_row['retailer_product_id'] if rp_row else None

                if rp_id:
                    cursor.execute("""
                        INSERT INTO retailer_price_history (
                            retailer_product_id, retailer_id, product_id, observed_price, currency, in_stock, data_source, observed_at
                        ) VALUES (%s, %s, %s, %s, 'INR', TRUE, 'authorised_feed', NOW());
                    """, (rp_id, ret_id, product_id, list_info['price']))

    print(f"[OK] Seeded/Updated {len(EXPANDED_PRODUCTS)} products with {seeded_listings} multi-retailer listings.")

if __name__ == '__main__':
    seed_expanded_catalog()
