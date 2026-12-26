from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest
from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import create_app

SEARCH = {"example": True, "emergency": "Flood", "targetAmount": 1500}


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
    return {p["id"]: p["quantity"] for p in client.get("/supplies?emergency=Flood&example=true").json()}


def test_two_prepacked_kits(client):
    def inventory():
        return {p["id"]: p["quantity"] for p in client.get("/inventory").json()}

    before = inventory()
    query = {**SEARCH, "example": False, "kitsOnly": True}
    kits = client.get("/supplies?emergency=Flood&kitsOnly=true").json()
    assert kits and all(p["contents"] for p in kits)
    match = client.post("/match", json=query).json()
    assert match["pairIds"] == ["P104", "P105"]
    assert client.post("/trace", json=query).json()["products"] == kits
    request = {"matchId": match["matchId"]}
    receipt = client.post("/redeem", json=request).json()
    assert receipt["kitsOnly"]
    assert [p["contents"] for p in receipt["updatedStock"]] == [
        p["contents"] for p in match["products"]
    ]
    assert client.post("/redeem", json=request).json() == receipt
    assert client.get("/redemptions").json() == [receipt]
    assert inventory() == {key: qty - int(key in match["pairIds"]) for key, qty in before.items()}


def test_single_kit_cannot_be_used_twice(client):
    query = {**SEARCH, "kitsOnly": True, "categories": ["Food & Nutrition"], "targetAmount": 1600}
    assert not client.post("/match", json=query).json()["found"]
    assert client.post("/match", json={**query, "kitsOnly": "false"}).status_code == 422
    assert client.get("/redemptions").json() == []


def test_match_trace_and_cancel(client, path):
    before = stock(client)
    match = client.post("/match", json=SEARCH).json()
    assert match["found"] and match["matchId"] and match["remaining"] == 0
    assert match["pairIds"] == ["P104", "P105"]
    assert [p["price"] for p in match["products"]] == [700, 800]
    assert match["comparisons"] == 5 and match["total"] == 1500
    assert "steps" not in match
    trace = client.post("/trace", json=SEARCH).json()
    assert "matchId" not in trace
    assert trace["pairIds"] == match["pairIds"]
    assert [p["id"] for p in trace["products"]] == list(before)
    assert [(s["left"], s["right"], s["total"], s["action"]) for s in trace["steps"]] == [
        (0, 5, 1000, "advance_left"), (1, 5, 1200, "advance_left"),
        (2, 5, 1400, "advance_left"), (3, 5, 1600, "retreat_right"),
        (3, 4, 1500, "return"),
    ]
    # Cancellation discards the match on the client without calling /redeem.
    assert stock(client) == before
    with closing(connect(path)) as db:
        assert db.execute("SELECT COUNT(*) FROM redemptions").fetchone()[0] == 0


def test_miss_filters_and_validation(client):
    for target in ["", -1, 0, 2.5, True, "1500", None, 2**63]:
        for route in ["/match", "/trace"]:
            assert client.post(route, json={**SEARCH, "targetAmount": target}).status_code == 422
    for change in [{"targetAmount": 1501}, {"categories": ["Food & Nutrition"]}, {"emergency": "Cyclone"}]:
        response = client.post("/match", json={**SEARCH, **change})
        assert response.status_code == 200
        miss = response.json()
        assert not miss["found"]
        assert all(miss[k] is None for k in ("total", "pairIds", "matchId", "products"))
    filtered = client.post("/match", json={**SEARCH, "categories": ["Food & Nutrition", "Hygiene"]})
    assert filtered.json()["comparisons"] == 1
    assert client.post("/redeem", json={"matchId": ""}).status_code == 422
    assert client.post("/redeem", json={"matchId": "unknown"}).status_code == 404


def test_equal_prices_keep_ordinal_ids_in_match_and_trace(client, path):
    with closing(connect(path)) as db, db:
        db.execute("UPDATE products SET price=500 WHERE id IN ('P104','P105')")
    body = {**SEARCH, "targetAmount": 1000, "categories": ["Bedding", "Hygiene", "Food & Nutrition"], "example": True}
    match = client.post("/match", json=body).json()
    trace = client.post("/trace", json=body).json()
    assert [p["id"] for p in trace["products"]] == ["P103", "P104", "P105"]
    assert match["pairIds"] == trace["pairIds"] == ["P103", "P105"]
    assert match["comparisons"] == trace["comparisons"] == 1


def test_trace_limit_applies_after_filtering(client, path):
    with closing(connect(path)) as db, db:
        for i in range(95):
            db.execute("INSERT INTO products VALUES (?, 'Extra','Other',2000,1)", (str(i),))
            db.execute("INSERT INTO eligibility VALUES ('Flood',?)", (str(i),))
    response = client.post("/trace", json={**SEARCH, "example": False})
    assert response.status_code == 422 and "Narrow" in response.json()["detail"]
    assert client.post("/match", json=SEARCH).json()["found"]
    assert client.post("/trace", json={**SEARCH, "categories": ["Food & Nutrition"]}).json()["steps"] == []


def test_replay_and_restart(path):
    with TestClient(create_app(path)) as client:
        pending = match_id(client)
        request = {"matchId": match_id(client)}
        receipt = client.post("/redeem", json=request).json()
        assert receipt["total"] == 1500 and receipt["remaining"] == 0
        assert [p["quantity"] for p in receipt["updatedStock"]] == [11, 15]
        assert client.post("/redeem", json=request).json() == receipt
        assert client.get("/redemptions").json() == [receipt]
        assert next(i for i in client.get("/inventory").json() if i["id"] == "P104")["quantity"] == 11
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


def test_saved_benchmarks_only(client, path):
    assert client.get("/benchmarks").json() == []
    with closing(connect(path)) as db, db:
        db.executemany("""INSERT INTO benchmark_runs VALUES
            (NULL,1,1000,'miss',10001,'pointer',?,?,999,NULL,NULL,NULL,1,'test')""",
            [(n, n * 2) for n in range(1, 6)])
    row, = client.get("/benchmarks").json()
    assert row["meanTimeMs"] == 6 and row["meanComparisons"] == 999
    assert row["meanPeakMb"] is None and row["agreements"] == row["runs"] == 5
    assert row["runIds"] == [1, 2, 3, 4, 5]
