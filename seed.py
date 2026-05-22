import sqlite3
import os
from db import init_db

DB_NAME = "instance/store.db"

def seed():
    init_db()
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("DELETE FROM product_images")
    cursor.execute("DELETE FROM products")

    products = [
        {
            "title": "iPhone 16 Pro Max",
            "category": "Phone",
            "price": 14999.00,
            "quantity": 12,
            "brand": "Apple",
            "description": "Latest A18 Pro chip, 48MP camera system, titanium design, and all-day battery life.",
            "cover": "https://picsum.photos/seed/iphone16pm/600/600",
            "images": [
                "https://picsum.photos/seed/iphone16pm1/600/600",
                "https://picsum.photos/seed/iphone16pm2/600/600",
                "https://picsum.photos/seed/iphone16pm3/600/600"
            ]
        },
        {
            "title": "iPhone 16 Pro",
            "category": "Phone",
            "price": 12999.00,
            "quantity": 15,
            "brand": "Apple",
            "description": "Pro-level performance with A18 Pro chip and pro camera system.",
            "cover": "https://picsum.photos/seed/iphone16p/600/600",
            "images": [
                "https://picsum.photos/seed/iphone16p1/600/600",
                "https://picsum.photos/seed/iphone16p2/600/600"
            ]
        },
        {
            "title": "iPhone 16",
            "category": "Phone",
            "price": 10999.00,
            "quantity": 20,
            "brand": "Apple",
            "description": "Powerful A18 chip, advanced dual-camera system, and vibrant colors.",
            "cover": "https://picsum.photos/seed/iphone16/600/600",
            "images": [
                "https://picsum.photos/seed/iphone161/600/600",
                "https://picsum.photos/seed/iphone162/600/600"
            ]
        },
        {
            "title": "iPhone 15 Pro Max",
            "category": "Phone",
            "price": 11999.00,
            "quantity": 8,
            "brand": "Apple",
            "description": "Titanium design with A17 Pro chip and 5x optical zoom.",
            "cover": "https://picsum.photos/seed/iphone15pm/600/600",
            "images": [
                "https://picsum.photos/seed/iphone15pm1/600/600"
            ]
        },
        {
            "title": "iPhone 15",
            "category": "Phone",
            "price": 9999.00,
            "quantity": 18,
            "brand": "Apple",
            "description": "Dynamic Island, 48MP camera, and USB-C in a beautiful design.",
            "cover": "https://picsum.photos/seed/iphone15/600/600",
            "images": [
                "https://picsum.photos/seed/iphone151/600/600"
            ]
        },
        {
            "title": "Samsung Galaxy S25 Ultra",
            "category": "Phone",
            "price": 13999.00,
            "quantity": 10,
            "brand": "Samsung",
            "description": "Galaxy AI, 200MP camera, S Pen, and Snapdragon 8 Gen 4.",
            "cover": "https://picsum.photos/seed/s25ultra/600/600",
            "images": [
                "https://picsum.photos/seed/s25ultra1/600/600",
                "https://picsum.photos/seed/s25ultra2/600/600",
                "https://picsum.photos/seed/s25ultra3/600/600"
            ]
        },
        {
            "title": "Samsung Galaxy S25+",
            "category": "Phone",
            "price": 10999.00,
            "quantity": 14,
            "brand": "Samsung",
            "description": "Premium features with Galaxy AI and stunning AMOLED display.",
            "cover": "https://picsum.photos/seed/s25plus/600/600",
            "images": [
                "https://picsum.photos/seed/s25plus1/600/600",
                "https://picsum.photos/seed/s25plus2/600/600"
            ]
        },
        {
            "title": "Samsung Galaxy S25",
            "category": "Phone",
            "price": 8999.00,
            "quantity": 22,
            "brand": "Samsung",
            "description": "Flagship power in a compact form with advanced AI features.",
            "cover": "https://picsum.photos/seed/s25/600/600",
            "images": [
                "https://picsum.photos/seed/s251/600/600"
            ]
        },
        {
            "title": "Samsung Galaxy Z Fold 6",
            "category": "Phone",
            "price": 18999.00,
            "quantity": 5,
            "brand": "Samsung",
            "description": "Foldable tablet experience with Galaxy AI and S Pen support.",
            "cover": "https://picsum.photos/seed/zfold6/600/600",
            "images": [
                "https://picsum.photos/seed/zfold61/600/600",
                "https://picsum.photos/seed/zfold62/600/600"
            ]
        },
        {
            "title": "Samsung Galaxy Z Flip 6",
            "category": "Phone",
            "price": 10999.00,
            "quantity": 7,
            "brand": "Samsung",
            "description": "Compact foldable with FlexCam and enhanced durability.",
            "cover": "https://picsum.photos/seed/zflip6/600/600",
            "images": [
                "https://picsum.photos/seed/zflip61/600/600"
            ]
        },
        {
            "title": "Xiaomi 14 Pro",
            "category": "Phone",
            "price": 7999.00,
            "quantity": 16,
            "brand": "Xiaomi",
            "description": "Leica optics, Snapdragon 8 Gen 3, and 120W fast charging.",
            "cover": "https://picsum.photos/seed/xiaomi14p/600/600",
            "images": [
                "https://picsum.photos/seed/xiaomi14p1/600/600",
                "https://picsum.photos/seed/xiaomi14p2/600/600"
            ]
        },
        {
            "title": "Xiaomi Redmi Note 14 Pro",
            "category": "Phone",
            "price": 4499.00,
            "quantity": 25,
            "brand": "Xiaomi",
            "description": "200MP camera, 120Hz AMOLED, and 5000mAh battery.",
            "cover": "https://picsum.photos/seed/redmin14p/600/600",
            "images": [
                "https://picsum.photos/seed/redmin14p1/600/600"
            ]
        },
        {
            "title": "OnePlus 13",
            "category": "Phone",
            "price": 8999.00,
            "quantity": 11,
            "brand": "OnePlus",
            "description": "Snapdragon 8 Gen 4, Hasselblad cameras, and 100W charging.",
            "cover": "https://picsum.photos/seed/oneplus13/600/600",
            "images": [
                "https://picsum.photos/seed/oneplus131/600/600",
                "https://picsum.photos/seed/oneplus132/600/600"
            ]
        },
        {
            "title": "Google Pixel 9 Pro",
            "category": "Phone",
            "price": 10999.00,
            "quantity": 9,
            "brand": "Google",
            "description": "Tensor G4 chip, best-in-class camera, and 7 years of updates.",
            "cover": "https://picsum.photos/seed/pixel9p/600/600",
            "images": [
                "https://picsum.photos/seed/pixel9p1/600/600"
            ]
        },
        {
            "title": "Nothing Phone 3",
            "category": "Phone",
            "price": 6999.00,
            "quantity": 13,
            "brand": "Nothing",
            "description": "Glyph interface, transparent design, and flagship performance.",
            "cover": "https://picsum.photos/seed/nothing3/600/600",
            "images": [
                "https://picsum.photos/seed/nothing31/600/600",
                "https://picsum.photos/seed/nothing32/600/600"
            ]
        },
        {
            "title": "MacBook Pro 16 M4",
            "category": "Laptop",
            "price": 29999.00,
            "quantity": 6,
            "brand": "Apple",
            "description": "M4 chip, 36GB unified memory, 1TB SSD, and 22-hour battery life.",
            "cover": "https://picsum.photos/seed/mbp16/600/600",
            "images": [
                "https://picsum.photos/seed/mbp161/600/600",
                "https://picsum.photos/seed/mbp162/600/600",
                "https://picsum.photos/seed/mbp163/600/600"
            ]
        },
        {
            "title": "MacBook Pro 14 M4",
            "category": "Laptop",
            "price": 22999.00,
            "quantity": 8,
            "brand": "Apple",
            "description": "M4 Pro chip, 18GB RAM, Liquid Retina XDR display.",
            "cover": "https://picsum.photos/seed/mbp14/600/600",
            "images": [
                "https://picsum.photos/seed/mbp141/600/600",
                "https://picsum.photos/seed/mbp142/600/600"
            ]
        },
        {
            "title": "MacBook Air M4",
            "category": "Laptop",
            "price": 12999.00,
            "quantity": 15,
            "brand": "Apple",
            "description": "Ultra-thin design with M4 chip, 15.3-inch display, and 18-hour battery.",
            "cover": "https://picsum.photos/seed/mbaM4/600/600",
            "images": [
                "https://picsum.photos/seed/mbaM41/600/600"
            ]
        },
        {
            "title": "Dell XPS 16",
            "category": "Laptop",
            "price": 18999.00,
            "quantity": 7,
            "brand": "Dell",
            "description": "Intel Core Ultra 9, OLED touchscreen, premium aluminum build.",
            "cover": "https://picsum.photos/seed/xps16/600/600",
            "images": [
                "https://picsum.photos/seed/xps161/600/600",
                "https://picsum.photos/seed/xps162/600/600"
            ]
        },
        {
            "title": "Dell XPS 14",
            "category": "Laptop",
            "price": 14999.00,
            "quantity": 10,
            "brand": "Dell",
            "description": "Ultraportable with Intel Core Ultra 7 and stunning OLED display.",
            "cover": "https://picsum.photos/seed/xps14/600/600",
            "images": [
                "https://picsum.photos/seed/xps141/600/600"
            ]
        },
        {
            "title": "HP Spectre x360 16",
            "category": "Laptop",
            "price": 16999.00,
            "quantity": 5,
            "brand": "HP",
            "description": "2-in-1 convertible with Intel Core Ultra 7, 2TB SSD, and 16GB RAM.",
            "cover": "https://picsum.photos/seed/spectre16/600/600",
            "images": [
                "https://picsum.photos/seed/spectre161/600/600"
            ]
        },
        {
            "title": "Lenovo ThinkPad X1 Carbon Gen 12",
            "category": "Laptop",
            "price": 19999.00,
            "quantity": 4,
            "brand": "Lenovo",
            "description": "Business flagship with Intel Core Ultra 7, 32GB RAM, LTE.",
            "cover": "https://picsum.photos/seed/x1carbon/600/600",
            "images": [
                "https://picsum.photos/seed/x1carbon1/600/600",
                "https://picsum.photos/seed/x1carbon2/600/600"
            ]
        },
        {
            "title": "ASUS ROG Zephyrus G16",
            "category": "Laptop",
            "price": 21999.00,
            "quantity": 6,
            "brand": "ASUS",
            "description": "RTX 4070, Intel Core Ultra 9, 32GB RAM, 240Hz display.",
            "cover": "https://picsum.photos/seed/zephyrusg16/600/600",
            "images": [
                "https://picsum.photos/seed/zephyrusg161/600/600"
            ]
        },
        {
            "title": "AirPods Pro 2 USB-C",
            "category": "Accessory",
            "price": 2499.00,
            "quantity": 30,
            "brand": "Apple",
            "description": "Active noise cancellation, adaptive audio, and USB-C charging.",
            "cover": "https://picsum.photos/seed/airpodspro2/600/600",
            "images": [
                "https://picsum.photos/seed/airpodspro21/600/600",
                "https://picsum.photos/seed/airpodspro22/600/600"
            ]
        },
        {
            "title": "Apple Watch Ultra 3",
            "category": "Accessory",
            "price": 5999.00,
            "quantity": 10,
            "brand": "Apple",
            "description": "49mm titanium case, action button, and precision dual-frequency GPS.",
            "cover": "https://picsum.photos/seed/awu3/600/600",
            "images": [
                "https://picsum.photos/seed/awu31/600/600"
            ]
        },
        {
            "title": "Apple Watch Series 10",
            "category": "Accessory",
            "price": 3999.00,
            "quantity": 18,
            "brand": "Apple",
            "description": "Larger display, health monitoring, and fast charging.",
            "cover": "https://picsum.photos/seed/aws10/600/600",
            "images": [
                "https://picsum.photos/seed/aws101/600/600",
                "https://picsum.photos/seed/aws102/600/600"
            ]
        },
        {
            "title": "Samsung Galaxy Watch 7",
            "category": "Accessory",
            "price": 2999.00,
            "quantity": 14,
            "brand": "Samsung",
            "description": "Galaxy AI health insights, BioActive sensor, and sapphire crystal.",
            "cover": "https://picsum.photos/seed/gw7/600/600",
            "images": [
                "https://picsum.photos/seed/gw71/600/600"
            ]
        },
        {
            "title": "Samsung Galaxy Buds 3 Pro",
            "category": "Accessory",
            "price": 1999.00,
            "quantity": 22,
            "brand": "Samsung",
            "description": "Blade-light design, dual amplifiers, and 360 audio.",
            "cover": "https://picsum.photos/seed/buds3p/600/600",
            "images": [
                "https://picsum.photos/seed/buds3p1/600/600"
            ]
        },
        {
            "title": "Anker 100W GaN Charger",
            "category": "Accessory",
            "price": 499.00,
            "quantity": 40,
            "brand": "Anker",
            "description": "Ultra-compact 100W GaN III charger with 3 ports.",
            "cover": "https://picsum.photos/seed/anker100w/600/600",
            "images": [
                "https://picsum.photos/seed/anker100w1/600/600"
            ]
        },
        {
            "title": "Spigen Ultra Hybrid Case",
            "category": "Accessory",
            "price": 199.00,
            "quantity": 50,
            "brand": "Spigen",
            "description": "Military-grade drop protection with crystal-clear back.",
            "cover": "https://picsum.photos/seed/spigenuh/600/600",
            "images": [
                "https://picsum.photos/seed/spigenuh1/600/600"
            ]
        }
    ]

    for p in products:
        cursor.execute('''
            INSERT INTO products (title, category, price, quantity, brand, description, cover_image)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (p["title"], p["category"], p["price"], p["quantity"], p["brand"], p["description"], p["cover"]))
        product_id = cursor.lastrowid
        for img in p["images"]:
            cursor.execute('''
                INSERT INTO product_images (product_id, image_path) VALUES (?, ?)
            ''', (product_id, img))

    conn.commit()
    conn.close()

    print(f"Seeded {len(products)} products with images successfully.")

if __name__ == "__main__":
    seed()
