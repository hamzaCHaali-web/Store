import os
import uuid
import sqlite3
import platform
import shutil
import subprocess
import time
from flask import Flask, request, jsonify, session, send_from_directory
from db import get_db_connection, init_db
from lib import normalize_text

USE_DISKMEMORY_CACHE = False

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLIENT_DIR = os.path.join(BASE_DIR, 'client')
ADMIN_DIR = os.path.join(BASE_DIR, 'admin')

app.secret_key = 'super_secret_minimal_key'
app.config['UPLOAD_FOLDER'] = os.path.join(BASE_DIR, 'static', 'uploads')

app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'LAX'
app.config['SESSION_COOKIE_SECURE'] = False
@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = request.headers.get("Origin", "/")
    response.headers["Access-Control-Allow-Credentials"] = "true"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type,Authorization"
    response.headers["Access-Control-Allow-Methods"] = "GET,POST,PUT,DELETE,OPTIONS"
    return response

# Ensure upload directory exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# Initialize DB on start
init_db()

def dict_row_factory(cursor, row):
    d = {}
    for idx, col in enumerate(cursor.description):
        d[col[0]] = row[idx]
    return d

class NoCacheTable:
    def __init__(self, table_name, pk="id"):
        self.table_name = table_name
        self.pk = pk
    
    def all(self, order_by=None):
        conn = sqlite3.connect("instance/store.db")
        conn.row_factory = dict_row_factory
        cursor = conn.cursor()
        if order_by:
            cursor.execute(f"SELECT * FROM {self.table_name} ORDER BY {order_by}")
        else:
            cursor.execute(f"SELECT * FROM {self.table_name}")
        result = cursor.fetchall()
        conn.close()
        return result
    
    def get(self, id):
        conn = sqlite3.connect("instance/store.db")
        conn.row_factory = dict_row_factory
        cursor = conn.cursor()
        cursor.execute(f"SELECT * FROM {self.table_name} WHERE {self.pk} = ?", (id,))
        result = cursor.fetchone()
        conn.close()
        return result
    
    def get_many(self, keys):
        conn = sqlite3.connect("instance/store.db")
        conn.row_factory = dict_row_factory
        cursor = conn.cursor()
        placeholders = ",".join(["?"] * len(keys))
        cursor.execute(f"SELECT * FROM {self.table_name} WHERE {self.pk} IN ({placeholders})", keys)
        result = cursor.fetchall()
        conn.close()
        return result
    
    def invalidate(self, id):
        pass
    
    def clear(self):
        pass

class NoCacheWrapper:
    def __init__(self, db_path):
        self.db_path = db_path
    
    def table(self, table_name, pk="id"):
        return NoCacheTable(table_name, pk)
    
    def query(self, sql, args=(), one=False):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = dict_row_factory
        cursor = conn.cursor()
        cursor.execute(sql, args)
        if one:
            result = cursor.fetchone()
        else:
            result = cursor.fetchall()
        conn.close()
        return result
    
    def execute(self, sql, args=()):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute(sql, args)
        conn.commit()
        conn.close()

if USE_DISKMEMORY_CACHE:
    from diskmemory import DiskMemory
    cache = DiskMemory("instance/store.db")
else:
    cache = NoCacheWrapper("instance/store.db")

# --- Image Security ---
ALLOWED_IMAGE_EXTENSIONS = {
    '.jpg',
    '.jpeg',
    '.jpe',
    '.png',
    '.gif',
    '.webp',
    '.bmp',
    '.dib',
    '.tiff',
    '.tif',
    '.svg',
    '.svgz',
    '.ico',
    '.heic',
    '.heif',
    '.avif',
    '.apng',
    '.jfif',
    '.pjpeg',
    '.pjp',
    '.raw',
    '.cr2',
    '.nef',
    '.arw',
    '.dng',
    '.orf',
    '.rw2',
    '.ppm',
    '.pgm',
    '.pbm',
    '.pnm',
    '.dds',
    '.exr',
    '.hdr',
    '.icns',
    '.jp2',
    '.j2k',
    '.jpf',
    '.jpx',
    '.jpm',
    '.mj2'
}

def is_allowed_image(filename):
    ext = os.path.splitext(filename)[1].lower()
    return ext in ALLOWED_IMAGE_EXTENSIONS

def save_image(file, prefix=""):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None
    name = f"{prefix}{uuid.uuid4().hex}{ext}"
    path = os.path.join(app.config['UPLOAD_FOLDER'], name)
    file.save(path)
    return f"uploads/{name}"

# --- Helpers ---
def query_db(query, args=(), one=False, commit=False):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute(query, args)
    if commit:
        conn.commit()
        result = None
    else:
        result = cur.fetchone() if one else cur.fetchall()
    conn.close()
    return result

# --- Error Handlers ---

@app.errorhandler(400)
def bad_request(e):
    return jsonify({"success": False, "message": "Bad request"}), 400

@app.errorhandler(401)
def unauthorized(e):
    return jsonify({"success": False, "message": "Unauthorized"}), 401

@app.errorhandler(404)
def page_not_found(e):
    return jsonify({"success": False, "message": "Not found"}), 404

@app.errorhandler(500)
def server_error(e):
    return jsonify({"success": False, "message": "Internal server error"}), 500

# --- General Routes (Converting old HTML routes to JSON) ---

@app.route('/')
def index():
    return send_from_directory(CLIENT_DIR, 'index.html')


@app.route('/admin')
@app.route('/admin/')
def admin_index():
    return send_from_directory(ADMIN_DIR, 'index.html')



# --- Auth API ---

@app.route('/api/me', methods=['GET'])
def get_current_user():
    if 'user_id' in session:
        return jsonify({
            "success": True,
            "data": {
                'name': session.get('name'), 
                'role': 'customer', 
                'id': session['user_id']
            }
        }), 200
    
    if 'admin_id' in session:
        return jsonify({
            "success": True,
            "data": {
                'name': 'Admin', 
                'role': 'admin'
            }
        }), 200
        
    return jsonify({"success": False, "message": "Unauthorized"}), 401

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    if not data or 'name' not in data or 'phone' not in data:
        return jsonify({"success": False, "message": "Name and phone are required"}), 400
    
    try:
        query_db("INSERT INTO users (full_name, phone) VALUES (?, ?)", 
                 (data['name'], data['phone']), commit=True)
        return jsonify({"success": True, "message": "Registration successful"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "message": "Phone already registered"}), 400

@app.route('/api/login', methods=['POST'])
def login_api():
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "Invalid request"}), 400

    role = data.get('role')
    
    if role == 'customer':
        phone = data.get('phone')
        if not phone:
            return jsonify({"success": False, "message": "Phone is required"}), 400
        
        user = query_db("SELECT * FROM users WHERE phone = ?", (phone,), one=True)
        
        name = data.get('name')
        if not user and name:
            try:
                query_db("INSERT INTO users (full_name, phone) VALUES (?, ?)", (name, phone), commit=True)
                user = query_db("SELECT * FROM users WHERE phone = ?", (phone,), one=True)
            except sqlite3.IntegrityError:
                return jsonify({"success": False, "message": "Phone already registered"}), 400

        if user:
            session['user_id'] = user['id']
            session['role'] = 'customer'
            session['name'] = user['full_name']
            return jsonify({
                "success": True,
                "message": "Login successful",
                "data": {"name": user['full_name'], "role": "customer"}
            }), 200
        
        return jsonify({"success": False, "message": "Phone not registered"}), 401
            
    elif role == 'admin':
        admin = query_db("SELECT * FROM admin WHERE username = ? AND password = ?", 
                         (data.get('username'), data.get('password')), one=True)
        
        if not admin and data.get('emergency_key'):
            admin = query_db("SELECT * FROM admin WHERE username = ? AND emergency_key = ?", 
                             (data.get('username'), data.get('emergency_key')), one=True)
                             
        if admin:
            session['admin_id'] = admin['id']
            session['role'] = 'admin'
            return jsonify({
                "success": True,
                "message": "Admin login successful",
                "data": {"role": "admin"}
            }), 200
            
    return jsonify({"success": False, "message": "Invalid credentials"}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"success": True, "message": "Logged out successfully"}), 200

# --- Categories API ---

@app.route('/api/categories', methods=['GET'])
def get_categories():
    cats = cache.table("categories").all(order_by="sort, id")
    return jsonify({"success": True, "data": cats}), 200

@app.route('/api/categories', methods=['POST'])
def add_category():
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    data = request.json
    if not data or not data.get('name'):
        return jsonify({"success": False, "message": "Category name is required"}), 400
    try:
        max_sort = query_db("SELECT COALESCE(MAX(sort), 0) + 1 as s FROM categories", one=True)['s']
        icon = data.get('icon', 'Package')
        sort = data.get('sort', max_sort)
        query_db("INSERT INTO categories (name, icon, sort) VALUES (?, ?, ?)",
                 (data['name'].strip(), icon, sort), commit=True)
        return jsonify({"success": True, "message": "Category added"}), 201
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "message": "Category already exists"}), 400

@app.route('/api/categories/<int:id>', methods=['PUT'])
def update_category(id):
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "Invalid request"}), 400
    try:
        if 'name' in data:
            query_db("UPDATE categories SET name = ? WHERE id = ?", (data['name'].strip(), id), commit=True)
        if 'icon' in data:
            query_db("UPDATE categories SET icon = ? WHERE id = ?", (data['icon'], id), commit=True)
        if 'sort' in data:
            query_db("UPDATE categories SET sort = ? WHERE id = ?", (data['sort'], id), commit=True)
        cache.table("categories").invalidate(id)
        return jsonify({"success": True, "message": "Category updated"}), 200
    except sqlite3.IntegrityError:
        return jsonify({"success": False, "message": "Category name already exists"}), 400

@app.route('/api/categories/reorder', methods=['PUT'])
def reorder_categories():
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    data = request.json
    if not data or 'ordered_ids' not in data:
        return jsonify({"success": False, "message": "ordered_ids is required"}), 400
    for index, cat_id in enumerate(data['ordered_ids']):
        query_db("UPDATE categories SET sort = ? WHERE id = ?", (index, cat_id), commit=True)
        cache.table("categories").invalidate(cat_id)
    return jsonify({"success": True, "message": "Categories reordered"}), 200

@app.route('/api/categories/<int:id>', methods=['DELETE'])
def delete_category(id):
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    query_db("DELETE FROM categories WHERE id = ?", (id,), commit=True)
    cache.table("categories").invalidate(id)
    return jsonify({"success": True, "message": "Category deleted"}), 200

# --- Product API ---

@app.route('/api/products', methods=['GET'])
def get_products():
    search = request.args.get('search', '')
    category = request.args.get('category', '')
    min_price = request.args.get('min_price', '')
    max_price = request.args.get('max_price', '')
    sort = request.args.get('sort', '')
    page = int(request.args.get('page', 1))
    limit = int(request.args.get('limit', 20))
    offset = (page - 1) * limit

    conditions = ["1=1"]
    args = []

    if search:
        conditions.append("p.title LIKE ?")
        args.append(f'%{search}%')

    if category:
        conditions.append("p.category = ?")
        args.append(category)

    if min_price:
        conditions.append("p.price >= ?")
        args.append(float(min_price))

    if max_price:
        conditions.append("p.price <= ?")
        args.append(float(max_price))

    where = " AND ".join(conditions)

    # Default sort: by id desc
    order = "p.id DESC"

    if sort == "likes":
        order = "likes_count DESC, p.id DESC"
    elif sort == "views":
        order = "p.views DESC, p.id DESC"
    elif sort == "price_asc":
        order = "p.price ASC, p.id DESC"
    elif sort == "price_desc":
        order = "p.price DESC, p.id DESC"

    query = f"""
        SELECT p.*, COALESCE(l.likes_count, 0) as likes_count
        FROM products p
        LEFT JOIN (
            SELECT product_id, COUNT(*) as likes_count FROM likes GROUP BY product_id
        ) l ON l.product_id = p.id
        WHERE {where}
        ORDER BY {order}
        LIMIT ? OFFSET ?
    """
    args.extend([limit, offset])

    products_raw = query_db(query, tuple(args))
    products = []

    for p in products_raw:
        p_dict = dict(p)
        images = query_db("SELECT image_path FROM product_images WHERE product_id = ?", (p['id'],))
        p_dict['images'] = [img['image_path'] for img in images]
        if 'views' not in p_dict or p_dict['views'] is None:
            p_dict['views'] = 0
        products.append(p_dict)

    # Check if there are more products
    count_args = args[:-2]  # remove limit and offset
    count_query = f"SELECT COUNT(*) as c FROM products p WHERE {where}"
    total = query_db(count_query, tuple(count_args), one=True)['c']
    has_more = offset + limit < total

    return jsonify({
        "success": True,
        "data": products,
        "has_more": has_more,
        "total": total,
        "page": page
    }), 200

@app.route('/api/product/<int:id>', methods=['GET'])
def get_product_detail(id):
    product = cache.table("products").get(id)
    if not product:
        return jsonify({"success": False, "message": "Product not found"}), 404

    images = query_db("SELECT image_path FROM product_images WHERE product_id = ?", (id,))
    product['images'] = [img['image_path'] for img in images]
    if 'views' not in product or product['views'] is None:
        product['views'] = 0

    product['liked'] = False
    if 'user_id' in session:
        liked = query_db(
            "SELECT id FROM likes WHERE user_id = ? AND product_id = ?",
            (session['user_id'], id), one=True
        )
        product['liked'] = liked is not None

    like_count = query_db("SELECT COUNT(*) as c FROM likes WHERE product_id = ?", (id,), one=True)
    product['likes_count'] = like_count['c'] if like_count else 0

    return jsonify({
        "success": True,
        "data": product
    }), 200

@app.route('/api/product/<int:id>/view', methods=['POST'])
def increment_product_view(id):
    product = query_db("SELECT id FROM products WHERE id = ?", (id,), one=True)
    if not product:
        return jsonify({"success": False, "message": "Product not found"}), 404
    cache.execute("UPDATE products SET views = views + 1 WHERE id = ?", (id,))
    cache.table("products").invalidate(id)
    return jsonify({"success": True}), 200

# --- Interaction API (Likes/Favs) ---

@app.route('/api/like', methods=['POST', 'DELETE'])
def handle_like():
    if 'user_id' not in session: 
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    data = request.json
    if not data or 'product_id' not in data:
        return jsonify({"success": False, "message": "product_id is required"}), 400
        
    pid = data.get('product_id')
    uid = session['user_id']
    
    if request.method == 'POST':
        try:
            query_db("INSERT INTO likes (user_id, product_id) VALUES (?, ?)", (uid, pid), commit=True)
            cache.table("products").invalidate(pid)
            return jsonify({"success": True, "data": {"liked": True}}), 201
        except sqlite3.IntegrityError:
            return jsonify({"success": True, "data": {"liked": True}}), 200
    else:
        query_db("DELETE FROM likes WHERE user_id = ? AND product_id = ?", (uid, pid), commit=True)
        cache.table("products").invalidate(pid)
        return jsonify({"success": True, "data": {"liked": False}}), 200

@app.route('/api/favorite', methods=['POST', 'DELETE'])
def handle_favorite():
    if 'user_id' not in session: 
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    data = request.json
    if not data or 'product_id' not in data:
        return jsonify({"success": False, "message": "product_id is required"}), 400
        
    pid = data.get('product_id')
    uid = session['user_id']
    
    if request.method == 'POST':
        try:
            query_db("INSERT INTO favorites (user_id, product_id) VALUES (?, ?)", (uid, pid), commit=True)
            cache.table("products").invalidate(pid)
            return jsonify({"success": True, "data": {"favorited": True}}), 201
        except sqlite3.IntegrityError:
            return jsonify({"success": True, "data": {"favorited": True}}), 200
    else:
        query_db("DELETE FROM favorites WHERE user_id = ? AND product_id = ?", (uid, pid), commit=True)
        cache.table("products").invalidate(pid)
        return jsonify({"success": True, "data": {"favorited": False}}), 200

#------- Search API -------


@app.route('/api/search', methods=['GET'])
def smart_search():

    query = request.args.get('q', '').strip()

    if not query:
        return jsonify({
            "success": False,
            "message": "Query required",
            "data": {
                "products": [],
                "accessories": [],
                "similar": []
            }
        }), 400

    normalized_query = normalize_text(query)

    all_products = query_db("""
        SELECT *
        FROM products
    """)

    products = []
    accessories = []
    similar = []

    main_category = None

    # =====================================
    # MAIN PRODUCTS
    # =====================================
    for p in all_products:

        title = p['title'] or ""
        description = p['description'] or ""

        normalized_title = normalize_text(title)
        normalized_description = normalize_text(description)

        if (
            normalized_query in normalized_title
            or normalized_query in normalized_description
        ):

            product_data = dict(p)

            images = query_db("""
                SELECT image_path
                FROM product_images
                WHERE product_id = ?
            """, (p['id'],))

            product_data['images'] = [
                img['image_path']
                for img in images
            ]

            products.append(product_data)

    # =====================================
    # DETECT CATEGORY
    # =====================================
    if products:
        main_category = products[0]['category']

    # =====================================
    # PHONE SEARCH
    # =====================================
    if main_category == "Phone":

        for p in all_products:

            title = p['title'] or ""
            description = p['description'] or ""

            normalized_title = normalize_text(title)
            normalized_description = normalize_text(description)

            # ACCESSORIES
            if (
                p['category'] != "Phone"
                and (
                    normalized_query in normalized_title
                    or normalized_query in normalized_description
                )
            ):

                item = dict(p)

                images = query_db("""
                    SELECT image_path
                    FROM product_images
                    WHERE product_id = ?
                """, (p['id'],))

                item['images'] = [
                    img['image_path']
                    for img in images
                ]

                accessories.append(item)

            # SIMILAR PHONES
            elif (
                p['category'] == "Phone"
                and normalize_text(p['title']) != normalized_query
            ):

                item = dict(p)

                images = query_db("""
                    SELECT image_path
                    FROM product_images
                    WHERE product_id = ?
                """, (p['id'],))

                item['images'] = [
                    img['image_path']
                    for img in images
                ]

                similar.append(item)

    # =====================================
    # ACCESSORY SEARCH
    # =====================================
    else:

        for p in all_products:

            title = p['title'] or ""
            description = p['description'] or ""

            normalized_title = normalize_text(title)
            normalized_description = normalize_text(description)

            # RELATED PHONES
            if (
                p['category'] == "Phone"
                and (
                    normalized_query in normalized_title
                    or normalized_query in normalized_description
                )
            ):

                item = dict(p)

                images = query_db("""
                    SELECT image_path
                    FROM product_images
                    WHERE product_id = ?
                """, (p['id'],))

                item['images'] = [
                    img['image_path']
                    for img in images
                ]

                accessories.append(item)

            # SIMILAR ACCESSORIES
            elif p['category'] != "Phone":

                item = dict(p)

                images = query_db("""
                    SELECT image_path
                    FROM product_images
                    WHERE product_id = ?
                """, (p['id'],))

                item['images'] = [
                    img['image_path']
                    for img in images
                ]

                similar.append(item)

    return jsonify({
        "success": True,
        "data": {
            "products": products[:20],
            "accessories": accessories[:20],
            "similar": similar[:20]
        }
    }), 200
# --- Admin API ---

@app.route('/api/admin/stats', methods=['GET'])
def admin_stats():
    if session.get('role') != 'admin': 
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    p_count = cache.query("SELECT COUNT(*) as c FROM products", one=True)['c']
    u_count = cache.query("SELECT COUNT(*) as c FROM users", one=True)['c']
    l_count = cache.query("SELECT COUNT(*) as c FROM likes", one=True)['c']

    return jsonify({
        "success": True,
        "data": {
            'products': p_count,
            'users': u_count,
            'likes': l_count
        }
    }), 200

@app.route('/api/admin/product', methods=['POST'])
def add_product():
    if session.get('role') != 'admin': 
        return jsonify({"success": False, "message": "Unauthorized"}), 401
    
    # Handle form data
    pid = request.form.get('id')
    title = request.form.get('title')
    category = request.form.get('category')
    
    try:
        price = float(request.form.get('price', 0))
        quantity = int(request.form.get('quantity', 0))
    except ValueError:
        return jsonify({"success": False, "message": "Invalid price or quantity"}), 400
        
    brand = request.form.get('brand')
    desc = request.form.get('description')
    
    if not title or not category:
        return jsonify({"success": False, "message": "Title and category are required"}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    if pid:
        # Edit existing product
        cursor.execute('''
            UPDATE products 
            SET title=?, category=?, price=?, quantity=?, brand=?, description=? 
            WHERE id=?
        ''', (title, category, price, quantity, brand, desc, pid))
        status_code = 200
    else:
        # Insert Product
        cursor.execute('''
            INSERT INTO products (title, category, price, quantity, brand, description)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (title, category, price, quantity, brand, desc))
        pid = cursor.lastrowid
        status_code = 201
    
    # Handle Cover Image
    cover_file = request.files.get('cover_image')
    if cover_file and cover_file.filename:
        if not is_allowed_image(cover_file.filename):
            conn.close()
            return jsonify({"success": False, "message": "Invalid image format"}), 400
        cover_path = save_image(cover_file, prefix=f"{pid}_cover_")
        if cover_path:
            cursor.execute("UPDATE products SET cover_image = ? WHERE id = ?", (cover_path, pid))

    # Handle deleted extra images
    deleted_images = request.form.get('deleted_images')
    if deleted_images:
        import json
        for img_path in json.loads(deleted_images):
            cursor.execute("DELETE FROM product_images WHERE product_id = ? AND image_path = ?", (pid, img_path))
            full_path = os.path.join(app.config['UPLOAD_FOLDER'], os.path.basename(img_path))
            if os.path.exists(full_path):
                os.remove(full_path)

    # Handle cover removal
    if request.form.get('clear_cover') == 'true':
        old_cover = cursor.execute("SELECT cover_image FROM products WHERE id = ?", (pid,)).fetchone()
        if old_cover and old_cover['cover_image']:
            old_path = os.path.join(app.config['UPLOAD_FOLDER'], os.path.basename(old_cover['cover_image']))
            if os.path.exists(old_path):
                os.remove(old_path)
        cursor.execute("UPDATE products SET cover_image = NULL WHERE id = ?", (pid,))

    # Handle Extra Images
    files = request.files.getlist('images')
    for f in files:
        if f and f.filename:
            if not is_allowed_image(f.filename):
                continue
            path = save_image(f, prefix=f"{pid}_")
            if path:
                cursor.execute("INSERT INTO product_images (product_id, image_path) VALUES (?, ?)", (pid, path))

    conn.commit()
    conn.close()

    cache.table("products").invalidate(pid)

    return jsonify({
        "success": True,
        "message": "Product saved successfully",
        "data": {"id": pid}
    }), status_code

@app.route('/api/admin/product/<int:id>/stock', methods=['POST'])
def update_stock(id):
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    data = request.json
    if not data or 'action' not in data:
        return jsonify({"success": False, "message": "Action is required"}), 400

    action = data.get('action')
    amount = data.get('amount', 1)

    if action == 'increase':
        query_db("UPDATE products SET quantity = quantity + ? WHERE id = ?", (amount, id), commit=True)
    elif action == 'decrease':
        query_db("UPDATE products SET quantity = quantity - ? WHERE id = ?", (amount, id), commit=True)
    else:
        return jsonify({"success": False, "message": "Invalid action"}), 400

    cache.table("products").invalidate(id)
    return jsonify({
        "success": True,
        "message": "Stock updated successfully"
    }), 200

@app.route('/api/admin/settings', methods=['GET'])
def get_settings():
    if session.get('role') != 'admin': 
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    rows = cache.table("store_settings", pk="key").all()
    settings = {r['key']: r['value'] for r in rows}

    return jsonify({
        "success": True,
        "data": settings
    }), 200

@app.route('/api/admin/settings', methods=['POST'])
def save_settings():
    if session.get('role') != 'admin': 
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "Invalid request"}), 400
        
    conn = get_db_connection()
    cursor = conn.cursor()
    for k, v in data.items():
        cursor.execute("INSERT OR REPLACE INTO store_settings (key, value) VALUES (?, ?)", (k, str(v)))
    conn.commit()
    conn.close()

    cache.table("store_settings", pk="key").clear()
    
    return jsonify({"success": True, "message": "Settings saved successfully"}), 200

@app.route('/api/whatsapp-info', methods=['GET'])
def whatsapp_info():
    rows = cache.table("store_settings", pk="key").get_many(["whatsapp_number", "whatsapp_message"])
    info = {r['key']: r['value'] for r in rows}

    return jsonify({
        "success": True,
        "data": info
    }), 200


@app.route('/api/admin/change-password', methods=['POST'])
def change_password():
    if session.get('role') != 'admin': 
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    data = request.json
    if not data:
        return jsonify({"success": False, "message": "Invalid request"}), 400
        
    new_pass = data.get('password')
    if not new_pass: 
        return jsonify({"success": False, "message": "No password provided"}), 400
        
    query_db("UPDATE admin SET password = ? WHERE id = ?", (new_pass, session['admin_id']), commit=True)
    return jsonify({"success": True, "message": "Password changed successfully"}), 200

@app.route('/api/admin/emergency-key', methods=['GET'])
def get_emergency_key():
    if session.get('role') != 'admin': 
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    admin = query_db("SELECT emergency_key FROM admin WHERE id = ?", (session['admin_id'],), one=True)
    if not admin:
        return jsonify({"success": False, "message": "Admin not found"}), 404
        
    return jsonify({
        "success": True, 
        "data": {"emergency_key": admin['emergency_key']}
    }), 200

@app.route('/api/admin/product/<int:id>', methods=['DELETE'])
def delete_product(id):
    if session.get('role') != 'admin': 
        return jsonify({"success": False, "message": "Unauthorized"}), 401
        
    query_db("DELETE FROM products WHERE id = ?", (id,), commit=True)
    cache.table("products").invalidate(id)
    return jsonify({"success": True, "message": "Product deleted successfully"}), 200

@app.route('/api/admin/users', methods=['GET'])
def admin_get_users():
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    search = request.args.get('search', '').strip()
    if search:
        users = query_db("SELECT * FROM users WHERE full_name LIKE ? OR phone LIKE ? ORDER BY id",
                         (f'%{search}%', f'%{search}%'))
    else:
        users = query_db("SELECT * FROM users ORDER BY id")

    return jsonify({"success": True, "data": [dict(u) for u in users]}), 200

@app.route('/api/admin/gallery', methods=['GET'])
def admin_get_gallery():
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    images = query_db("""
        SELECT pi.id, pi.image_path, pi.product_id, p.title AS product_name
        FROM product_images pi
        JOIN products p ON p.id = pi.product_id
        ORDER BY pi.id DESC
    """)

    gallery = []
    for img in images:
        entry = dict(img)
        if os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], os.path.basename(img['image_path']))):
            entry['file_size'] = os.path.getsize(os.path.join(app.config['UPLOAD_FOLDER'], os.path.basename(img['image_path'])))
        else:
            entry['file_size'] = 0
        gallery.append(entry)

    total_storage = sum(g['file_size'] for g in gallery)
    storage_limit = 500 * 1024 * 1024

    return jsonify({
        "success": True,
        "data": {
            "images": gallery,
            "total_storage": total_storage,
            "storage_limit": storage_limit
        }
    }), 200

@app.route('/api/admin/gallery/<int:id>', methods=['DELETE'])
def admin_delete_gallery_image(id):
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    img = query_db("SELECT * FROM product_images WHERE id = ?", (id,), one=True)
    if not img:
        return jsonify({"success": False, "message": "Image not found"}), 404

    file_path = os.path.join(app.config['UPLOAD_FOLDER'], os.path.basename(img['image_path']))
    if os.path.exists(file_path):
        os.remove(file_path)

    query_db("DELETE FROM product_images WHERE id = ?", (id,), commit=True)
    return jsonify({"success": True, "message": "Image deleted"}), 200

@app.route('/api/admin/products/low-stock', methods=['GET'])
def admin_low_stock():
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    products = cache.query("SELECT * FROM products WHERE quantity <= 5 ORDER BY quantity")
    return jsonify({"success": True, "data": products}), 200

# --- Server Info API ---

def get_memory_info():
    try:
        if platform.system() == 'Windows':
            result = subprocess.run(['wmic', 'OS', 'get', 'TotalVisibleMemorySize,FreePhysicalMemory', '/format:csv'],
                                    capture_output=True, text=True, timeout=5)
            lines = result.stdout.strip().splitlines()
            if len(lines) >= 2:
                parts = lines[1].split(',')
                if len(parts) >= 3:
                    total_kb = int(parts[1])
                    free_kb = int(parts[2])
                    used_kb = total_kb - free_kb
                    return {
                        'total': total_kb * 1024,
                        'used': used_kb * 1024,
                        'free': free_kb * 1024,
                        'percent': round(used_kb / total_kb * 100, 1) if total_kb else 0
                    }
        else:
            with open('/proc/meminfo') as f:
                meminfo = {}
                for line in f:
                    parts = line.split(':')
                    if len(parts) == 2:
                        key = parts[0].strip()
                        val = parts[1].strip().split()[0]
                        meminfo[key] = int(val) * 1024
                total = meminfo.get('MemTotal', 0)
                free = meminfo.get('MemFree', 0) + meminfo.get('Cached', 0) + meminfo.get('Buffers', 0)
                used = total - free
                return {
                    'total': total,
                    'used': used,
                    'free': free,
                    'percent': round(used / total * 100, 1) if total else 0
                }
    except:
        pass
    return {'total': 0, 'used': 0, 'free': 0, 'percent': 0}

def get_cpu_info():
    try:
        if platform.system() == 'Windows':
            result = subprocess.run(['wmic', 'cpu', 'get', 'LoadPercentage', '/format:csv'],
                                    capture_output=True, text=True, timeout=5)
            lines = result.stdout.strip().splitlines()
            if len(lines) >= 2:
                parts = lines[1].split(',')
                if len(parts) >= 2 and parts[1]:
                    return {'percent': float(parts[1])}
        else:
            with open('/proc/stat') as f:
                line = f.readline().strip().split()
                if len(line) >= 5:
                    idle = int(line[4])
                    total = sum(int(v) for v in line[1:])
                    time.sleep(0.5)
                    f.seek(0)
                    line2 = f.readline().strip().split()
                    idle2 = int(line2[4])
                    total2 = sum(int(v) for v in line2[1:])
                    delta_idle = idle2 - idle
                    delta_total = total2 - total
                    if delta_total:
                        return {'percent': round((1 - delta_idle / delta_total) * 100, 1)}
    except:
        pass
    return {'percent': 0}

def get_uptime():
    try:
        if platform.system() == 'Windows':
            result = subprocess.run(['wmic', 'os', 'get', 'LastBootUpTime', '/format:csv'],
                                    capture_output=True, text=True, timeout=5)
            lines = result.stdout.strip().splitlines()
            if len(lines) >= 2:
                parts = lines[1].split(',')
                if len(parts) >= 2 and parts[1]:
                    boot_str = parts[1]
                    boot_time = time.mktime((
                        int(boot_str[:4]), int(boot_str[4:6]), int(boot_str[6:8]),
                        int(boot_str[8:10]), int(boot_str[10:12]), int(boot_str[12:14]),
                        0, 0, 0
                    ))
                    uptime_secs = time.time() - boot_time
                    return format_uptime(uptime_secs)
        else:
            with open('/proc/uptime') as f:
                uptime_secs = float(f.readline().split()[0])
                return format_uptime(uptime_secs)
    except:
        pass
    return 'Unknown'

def format_uptime(seconds):
    days = int(seconds // 86400)
    hours = int((seconds % 86400) // 3600)
    minutes = int((seconds % 3600) // 60)
    parts = []
    if days > 0: parts.append(f'{days}d')
    if hours > 0: parts.append(f'{hours}h')
    if minutes > 0: parts.append(f'{minutes}m')
    if not parts: parts.append('< 1m')
    return ' '.join(parts)

@app.route('/api/admin/server', methods=['GET'])
def admin_server_info():
    if session.get('role') != 'admin':
        return jsonify({"success": False, "message": "Unauthorized"}), 401

    disk = shutil.disk_usage('/')
    memory = get_memory_info()
    cpu = get_cpu_info()

    return jsonify({
        "success": True,
        "data": {
            "platform": platform.system(),
            "hostname": platform.node(),
            "python_version": platform.python_version(),
            "disk": {
                "total": disk.total,
                "used": disk.used,
                "free": disk.free,
                "percent": round(disk.used / disk.total * 100, 1) if disk.total else 0
            },
            "memory": memory,
            "cpu": {
                "count": os.cpu_count() or 0,
                "percent": cpu.get('percent', 0)
            },
            "uptime": get_uptime()
        }
    }), 200

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# --- Shared /assets/* for both apps (code-split chunks etc.) ---
@app.route('/assets/<path:filename>')
def serve_shared_assets(filename):
    admin_file = os.path.join(ADMIN_DIR, 'assets', filename)
    if os.path.exists(admin_file) and os.path.isfile(admin_file):
        return send_from_directory(os.path.join(ADMIN_DIR, 'assets'), filename)
    client_file = os.path.join(CLIENT_DIR, 'assets', filename)
    if os.path.exists(client_file) and os.path.isfile(client_file):
        return send_from_directory(os.path.join(CLIENT_DIR, 'assets'), filename)
    return jsonify({"success": False, "message": "Not found"}), 404

# --- Admin static files & React Router fallback ---
@app.route('/admin/<path:subpath>')
def serve_admin_static(subpath):
    file_path = os.path.join(ADMIN_DIR, subpath)
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return send_from_directory(ADMIN_DIR, subpath)
    return send_from_directory(ADMIN_DIR, 'index.html')

# --- Client catch-all (static files & React Router fallback) ---
@app.route('/<path:subpath>')
def serve_client_static(subpath):
    if subpath.startswith('api/'):
        return jsonify({"success": False, "message": "Not found"}), 404
    file_path = os.path.join(CLIENT_DIR, subpath)
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return send_from_directory(CLIENT_DIR, subpath)
    return send_from_directory(CLIENT_DIR, 'index.html')

if __name__ == '__main__':
    app.run(debug=True, port=5000)