"""Opt in with TEST_POSTGRES_URL pointing at an isolated local test database."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
from pathlib import Path

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend import database
from backend.main import create_app
from backend.postgres import migrate

RESULTS = Path(__file__).resolve().parents[2] / "benchmarks" / "results"


@pytest.fixture
def url():
    base = os.getenv("TEST_POSTGRES_URL")
    if not base:
        pytest.skip("Set TEST_POSTGRES_URL for PostgreSQL integration")
    name = "test_" + uuid4().hex
    with psycopg.connect(base, autocommit=True) as admin:
        admin.execute(f"CREATE SCHEMA {name}")
        try:
            yield base + ("&" if "?" in base else "?") + "options=-csearch_path%3D" + name
        finally:
            admin.execute(f"DROP SCHEMA {name} CASCADE")


def redeem(client):
    search = {"example": True, "emergency": "Flood", "targetAmount": 1500}
    key = client.post("/match", json=search).raise_for_status().json()["matchId"]
    with ThreadPoolExecutor(2) as pool:
        receipts = list(pool.map(lambda _: client.post("/redeem", json={"matchId": key})
                                 .raise_for_status().json(), range(2)))
    assert receipts[0] == receipts[1]


def test_transfer(url, tmp_path):
    source = tmp_path / "source.sqlite3"
    with TestClient(create_app(source, RESULTS)) as client:
        redeem(client)
        receipts = client.get('/redemptions').json()
    before = source.read_bytes()
    assert migrate(source, url)["redemptions"] == 1
    with pytest.raises(ValueError, match="already initialized"):
        migrate(source, url)
    assert source.read_bytes() == before
    with TestClient(create_app(url, RESULTS)) as client:
        assert client.get("/inventory").json() == database.inventory(source)
        assert client.get("/redemptions").json() == receipts
        assert database.receipts(url) == database.receipts(source)
        rows = client.get("/benchmarks").json()
        expected = database.benchmarks(source)
        assert len(rows) == len(expected) > 0
        for a, b in zip(rows, expected):
            for key, value in b.items():
                if isinstance(value, float):
                    assert a[key] == pytest.approx(value)
                else:
                    assert a[key] == value


def test_fresh_install(url):
    with TestClient(create_app(url, RESULTS)) as client:
        assert len(client.get("/inventory").json()) == 120
        assert client.get("/benchmarks").json()
        redeem(client)
    with TestClient(create_app(url, RESULTS)) as client:
        assert len(client.get("/redemptions").json()) == 1
