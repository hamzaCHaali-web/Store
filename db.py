import sqlite3
import os

DB_NAME = "instance/store.db"

def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if not os.path.exists('instance'):
        os.makedirs('instance')
    
    conn = get_db_connection()
    cursor = conn.cursor()

    # Users Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL
        )
    ''')

    # Admin Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admin (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            emergency_key TEXT
        )
    ''')
    
    # Check if emergency_key exists in existing table
    cursor.execute("PRAGMA table_info(admin)")
    columns = [info['name'] for info in cursor.fetchall()]
    if 'emergency_key' not in columns:
        cursor.execute('ALTER TABLE admin ADD COLUMN emergency_key TEXT')

    # Products Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            quantity INTEGER NOT NULL,
            brand TEXT,
            description TEXT,
            cover_image TEXT,
            views INTEGER DEFAULT 0
        )
    ''')

    # Product Images Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS product_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            product_id INTEGER NOT NULL,
            image_path TEXT NOT NULL,
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    ''')

    # Migrate existing products: add views if missing
    cursor.execute("PRAGMA table_info(products)")
    prod_columns = [info['name'] for info in cursor.fetchall()]
    if 'views' not in prod_columns:
        cursor.execute('ALTER TABLE products ADD COLUMN views INTEGER DEFAULT 0')

    # Likes Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (product_id) REFERENCES products (id),
            UNIQUE(user_id, product_id)
        )
    ''')

    # Favorites Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS favorites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (product_id) REFERENCES products (id),
            UNIQUE(user_id, product_id)
        )
    ''')

    # Categories Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            icon TEXT DEFAULT 'Package',
            sort INTEGER DEFAULT 0
        )
    ''')

    # Migrate existing categories: add icon/sort if missing
    cursor.execute("PRAGMA table_info(categories)")
    cat_columns = [info['name'] for info in cursor.fetchall()]
    if 'icon' not in cat_columns:
        cursor.execute('ALTER TABLE categories ADD COLUMN icon TEXT DEFAULT \'Package\'')
    if 'sort' not in cat_columns:
        cursor.execute('ALTER TABLE categories ADD COLUMN sort INTEGER DEFAULT 0')

    # Seed default categories
    default_categories = [
        ('Phone', 'Smartphone', 1),
        ('Laptop', 'Laptop', 2),
        ('Accessory', 'Headphones', 3),
        ('Tablet', 'Tablet', 4),
    ]
    for name, icon, sort in default_categories:
        cursor.execute('INSERT OR IGNORE INTO categories (name, icon, sort) VALUES (?, ?, ?)', (name, icon, sort))

    # Store Settings Table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS store_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    ''')

    # Create Default Admin if not exists (admin/admin123)
    cursor.execute('SELECT * FROM admin WHERE username = ?', ('admin',))
    if not cursor.fetchone():
        import uuid
        emergency = str(uuid.uuid4())[:8].upper()
        cursor.execute('INSERT INTO admin (username, password, emergency_key) VALUES (?, ?, ?)', ('admin', 'admin123', emergency))

    # Seed default settings
    defaults = {
        'whatsapp_number': '1234567890',
        'whatsapp_message': 'Hello! I am interested in: {product}. Is it available?'
    }
    for k, v in defaults.items():
        cursor.execute('INSERT OR IGNORE INTO store_settings (key, value) VALUES (?, ?)', (k, v))

    conn.commit()
    conn.close()

if __name__ == '__main__':
    init_db()