import sqlite3
from contextlib import closing
from pathlib import Path

PRODUCTS = [
    ("P101", "Water pack", "Water", 100, 32),
    ("P102", "Sanitation kit", "Cleaning", 300, 18),
    ("P103", "Blanket", "Bedding", 500, 24),
    ("P104", "Hygiene kit", "Hygiene", 700, 12),
    ("P105", "Family food kit", "Food", 800, 16),
    ("P106", "Cooking kit", "Kitchen", 900, 4),
]


def connect(path: Path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def initialise(path: Path):
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
            price INTEGER NOT NULL CHECK(price > 0),
            quantity INTEGER NOT NULL CHECK(quantity >= 0)
        ) STRICT""")
        db.execute("""CREATE TABLE IF NOT EXISTS eligibility (
            emergency TEXT NOT NULL, product_id TEXT REFERENCES products(id),
            PRIMARY KEY (emergency, product_id)
        ) STRICT""")
        if db.execute("PRAGMA user_version").fetchone()[0] == 0:
            db.executemany("INSERT INTO products VALUES (?,?,?,?,?)", PRODUCTS)
            db.execute("INSERT INTO eligibility SELECT 'Flood', id FROM products")
            db.execute("PRAGMA user_version = 1")


def supplies(path: Path, emergency: str, categories: list[str]):
    sql = """SELECT p.* FROM products p JOIN eligibility e ON e.product_id=p.id
             WHERE e.emergency=? AND p.quantity>0"""
    if categories:
        sql += " AND p.category IN (" + ",".join("?" for _ in categories) + ")"
    with closing(connect(path)) as db:
        rows = db.execute(sql + " ORDER BY p.price, p.id", [emergency, *categories])
        return [dict(row) for row in rows]
