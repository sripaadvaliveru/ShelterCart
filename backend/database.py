import sqlite3
import json
from datetime import datetime, timezone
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
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            db.executemany("INSERT INTO products VALUES (?,?,?,?,?)", PRODUCTS)
            db.execute("INSERT INTO eligibility SELECT 'Flood', id FROM products")
        db.execute("""CREATE TABLE IF NOT EXISTS redemptions (
            match_id TEXT PRIMARY KEY, first_id TEXT NOT NULL REFERENCES products(id),
            second_id TEXT NOT NULL REFERENCES products(id), receipt TEXT NOT NULL,
            CHECK(first_id <> second_id)
        ) STRICT""")
        db.execute("""CREATE TABLE IF NOT EXISTS benchmark_runs (
            id INTEGER PRIMARY KEY, seed INTEGER NOT NULL, size INTEGER NOT NULL,
            scenario TEXT NOT NULL, target INTEGER NOT NULL, method TEXT NOT NULL,
            run_number INTEGER NOT NULL, elapsed_ms REAL NOT NULL,
            comparisons INTEGER NOT NULL, peak_mb REAL, pair_ids TEXT, total INTEGER,
            agreement INTEGER NOT NULL CHECK(agreement IN (0,1)), environment TEXT NOT NULL,
            UNIQUE(seed,size,scenario,target,method,run_number,environment)
        ) STRICT""")
        if version < 3:
            for emergency, codes in {
                "Cyclone": [101, 102, 103, 105],
                "Earthquake": [101, 103, 104, 105, 106],
                "Heatwave": [101, 104, 105],
                "Cold wave": [101, 103, 105, 106],
            }.items():
                db.executemany(
                    "INSERT OR IGNORE INTO eligibility SELECT ?, id FROM products WHERE id=?",
                    [(emergency, f"P{code}") for code in codes],
                )
            db.execute("PRAGMA user_version = 3")


def inventory(path):
    with closing(connect(path)) as db:
        products = {row["id"]: dict(row, emergencies=[]) for row in
                    db.execute("SELECT * FROM products ORDER BY price, id")}
        for emergency, key in db.execute("SELECT emergency, product_id FROM eligibility"):
            products[key]["emergencies"].append(emergency)
        return list(products.values())


def receipts(path):
    with closing(connect(path)) as db:
        return [json.loads(row[0]) for row in
                db.execute("SELECT receipt FROM redemptions ORDER BY rowid DESC")]


def supplies(path: Path, emergency: str, categories: list[str]):
    sql = """SELECT p.* FROM products p JOIN eligibility e ON e.product_id=p.id
             WHERE e.emergency=? AND p.quantity>0"""
    if categories:
        sql += " AND p.category IN (" + ",".join("?" for _ in categories) + ")"
    with closing(connect(path)) as db:
        rows = db.execute(sql + " ORDER BY p.price, p.id", [emergency, *categories])
        return [dict(row) for row in rows]


class StaleMatch(Exception):
    """A selected supply no longer meets the original search conditions."""


def redeem(path, match_id, pending):
    # Take the writer lock before checking for a replay, even across connections.
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        saved = db.execute("SELECT receipt FROM redemptions WHERE match_id=?", (match_id,)).fetchone()
        if saved:
            return json.loads(saved["receipt"])
        if pending is None:
            return None

        request, products = pending
        first, second = products
        if first.id == second.id or first.price + second.price != request.targetAmount:
            raise StaleMatch
        stock = []
        for item in products:
            updated = db.execute("""
                UPDATE products SET quantity=quantity-1
                WHERE id=? AND price=? AND category=? AND quantity>0
                  AND EXISTS (SELECT 1 FROM eligibility WHERE product_id=products.id AND emergency=?)
                RETURNING id, name, category, price, quantity
            """, (item.id, item.price, item.category, request.emergency)).fetchone()
            if updated is None:
                raise StaleMatch
            stock.append(dict(updated))

        receipt = {
            **request.model_dump(), "matchId": match_id,
            "redeemedAt": datetime.now(timezone.utc).isoformat(),
            "pairIds": [first.id, second.id], "total": request.targetAmount,
            "remaining": 0, "updatedStock": stock,
        }
        db.execute("INSERT INTO redemptions VALUES (?,?,?,?)",
                   (match_id, first.id, second.id, json.dumps(receipt)))
        return receipt


def benchmarks(path):
    with closing(connect(path)) as db:
        rows = db.execute("""
            SELECT size, scenario, method, seed, target, environment,
                   AVG(elapsed_ms) AS meanTimeMs, AVG(comparisons) AS meanComparisons,
                   CASE WHEN COUNT(peak_mb)=COUNT(*) THEN AVG(peak_mb) END AS meanPeakMb,
                   SUM(agreement) AS agreements, COUNT(*) AS runs, GROUP_CONCAT(id) AS ids
            FROM benchmark_runs GROUP BY size, scenario, method, seed, target, environment
            ORDER BY size, scenario, method
        """)
        results = []
        for row in rows:
            result = dict(row)
            result["runIds"] = sorted(map(int, result.pop("ids").split(",")))
            results.append(result)
        return results
