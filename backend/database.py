import csv
import sqlite3
import json
from datetime import datetime, timezone
from contextlib import closing
from pathlib import Path

EXAMPLE_IDS = ("P101", "P102", "P103", "P104", "P105", "P106")

# Prepacked stock has one SKU. Contents are descriptive, never extra inventory rows.
KITS = {
    "P102": ["Bucket", "Scrub brush", "Cleaning liquid", "Cleaning cloth"],
    "P104": ["Bath soap", "2 toothbrushes", "Toothpaste", "Hand towel"],
    "P105": ["Rice (5 kg)", "Lentils (1 kg)", "Cooking oil (1 L)", "2 biscuit packs"],
    "P106": ["Lidded pot", "Saucepan", "2 steel bowls", "Ladle"],
    "P261": ["Tent body", "Rainfly", "Support poles", "Tent pegs"],
    "P272": ["Solar lantern", "Charging cable", "Hanging strap"],
    "P288": ["Cotton sleepsuit", "Baby cap", "Pair of socks"],
    "P301": ["Gauze pads", "Bandage roll", "Medical tape", "Adhesive plasters"],
}


def product(row):
    return dict(row, contents=KITS.get(row["id"], []))


def seed_catalogue(db):
    """Install the extended demo once. Preserve live quantities and prices."""
    with Path(__file__).with_name("catalogue.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate catalogue ID")
    for row in rows:
        key = row["id"]
        if key in EXAMPLE_IDS:
            # The original six use shorter category labels in v3.
            db.execute("""INSERT INTO products VALUES (:id,:name,:category,:price,:quantity)
                          ON CONFLICT(id) DO UPDATE SET category=excluded.category""", row)
        else:
            db.execute("INSERT INTO products VALUES (:id,:name,:category,:price,:quantity)", row)
        db.executemany("INSERT OR IGNORE INTO eligibility VALUES (?, ?)",
                       [(e, key) for e in row["emergencies"].split("|")])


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
        db.execute("""CREATE TABLE IF NOT EXISTS python_peaks (
            run_id INTEGER PRIMARY KEY REFERENCES benchmark_runs(id) ON DELETE CASCADE,
            peak_bytes INTEGER NOT NULL CHECK(peak_bytes >= 0)
        ) STRICT""")
        if version < 4:
            seed_catalogue(db)
            db.execute("PRAGMA user_version = 4")


def inventory(path):
    with closing(connect(path)) as db:
        products = {row["id"]: dict(product(row), emergencies=[]) for row in
                    db.execute("SELECT * FROM products ORDER BY price, id")}
        for emergency, key in db.execute("SELECT emergency, product_id FROM eligibility"):
            products[key]["emergencies"].append(emergency)
        return list(products.values())


def receipts(path):
    with closing(connect(path)) as db:
        return [json.loads(row[0]) for row in
                db.execute("SELECT receipt FROM redemptions ORDER BY rowid DESC")]


def supplies(path: Path, emergency: str, categories: list[str], example: bool = False,
             kits_only: bool = False):
    sql = """SELECT p.* FROM products p JOIN eligibility e ON e.product_id=p.id
             WHERE e.emergency=? AND p.quantity>0"""
    if categories:
        sql += " AND p.category IN (" + ",".join("?" for _ in categories) + ")"
    with closing(connect(path)) as db:
        rows = db.execute(sql + " ORDER BY p.price, p.id", [emergency, *categories])
        return [product(row) for row in rows if (not example or row["id"] in EXAMPLE_IDS)
                and (not kits_only or row["id"] in KITS)]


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
            if updated is None or item.contents != KITS.get(item.id, []):
                raise StaleMatch
            stock.append(product(updated))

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
                   CASE WHEN COUNT(peak_bytes)=COUNT(*) THEN AVG(peak_bytes)/1000000.0 END AS meanPythonPeakMb,
                   SUM(agreement) AS agreements, COUNT(*) AS runs, GROUP_CONCAT(id) AS ids
            FROM benchmark_runs LEFT JOIN python_peaks ON run_id=id
            GROUP BY size, scenario, method, seed, target, environment
            ORDER BY size, scenario, method
        """)
        results = []
        for row in rows:
            result = dict(row)
            result["runIds"] = sorted(map(int, result.pop("ids").split(",")))
            results.append(result)
        return results
