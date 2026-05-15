import sqlite3
import hashlib
import secrets
import os
from pathlib import Path
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS

app = Flask(__name__, static_folder='.', static_url_path='')
CORS(app, resources={r"/api/*": {"origins": "*", "allow_headers": ["Authorization", "Content-Type"]}})

DB_PATH = 'database.db'
UPLOAD_FOLDER = Path('images')
UPLOAD_FOLDER.mkdir(exist_ok=True)
ALLOWED_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif'}

def hash_pw(pw):
    return hashlib.sha256(pw.encode('utf-8')).hexdigest()

def gen_token():
    return secrets.token_hex(32)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS product (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, ply_type INTEGER NOT NULL, color TEXT NOT NULL,
        length REAL NOT NULL, width REAL NOT NULL, height REAL NOT NULL,
        price_estimate REAL NOT NULL, image_url TEXT
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS quote_request (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_name TEXT NOT NULL, customer_email TEXT NOT NULL, customer_phone TEXT NOT NULL,
        company TEXT, city TEXT, delivery_timeline TEXT, notes TEXT,
        status TEXT DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS quote_item (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        quote_id INTEGER NOT NULL, product_id INTEGER NOT NULL, quantity INTEGER NOT NULL,
        FOREIGN KEY (quote_id) REFERENCES quote_request(id),
        FOREIGN KEY (product_id) REFERENCES product(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS admin_user (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL,
        name TEXT NOT NULL, role TEXT DEFAULT 'admin',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS admin_session (
        token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires_at TIMESTAMP NOT NULL,
        FOREIGN KEY (user_id) REFERENCES admin_user(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS password_reset (
        token TEXT PRIMARY KEY, email TEXT NOT NULL, expires_at TIMESTAMP NOT NULL
    )''')

    # Safe migration for quote_request
    existing = {r[1] for r in c.execute("PRAGMA table_info(quote_request)")}
    for col, typ in [('company','TEXT'),('city','TEXT'),('delivery_timeline','TEXT'),('notes','TEXT')]:
        if col not in existing:
            c.execute(f"ALTER TABLE quote_request ADD COLUMN {col} {typ}")

    # Seed default superadmin
    if not c.execute("SELECT id FROM admin_user WHERE email='sapackers@gmail.com'").fetchone():
        c.execute("INSERT INTO admin_user (email, password_hash, name, role) VALUES (?,?,?,?)",
                  ('sapackers@gmail.com', hash_pw('amman@123'), 'SA Packers Admin', 'superadmin'))

    conn.commit()
    conn.close()

init_db()

# ─── Auth Middleware ───────────────────────────────────────────────────────────
def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
        if not token:
            return jsonify({'error': 'Unauthorized'}), 401
        conn = get_db()
        row = conn.execute(
            """SELECT s.user_id, u.email, u.name, u.role
               FROM admin_session s JOIN admin_user u ON u.id = s.user_id
               WHERE s.token = ? AND s.expires_at > datetime('now')""",
            (token,)
        ).fetchone()
        conn.close()
        if not row:
            return jsonify({'error': 'Session expired or invalid'}), 401
        request.admin = dict(row)
        return f(*args, **kwargs)
    return decorated

# ─── AUTH ─────────────────────────────────────────────────────────────────────
@app.route('/api/auth/login', methods=['POST'])
def login():
    data = request.json or {}
    email = data.get('email', '').lower().strip()
    pw = data.get('password', '')
    conn = get_db()
    user = conn.execute(
        "SELECT * FROM admin_user WHERE email=? AND password_hash=?",
        (email, hash_pw(pw))
    ).fetchone()
    if not user:
        conn.close()
        return jsonify({'error': 'Invalid email or password'}), 401
    token = gen_token()
    expires = (datetime.utcnow() + timedelta(days=1)).strftime('%Y-%m-%d %H:%M:%S')
    conn.execute("INSERT INTO admin_session (token, user_id, expires_at) VALUES (?,?,?)",
                 (token, user['id'], expires))
    conn.commit()
    conn.close()
    return jsonify({'token': token, 'name': user['name'], 'email': user['email'], 'role': user['role']})

@app.route('/api/auth/logout', methods=['POST'])
@require_auth
def logout():
    token = request.headers.get('Authorization', '').replace('Bearer ', '').strip()
    conn = get_db(); conn.execute("DELETE FROM admin_session WHERE token=?", (token,)); conn.commit(); conn.close()
    return jsonify({'message': 'Logged out'})

@app.route('/api/auth/me', methods=['GET'])
@require_auth
def me():
    return jsonify(request.admin)

@app.route('/api/auth/forgot-password', methods=['POST'])
def forgot_password():
    email = (request.json or {}).get('email', '').lower().strip()
    conn = get_db()
    user = conn.execute("SELECT id FROM admin_user WHERE email=?", (email,)).fetchone()
    if not user:
        conn.close()
        return jsonify({'error': 'No admin account with that email'}), 404
    token = secrets.token_hex(4).upper()
    expires = (datetime.utcnow() + timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')
    conn.execute("DELETE FROM password_reset WHERE email=?", (email,))
    conn.execute("INSERT INTO password_reset (token, email, expires_at) VALUES (?,?,?)", (token, email, expires))
    conn.commit(); conn.close()
    return jsonify({'message': 'Reset token generated', 'reset_token': token})

@app.route('/api/auth/reset-password', methods=['POST'])
def reset_password():
    data = request.json or {}
    token = data.get('token', '').upper().strip()
    new_pw = data.get('new_password', '')
    if len(new_pw) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    conn = get_db()
    reset = conn.execute("SELECT * FROM password_reset WHERE token=? AND expires_at > datetime('now')", (token,)).fetchone()
    if not reset:
        conn.close()
        return jsonify({'error': 'Invalid or expired reset token'}), 400
    conn.execute("UPDATE admin_user SET password_hash=? WHERE email=?", (hash_pw(new_pw), reset['email']))
    conn.execute("DELETE FROM password_reset WHERE token=?", (token,))
    conn.commit(); conn.close()
    return jsonify({'message': 'Password reset successfully'})

# ─── ADMIN USERS ──────────────────────────────────────────────────────────────
@app.route('/api/admin/users', methods=['GET'])
@require_auth
def get_admin_users():
    conn = get_db()
    users = [dict(r) for r in conn.execute("SELECT id, email, name, role, created_at FROM admin_user ORDER BY id").fetchall()]
    conn.close()
    return jsonify(users)

@app.route('/api/admin/users', methods=['POST'])
@require_auth
def create_admin_user():
    if request.admin.get('role') != 'superadmin':
        return jsonify({'error': 'Only superadmin can create users'}), 403
    data = request.json or {}
    try:
        conn = get_db()
        conn.execute("INSERT INTO admin_user (email, password_hash, name, role) VALUES (?,?,?,?)",
                     (data['email'].lower(), hash_pw(data['password']), data['name'], data.get('role','admin')))
        conn.commit(); conn.close()
        return jsonify({'message': 'User created'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/users/<int:uid>', methods=['DELETE'])
@require_auth
def delete_admin_user(uid):
    if request.admin.get('role') != 'superadmin':
        return jsonify({'error': 'Only superadmin can delete users'}), 403
    conn = get_db()
    conn.execute("DELETE FROM admin_user WHERE id=?", (uid,))
    conn.execute("DELETE FROM admin_session WHERE user_id=?", (uid,))
    conn.commit(); conn.close()
    return jsonify({'message': 'User deleted'})

# ─── PRODUCTS (PUBLIC) ────────────────────────────────────────────────────────
@app.route('/api/products', methods=['GET'])
def get_products():
    ply = request.args.get('ply'); color = request.args.get('color')
    conn = get_db()
    q = "SELECT * FROM product WHERE 1=1"; params = []
    if ply:
        pl = ply.split(','); q += " AND ply_type IN ({})".format(','.join('?'*len(pl))); params.extend(pl)
    if color:
        cl = color.split(','); q += " AND color IN ({})".format(','.join('?'*len(cl))); params.extend(cl)
    rows = conn.execute(q, params).fetchall(); conn.close()
    result = []
    for row in rows:
        p = dict(row)
        img = p.get('image_url') or ''
        p['image_url'] = f"<img src='{img}' alt='Box' style='width:100%;height:100%;object-fit:cover;border-radius:8px;'>"
        result.append(p)
    return jsonify(result)

# ─── PRODUCTS (ADMIN) ─────────────────────────────────────────────────────────
@app.route('/api/admin/products', methods=['GET'])
@require_auth
def admin_get_products():
    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM product ORDER BY ply_type, name").fetchall()]
    conn.close()
    return jsonify(rows)

@app.route('/api/admin/products', methods=['POST'])
@require_auth
def add_product():
    d = request.json or {}
    try:
        conn = get_db()
        conn.execute("INSERT INTO product (name,ply_type,color,length,width,height,price_estimate,image_url) VALUES (?,?,?,?,?,?,?,?)",
                     (d['name'], int(d['ply_type']), d['color'], float(d['length']), float(d['width']),
                      float(d['height']), float(d['price_estimate']), d.get('image_url','')))
        conn.commit(); conn.close()
        return jsonify({'message': 'Product added'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/products/<int:pid>', methods=['PATCH'])
@require_auth
def update_product(pid):
    d = request.json or {}
    try:
        conn = get_db()
        fields, vals = [], []
        for f in ['name','ply_type','color','length','width','height','price_estimate','image_url']:
            if f in d:
                fields.append(f"{f}=?")
                vals.append(float(d[f]) if f in ['length','width','height','price_estimate'] else (int(d[f]) if f=='ply_type' else d[f]))
        vals.append(pid)
        conn.execute(f"UPDATE product SET {', '.join(fields)} WHERE id=?", vals)
        conn.commit(); conn.close()
        return jsonify({'message': 'Product updated'})
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/admin/products/<int:pid>', methods=['DELETE'])
@require_auth
def delete_product(pid):
    conn = get_db()
    conn.execute("DELETE FROM product WHERE id=?", (pid,))
    conn.commit(); conn.close()
    return jsonify({'message': 'Product deleted'})

# ─── QUOTES (PUBLIC SUBMIT) ───────────────────────────────────────────────────
@app.route('/api/quotes', methods=['POST'])
def submit_quote():
    data = request.json or {}
    try:
        conn = get_db(); cur = conn.cursor()
        cur.execute("INSERT INTO quote_request (customer_name,customer_email,customer_phone,company,city,delivery_timeline,notes) VALUES (?,?,?,?,?,?,?)",
                    (data.get('name','Guest'), data.get('email','N/A'), data.get('phone','N/A'),
                     data.get('company',''), data.get('city',''), data.get('delivery_timeline',''), data.get('notes','')))
        qid = cur.lastrowid
        for item in data.get('items',[]):
            cur.execute("INSERT INTO quote_item (quote_id,product_id,quantity) VALUES (?,?,?)", (qid, item['product_id'], item['quantity']))
        conn.commit(); conn.close()
        return jsonify({'message': 'Quote submitted', 'quote_id': qid}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 400

# ─── QUOTES (ADMIN) ───────────────────────────────────────────────────────────
@app.route('/api/quotes', methods=['GET'])
@require_auth
def get_quotes():
    conn = get_db()
    quotes = [dict(r) for r in conn.execute("SELECT * FROM quote_request ORDER BY created_at DESC").fetchall()]
    for q in quotes:
        q['items'] = [dict(i) for i in conn.execute(
            "SELECT qi.quantity, p.name, p.ply_type, p.price_estimate FROM quote_item qi JOIN product p ON p.id=qi.product_id WHERE qi.quote_id=?", (q['id'],)
        ).fetchall()]
    conn.close()
    return jsonify(quotes)

@app.route('/api/quotes/<int:qid>/status', methods=['PATCH'])
@require_auth
def update_quote_status(qid):
    status = (request.json or {}).get('status', 'Pending')
    if status not in {'Pending','Reviewed','Confirmed','Rejected'}:
        return jsonify({'error': 'Invalid status'}), 400
    conn = get_db()
    conn.execute("UPDATE quote_request SET status=? WHERE id=?", (status, qid))
    conn.commit(); conn.close()
    return jsonify({'message': 'Status updated'})

# ─── QUOTE TRACKING (PUBLIC) ──────────────────────────────────────────────────
@app.route('/api/quotes/track/<int:qid>', methods=['GET'])
def track_quote(qid):
    conn = get_db()
    q = conn.execute("SELECT id, customer_name, status, created_at, delivery_timeline, city FROM quote_request WHERE id=?", (qid,)).fetchone()
    if not q:
        conn.close()
        return jsonify({'error': 'Quote not found. Please check your quote ID.'}), 404
    q = dict(q)
    q['items'] = [dict(i) for i in conn.execute(
        "SELECT p.name, p.ply_type, qi.quantity FROM quote_item qi JOIN product p ON p.id=qi.product_id WHERE qi.quote_id=?", (qid,)
    ).fetchall()]
    conn.close()
    return jsonify(q)

# ─── ANALYTICS (ADMIN) ────────────────────────────────────────────────────────
@app.route('/api/admin/analytics', methods=['GET'])
@require_auth
def get_analytics():
    conn = get_db()
    by_status = {r['status']: r['cnt'] for r in conn.execute(
        "SELECT status, COUNT(*) as cnt FROM quote_request GROUP BY status"
    ).fetchall()}
    daily = [dict(r) for r in conn.execute(
        "SELECT date(created_at) as day, COUNT(*) as cnt FROM quote_request WHERE created_at >= date('now','-30 days') GROUP BY day ORDER BY day"
    ).fetchall()]
    top_products = [dict(r) for r in conn.execute(
        "SELECT p.name, SUM(qi.quantity) as total FROM quote_item qi JOIN product p ON p.id=qi.product_id GROUP BY p.id ORDER BY total DESC LIMIT 6"
    ).fetchall()]
    revenue_est = conn.execute(
        "SELECT COALESCE(SUM(p.price_estimate * qi.quantity), 0) as rev FROM quote_item qi JOIN product p ON p.id=qi.product_id"
    ).fetchone()['rev']
    conn.close()
    return jsonify({
        'by_status': by_status,
        'daily_quotes': daily,
        'top_products': top_products,
        'revenue_estimate': round(revenue_est, 2)
    })

# ─── IMAGE UPLOAD ──────────────────────────────────────────────────────────────
@app.route('/api/admin/upload-image', methods=['POST'])
@require_auth
def upload_image():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    f = request.files['file']
    if not f.filename:
        return jsonify({'error': 'Empty filename'}), 400
    ext = Path(f.filename).suffix.lower()
    if ext not in ALLOWED_EXTS:
        return jsonify({'error': f'File type {ext} not allowed. Use: jpg, png, webp, gif'}), 400
    safe_name = secrets.token_hex(8) + ext
    save_path = UPLOAD_FOLDER / safe_name
    f.save(str(save_path))
    return jsonify({'url': f'images/{safe_name}', 'filename': safe_name})

# ─── SERVE STATIC FILES ────────────────────────────────────────────────────────
@app.route('/<path:filename>')
def serve_static(filename):
    return send_from_directory('.', filename)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
