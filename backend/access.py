"""Optional demo write access. Issue keys locally, never over HTTP."""
import hashlib
import os
import re
import secrets
from contextvars import ContextVar
from pathlib import Path

import psycopg
from dotenv import load_dotenv

workspace = ContextVar("workspace", default=None)


def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()


def install(db):
    db.execute("""CREATE TABLE IF NOT EXISTS public.sheltercart_access (
        digest TEXT PRIMARY KEY,
        workspace TEXT NOT NULL DEFAULT 'public',
        expires_at TIMESTAMPTZ NOT NULL
    )""")


def resolve(url, key):
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", key):
        return None
    with psycopg.connect(url, connect_timeout=10) as db:
        row = db.execute("""SELECT workspace FROM public.sheltercart_access
                            WHERE digest=%s AND expires_at > now()""", (digest(key),)).fetchone()
    if row and re.fullmatch(r"public|demo_[0-9a-f]{32}", row[0]):
        return row[0]
    return None


def issue():
    load_dotenv(".env.local")
    key = secrets.token_urlsafe(32)
    output = Path(".env.volunteer")
    with psycopg.connect(os.environ["DATABASE_URL_UNPOOLED"]) as db:
        install(db)
        db.execute("""INSERT INTO public.sheltercart_access(digest,expires_at)
                      VALUES (%s,now()+interval '30 days')""", (digest(key),))
        with output.open("x", encoding="ascii") as file:
            file.write(key + "\n")
    print("Volunteer key saved in .env.volunteer for 30 days. Keep it private.")


if __name__ == "__main__":
    issue()
