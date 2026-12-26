from contextlib import closing

from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import create_app


def test_catalogue(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/supplies?emergency=Unknown").status_code == 422
        assert [p["id"] for p in client.get("/supplies?emergency=Cyclone").json()] == [
            "P101", "P102", "P103", "P105"]
        assert client.get("/supplies?emergency=Cyclone&categories=Hygiene").json() == []
        assert len(client.get("/inventory").json()) == 6
        rows = client.get("/supplies?emergency=Flood").json()
        assert [p["price"] for p in rows] == [100, 300, 500, 700, 800, 900]
        assert sum(p["quantity"] for p in rows) == 106
        pair = client.get("/supplies?emergency=Flood&categories=Food&categories=Hygiene")
        assert [p["id"] for p in pair.json()] == ["P104", "P105"]


def test_restart_preserves_stock(tmp_path):
    path = tmp_path / "test.sqlite3"
    with TestClient(create_app(path)), closing(connect(path)) as db, db:
        db.execute("UPDATE products SET quantity=0 WHERE id='P101'")
    with TestClient(create_app(path)) as client:
        assert len(client.get("/supplies?emergency=Flood").json()) == 5
