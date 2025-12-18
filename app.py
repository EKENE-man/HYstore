from flask import Flask, render_template, request, redirect, session, url_for, flash
import mysql.connector
from flask_bcrypt import Bcrypt

app = Flask(__name__)
app.secret_key = "secret123"
bcrypt = Bcrypt(app)
import os

@app.context_processor
def utility_processor():
    def product_image(product):
        # Try a few candidate filenames based on product name and id
        name = product.get('name','').lower()
        # Generate a slug-like candidate
        slug = name.replace(' ','-').replace('(','').replace(')','').replace("'", '').replace(',', '').replace('/', '-')
        candidates = [
            f"images/{slug}.jpg",
            f"images/{slug}.png",
            f"images/{slug}.svg",
            # common explicit fallbacks
            'images/rice.jpg','images/beans.jpg','images/coke.jpg','images/water.jpg','images/detergent.jpg','images/soap.jpg',
            f"images/product-{product.get('id')}.svg"
        ]
        for c in candidates:
            path = os.path.join(app.static_folder, c)
            if os.path.exists(path):
                return url_for('static', filename=c)
        # final fallback
        return url_for('static', filename=f"images/product-{product.get('id')}.svg")
    return dict(product_image=product_image)

# Connect to MySQL (fall back to SQLite for development if MySQL not available)
using_sqlite = False
try:
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",  # XAMPP default password
        database="hystore_db"
    )
    cursor = db.cursor(dictionary=True)
except Exception as e:
    print("MySQL connection failed, falling back to SQLite for development:", e)
    import sqlite3
    db = sqlite3.connect('dev.db', check_same_thread=False)
    db.row_factory = sqlite3.Row
    raw_cursor = db.cursor()
    using_sqlite = True
    # Create tables if they don't exist (simple schema for development)
    raw_cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            email TEXT UNIQUE,
            password TEXT,
            role TEXT DEFAULT 'user'
        )
    """)
    raw_cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            price INTEGER,
            category TEXT
        )
    """)
    raw_cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            total INTEGER,
            address TEXT,
            phone TEXT,
            status TEXT DEFAULT 'Processing',
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    raw_cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            product_name TEXT,
            quantity INTEGER,
            price INTEGER
        )
    """)
    db.commit()
    # Wrap raw cursor to adapt %s placeholders and to return dict-like rows
    class SQLiteCursorWrapper:
        def __init__(self, cur, conn):
            self._cur = cur
            self._conn = conn
        def execute(self, q, params=()):
            q2 = q.replace('%s', '?')
            return self._cur.execute(q2, params)
        def fetchone(self):
            r = self._cur.fetchone()
            if r is None:
                return None
            return dict(r)
        def fetchall(self):
            rows = self._cur.fetchall()
            return [dict(r) for r in rows]
        @property
        def lastrowid(self):
            return self._cur.lastrowid
        def __getattr__(self, name):
            return getattr(self._cur, name)
    cursor = SQLiteCursorWrapper(raw_cursor, db)

    # --- Seed development data (only when empty) ---
    try:
        cursor.execute("SELECT * FROM products")
        prods = cursor.fetchall()
        if not prods:
            cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ("Bag of Rice (50kg)", 78000, "Groceries"))
            cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ("Beans (Paint Rubber)", 6500, "Groceries"))
            cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ("Coca-Cola (Pack)", 3500, "Drinks"))
            cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ("Table Water (Pack)", 1500, "Drinks"))
            cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ("Detergent", 2000, "Household"))
            db.commit()
    except Exception:
        pass

    try:
        cursor.execute("SELECT * FROM users WHERE email=%s", ("admin@hystore.com",))
        admin = cursor.fetchone()
        if not admin:
            pw = bcrypt.generate_password_hash("admin123").decode('utf-8')
            cursor.execute("INSERT INTO users (name,email,password,role) VALUES (%s,%s,%s,%s)", ("Admin","admin@hystore.com",pw,"admin"))
            db.commit()
    except Exception:
        pass

# ======================
# ROUTES
# ======================

@app.route('/')
def index():
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    return render_template("index.html", products=products)

# ----------------------
# Registration
# ----------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = bcrypt.generate_password_hash(request.form['password']).decode('utf-8')
        role = 'user'

        cursor.execute("INSERT INTO users (name,email,password,role) VALUES (%s,%s,%s,%s)", (name,email,password,role))
        db.commit()
        flash('Registration successful. Please login.')
        return redirect(url_for('login'))
    return render_template('register.html')

# ----------------------
# Login
# ----------------------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()

        if user and bcrypt.check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']
            if user['role'] == 'admin':
                return redirect('/admin_orders')
            else:
                return redirect('/user_orders')
        else:
            flash('Invalid email or password')
            return redirect(url_for('login'))

    return render_template('login.html')

# ----------------------
# Logout
# ----------------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/')

# ----------------------
# Add to cart (session)
# ----------------------
@app.route('/add_to_cart/<int:product_id>')
def add_to_cart(product_id):
    if 'cart' not in session:
        session['cart'] = {}
    cart = session['cart']

    if str(product_id) in cart:
        cart[str(product_id)] += 1
    else:
        cart[str(product_id)] = 1

    session['cart'] = cart
    return redirect('/')

@app.route('/update_cart/<int:product_id>/<action>')
def update_cart(product_id, action):
    if 'cart' not in session:
        return redirect('/cart')
    cart = session['cart']
    pid = str(product_id)
    if pid in cart:
        if action == 'inc':
            cart[pid] += 1
        elif action == 'dec':
            cart[pid] -= 1
            if cart[pid] <= 0:
                cart.pop(pid)
        elif action == 'remove':
            cart.pop(pid, None)
    session['cart'] = cart
    return redirect('/cart')

@app.route('/admin', methods=['GET','POST'])
def admin():
    if 'user_role' not in session or session['user_role'] != 'admin':
        return redirect('/login')
    if request.method == 'POST':
        name = request.form['name']
        price = request.form['price']
        cursor.execute("INSERT INTO products (name, price) VALUES (%s,%s)", (name, price))
        db.commit()
        return redirect('/admin')
    cursor.execute("SELECT * FROM products")
    products = cursor.fetchall()
    return render_template('admin.html', products=products)

@app.route('/delete_product/<int:product_id>')
def delete_product(product_id):
    if 'user_role' not in session or session['user_role'] != 'admin':
        return redirect('/login')
    cursor.execute("DELETE FROM products WHERE id=%s", (product_id,))
    db.commit()
    return redirect('/admin')

# ----------------------
# Cart page
# ----------------------
@app.route('/cart')
def cart():
    cart_items = []
    total = 0
    if 'cart' in session:
        for pid, qty in session['cart'].items():
            cursor.execute("SELECT * FROM products WHERE id=%s", (pid,))
            product = cursor.fetchone()
            product['quantity'] = qty
            product['subtotal'] = product['price'] * qty
            total += product['subtotal']
            cart_items.append(product)
    return render_template('cart.html', cart_items=cart_items, total=total)

# ----------------------
# Checkout page
# ----------------------
@app.route('/checkout', methods=['GET','POST'])
def checkout():
    if 'user_id' not in session:
        return redirect('/login')

    # Build cart summary for display
    cart_items = []
    total = 0
    if 'cart' in session:
        for pid, qty in session['cart'].items():
            cursor.execute("SELECT * FROM products WHERE id=%s", (pid,))
            product = cursor.fetchone()
            product['quantity'] = qty
            product['subtotal'] = product['price'] * qty
            total += product['subtotal']
            cart_items.append(product)

    if request.method == 'POST':
        address = request.form['address']
        phone = request.form['phone']
        user_id = session['user_id']

        # Insert order (including address and phone)
        cursor.execute("INSERT INTO orders (user_id, total, address, phone) VALUES (%s,%s,%s,%s)", (user_id, total, address, phone))
        db.commit()
        order_id = cursor.lastrowid

        # Insert order items
        for pid, qty in session['cart'].items():
            cursor.execute("SELECT * FROM products WHERE id=%s", (pid,))
            product = cursor.fetchone()
            cursor.execute(
                "INSERT INTO order_items (order_id, product_name, quantity, price) VALUES (%s,%s,%s,%s)",
                (order_id, product['name'], qty, product['price'])
            )
        db.commit()
        session.pop('cart')
        return redirect('/user_orders')

    return render_template('checkout.html', cart_items=cart_items, total=total)

# ----------------------
# User Orders
# ----------------------
@app.route('/user_orders')
def user_orders():
    if 'user_id' not in session:
        return redirect('/login')
    user_id = session['user_id']
    cursor.execute("SELECT * FROM orders WHERE user_id=%s", (user_id,))
    orders = cursor.fetchall()
    for order in orders:
        cursor.execute("SELECT * FROM order_items WHERE order_id=%s", (order['id'],))
        order['items'] = cursor.fetchall()
    return render_template('user_orders.html', orders=orders)

# ----------------------
# Admin Orders
# ----------------------
@app.route('/admin_orders')
def admin_orders():
    if 'user_role' not in session or session['user_role'] != 'admin':
        return "Access denied"
    cursor.execute("SELECT orders.*, users.name AS customer_name FROM orders JOIN users ON orders.user_id = users.id")
    orders = cursor.fetchall()
    for order in orders:
        cursor.execute("SELECT * FROM order_items WHERE order_id=%s", (order['id'],))
        order['items'] = cursor.fetchall()
    return render_template('admin_orders.html', orders=orders)

# ----------------------
# Update order status (admin)
# ----------------------
@app.route('/update_status/<int:order_id>/<status>')
def update_status(order_id, status):
    if 'user_role' not in session or session['user_role'] != 'admin':
        return "Access denied"
    cursor.execute("UPDATE orders SET status=%s WHERE id=%s", (status, order_id))
    db.commit()
    return redirect('/admin_orders')

# ----------------------
# Dev: initialize sample data
# ----------------------
@app.route('/init')
def init_db():
    # Create an admin user and sample products for quick testing
    cursor.execute("SELECT * FROM users WHERE email=%s", ('admin@example.com',))
    if not cursor.fetchone():
        pw = bcrypt.generate_password_hash('admin123').decode('utf-8')
        cursor.execute("INSERT INTO users (name,email,password,role) VALUES (%s,%s,%s,%s)", ('Admin','admin@example.com', pw, 'admin'))
    # sample products
    cursor.execute("SELECT * FROM products LIMIT 1")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ('Bag of Rice (50kg)', 78000, 'Groceries'))
        cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ('Coca-Cola (Pack)', 3500, 'Drinks'))
        cursor.execute("INSERT INTO products (name, price, category) VALUES (%s,%s,%s)", ('Detergent', 2000, 'Household'))
    db.commit()
    return "Initialized"
# ======================
# Run app
# ======================
if __name__ == "__main__":
    app.run(debug=True)
