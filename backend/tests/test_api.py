from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import create_app

SEARCH = {"emergency": "Flood", "targetAmount": 1500}


@pytest.fixture
def path(tmp_path):
    return tmp_path / "api.sqlite3"


@pytest.fixture
def client(path):
    with TestClient(create_app(path)) as api:
        yield api


def match_id(client):
    return client.post("/match", json=SEARCH).json()["matchId"]


def stock(client):
    return {p["id"]: p["quantity"] for p in client.get("/supplies?emergency=Flood").json()}


def test_match_and_cancel(client, path):
    before = stock(client)
    match = client.post("/match", json=SEARCH).json()
    assert match["found"] and match["matchId"] and match["remaining"] == 0
    assert match["pairIds"] == ["P104", "P105"]
    assert [p["price"] for p in match["products"]] == [700, 800]
    assert match["comparisons"] == 14 and match["total"] == 1500
    assert "steps" not in match
    # Cancellation discards the match on the client without calling /redeem.
    assert stock(client) == before
    with closing(connect(path)) as db:
        assert db.execute("SELECT COUNT(*) FROM redemptions").fetchone()[0] == 0


def test_miss_filters_and_validation(client):
    for target in ["", -1, 0, 2.5, True, "1500", None, 2**63]:
        assert client.post("/match", json={**SEARCH, "targetAmount": target}).status_code == 422
    for change in [{"targetAmount": 1501}, {"categories": ["Food"]}, {"emergency": "Cyclone"}]:
        response = client.post("/match", json={**SEARCH, **change})
        assert response.status_code == 200
        miss = response.json()
        assert not miss["found"]
        assert all(miss[k] is None for k in ("total", "pairIds", "matchId", "products"))
    filtered = client.post("/match", json={**SEARCH, "categories": ["Food", "Hygiene"]})
    assert filtered.json()["comparisons"] == 1
    assert client.post("/redeem", json={"matchId": ""}).status_code == 422
    assert client.post("/redeem", json={"matchId": "unknown"}).status_code == 404


def test_replay_and_restart(path):
    with TestClient(create_app(path)) as client:
        pending = match_id(client)
        request = {"matchId": match_id(client)}
        receipt = client.post("/redeem", json=request).json()
        assert receipt["total"] == 1500 and receipt["remaining"] == 0
        assert [p["quantity"] for p in receipt["updatedStock"]] == [11, 15]
        assert client.post("/redeem", json=request).json() == receipt
    with TestClient(create_app(path)) as client:
        assert client.post("/redeem", json=request).json() == receipt
        assert client.post("/redeem", json={"matchId": pending}).status_code == 404
        assert stock(client)["P104"] == 11 and stock(client)["P105"] == 15


@pytest.mark.parametrize("change", [
    "UPDATE products SET quantity=0 WHERE id='P105'",
    "UPDATE products SET price=801 WHERE id='P105'",
    "UPDATE products SET category='Other' WHERE id='P105'",
    "DELETE FROM eligibility WHERE product_id='P105'",
])
def test_second_product_failure_rolls_back_first(client, path, change):
    key = match_id(client)
    with closing(connect(path)) as db, db:
        db.execute(change)
    assert client.post("/redeem", json={"matchId": key}).status_code == 409
    with closing(connect(path)) as db:
        assert db.execute("SELECT quantity FROM products WHERE id='P104'").fetchone()[0] == 12
        assert db.execute("SELECT COUNT(*) FROM redemptions").fetchone()[0] == 0


@pytest.mark.parametrize("replay", [True, False])
def test_concurrent_confirmations(client, path, replay):
    with closing(connect(path)) as db, db:
        db.execute("UPDATE products SET quantity=1 WHERE id='P105'")
    key = match_id(client)
    keys = [key, key if replay else match_id(client)]
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda k: client.post("/redeem", json={"matchId": k}), keys))
    assert sorted(r.status_code for r in responses) == ([200, 200] if replay else [200, 409])
    if replay:
        assert responses[0].json() == responses[1].json()
    assert stock(client)["P104"] == 11 and "P105" not in stock(client)
