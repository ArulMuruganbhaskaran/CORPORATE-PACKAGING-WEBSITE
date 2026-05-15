import sqlite3

DB_PATH = 'database.db'

def init_db(conn):
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS product (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            ply_type INTEGER NOT NULL,
            color TEXT NOT NULL,
            length REAL NOT NULL,
            width REAL NOT NULL,
            height REAL NOT NULL,
            price_estimate REAL NOT NULL,
            image_url TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS quote_request (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            customer_email TEXT NOT NULL,
            customer_phone TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS quote_item (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quote_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            FOREIGN KEY (quote_id) REFERENCES quote_request (id),
            FOREIGN KEY (product_id) REFERENCES product (id)
        )
    ''')
    conn.commit()

def seed_data():
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)
    c = conn.cursor()

    # Clear existing products
    c.execute("DELETE FROM product")
    c.execute("DELETE FROM sqlite_sequence WHERE name='product'")

    products = [
        # name, ply_type, color, length, width, height, price_estimate, image_url
        ("Standard Shipping Box - 3 Ply",  3, "Brown",          12, 10,  8, 15.00, "images/machine-main.jpg"),
        ("Heavy Duty Box - 5 Ply",         5, "Brown",          18, 14, 12, 32.50, "images/machine-2.jpg"),
        ("Premium White Box - 3 Ply",      3, "White",          10,  8,  6, 22.00, "images/storage-unit.jpg"),
        ("Custom Printed Box - 5 Ply",     5, "Custom Printed", 16, 12, 10, 45.00, "images/jump-machine.jpg"),
        ("Industrial Crate Box - 7 Ply",   7, "Brown",          24, 18, 16, 63.33, "images/working-employee.jpg"),
        ("Compact Mailer Box - 3 Ply",     3, "Brown",           8,  6,  4, 12.00, "images/machine-image.jpg"),
        ("Large Storage Box - 5 Ply",      5, "Brown",          22, 16, 14, 48.00, "images/storage-unit.jpg"),
        ("Fragile Item Box - 7 Ply",       7, "White",          14, 14, 14, 58.67, "images/jump-machine.jpg"),
        ("E-Commerce Box - 3 Ply",         3, "White",          14, 10,  6, 17.33, "images/machine-2.jpg"),
        ("Archive Document Box - 5 Ply",   5, "Brown",          16, 12, 10, 28.00, "images/working-employee.jpg"),
        ("Electronics Packaging - 7 Ply",  7, "Custom Printed", 20, 16, 12, 70.00, "images/machine-image.jpg"),
        ("Food Grade Box - 3 Ply",         3, "White",          12, 12,  8, 22.67, "images/machine-main.jpg"),
    ]

    c.executemany('''
        INSERT INTO product (name, ply_type, color, length, width, height, price_estimate, image_url)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', products)

    conn.commit()
    conn.close()
    print("Database seeded successfully with {} products!".format(len(products)))

if __name__ == "__main__":
    seed_data()
