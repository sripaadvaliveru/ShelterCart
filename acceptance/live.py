"""Live SRS checks. Only generated demo_* schemas may receive fixtures."""
import json
import os
import re
import secrets
import subprocess
import sys
import time
from uuid import uuid4

import httpx
import psycopg
from dotenv import dotenv_values

from backend import access, database, postgres

SITE = "https://sheltercart.onrender.com"
URL = dotenv_values(".env.local")["DATABASE_URL_UNPOOLED"]


def connect(*, app=False):
    for attempt in range(5):
        try:
            return database.connect(URL) if app else psycopg.connect(URL, connect_timeout=15)
        except psycopg.OperationalError:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def snapshot(db):
    return [[tuple(r.values()) if isinstance(r, dict) else r for r in db.execute(f"SELECT * FROM public.{table} ORDER BY 1,2")]
            for table in ("products", "redemptions")]


def fixture(db, spec):
    token = os.environ["DEMO_TEST_KEY"]
    row = db.execute('''SELECT workspace FROM public.sheltercart_access
                        WHERE digest=%s AND expires_at > now()''',
                     (access.digest(token),)).fetchone()
    scope = row[0] if row else None
    if not scope or not re.fullmatch("demo_[0-9a-f]{32}", scope):
        raise ValueError("Fixtures require a disposable workspace")
    db.execute(f"SET LOCAL search_path TO {scope}")
    if spec == "sold":
        assert db.execute("UPDATE products SET quantity=0 WHERE id='P105'").rowcount == 1
        return
    prices, quantities, excluded = spec
    db.execute("DELETE FROM eligibility WHERE emergency='Flood'")
    for i, price in enumerate(prices):
        key = chr(65 + i)
        db.execute("""INSERT INTO products VALUES (%s,%s,'Food',%s,%s)
                      ON CONFLICT(id) DO UPDATE SET price=excluded.price,quantity=excluded.quantity""",
                   (key, "Fixture " + key, price, quantities[i] if i < len(quantities) else 2))
        if key not in excluded:
            db.execute("INSERT INTO eligibility VALUES ('Flood',%s)", (key,))


def run():
    scope = "demo_" + uuid4().hex
    key = secrets.token_urlsafe(32)
    for origin in (SITE + "/api", "https://sheltercart-api.onrender.com"):
        with httpx.Client(timeout=90) as client:
            status = client.get(origin + "/access").raise_for_status().json()
            assert not status["isolated"]
            assert status["canRedeem"] != status["protected"]
            assert client.get(origin + "/redemptions").status_code == (403 if status["protected"] else 200)
            if status["protected"]:
                assert client.post(origin + "/redeem", json={"matchId": "blocked"}).status_code == 403
            assert client.get(origin + "/access", headers={"X-Demo-Workspace": "x"*43}).status_code == 403
            print("Access checks PASS", origin, status, flush=True)
    with connect(app=True) as db:
        before = snapshot(db)
        db.execute(f"CREATE SCHEMA {scope}")
        db.execute(f"SET LOCAL search_path TO {scope}")
        assert postgres.schema(db)
        database.seed_catalogue(db)
        db.execute("""INSERT INTO public.sheltercart_access VALUES
                      (%s,%s,now()+interval '30 minutes')""", (access.digest(key), scope))
    try:
        subprocess.run(["node", "acceptance/browser.cjs", SITE, "live"],
                       env=dict(os.environ, DEMO_TEST_KEY=key, PYTHON=sys.executable), check=True)
    finally:
        with connect() as db:
            db.execute("DELETE FROM public.sheltercart_access WHERE digest=%s", (access.digest(key),))
            db.execute(f"DROP SCHEMA {scope} CASCADE")
            after = snapshot(db)
        print("Test workspace removed")
        assert before == after, "Shared data changed while tests were running"
        print("Shared inventory and receipts unchanged")


if __name__ == "__main__":
    if len(sys.argv) == 2:
        with connect() as connection:
            fixture(connection, json.loads(sys.argv[1]))
    else:
        run()
