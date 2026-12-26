from contextlib import closing

from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import create_app


def test_catalogue(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/supplies?example=true&emergency=Unknown").status_code == 422
        assert [p["id"] for p in client.get("/supplies?example=true&emergency=Cyclone").json()] == [
            "P101", "P102", "P103", "P105"]
        assert client.get("/supplies?example=true&emergency=Cyclone&categories=Hygiene").json() == []
        assert len(client.get("/inventory").json()) == 120
        rows = client.get("/supplies?example=true&emergency=Flood").json()
        assert [p["price"] for p in rows] == [100, 300, 500, 700, 800, 900]
        assert sum(p["quantity"] for p in rows) == 106
        pair = client.get("/supplies?example=true&emergency=Flood&categories=Food%20%26%20Nutrition&categories=Hygiene")
        assert [p["id"] for p in pair.json()] == ["P104", "P105"]


def test_restart_preserves_stock(tmp_path):
    path = tmp_path / "test.sqlite3"
    with TestClient(create_app(path)), closing(connect(path)) as db, db:
        db.execute("UPDATE products SET quantity=0 WHERE id='P101'")
    with TestClient(create_app(path)) as client:
        assert len(client.get("/supplies?example=true&emergency=Flood").json()) == 5


def test_expanded_catalogue(tmp_path):
    from collections import Counter

    with TestClient(create_app(tmp_path / "catalogue.sqlite3")) as client:
        items = client.get("/inventory").json()
        assert len(items) == len({p["id"] for p in items}) == len({p["name"] for p in items}) == 120
        counts = Counter(p["category"] for p in items)
        assert len(counts) == 12 and set(counts.values()) == {10}
        assert all(p["quantity"] > 0 and p["price"] > 0 and p["emergencies"] for p in items)
        for emergency, count in {"Flood": 90, "Cyclone": 96, "Earthquake": 99,
                                 "Heatwave": 53, "Cold wave": 77}.items():
            rows = client.get("/supplies", params={"emergency": emergency}).json()
            assert len(rows) == count
            assert [p["id"] for p in rows] == [p["id"] for p in items if emergency in p["emergencies"]]
            body = {"emergency": emergency, "targetAmount": 1501}
            assert client.post("/trace", json=body).json()["comparisons"] == count - 1
        assert len(client.get("/supplies", params={"emergency": "Flood",
                   "categories": "Food & Nutrition"}).json()) == 9


def test_full_catalogue_redeems_across_pages_and_emergencies(tmp_path):
    with TestClient(create_app(tmp_path / "demo.sqlite3")) as client:
        search = {"emergency": "Flood", "targetAmount": 1500}
        match = client.post("/match", json=search).json()
        assert match["pairIds"] == ["P101", "P258"]
        assert match["comparisons"] == 23
        assert client.post("/trace", json=search).json()["pairIds"] == match["pairIds"]
        assert client.post("/redeem", json={"matchId": match["matchId"]}).status_code == 200
        stock = client.get("/supplies?emergency=Earthquake").json()
        assert {p["id"]: p["quantity"] for p in stock if p["id"] in match["pairIds"]} == {
            "P101": 31, "P258": 3}
