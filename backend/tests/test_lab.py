import pytest
from fastapi.testclient import TestClient

from backend.main import create_app


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as api:
        yield api


def test_lab_replays_compiled_results_without_redemption(client):
    before = client.get("/inventory").json()
    for target in (1500, 1501):
        query = dict(example=True, emergency="Flood", targetAmount=target)
        reference = client.post("/trace", json=query).json()
        for method in ("pointer", "naive", "frequency"):
            result = client.post(f"/lab/trace?method={method}", json=query).json()
            assert result["pairIds"] == reference["pairIds"]
            assert result["comparisons"] == len(result["steps"]) == result["counts"][method]
            assert result["products"] == reference["products"]
            assert "matchId" not in result
    assert client.get("/inventory").json() == before
    assert client.get("/redemptions").json() == []


def test_equal_price_bucket_and_filters(client):
    query = dict(emergency="Flood", targetAmount=1000)
    route = "/lab/trace?method=frequency"
    example = client.post(route + "&duplicates=true", json=query).json()
    assert example["pairIds"] == ["D", "F"]
    assert example["comparisons"] == 3
    assert example["counts"]["pointer"] == 4
    assert example["steps"][-1] == dict(left=3, right=5, total=1000, action="return")
    filtered = client.post(route, json=dict(query, categories=["Hygiene"], example=True)).json()
    assert len(filtered["products"]) == 1 and not filtered["steps"]
    assert client.post("/lab/trace?method=other", json=query).status_code == 422
    assert client.post(route, json=dict(query, targetAmount=0)).status_code == 422


def test_study_separation(client):
    results = client.get("/lab/benchmarks").json()
    assert len(results) == 30 and sum(r["runs"] for r in results) == 150
    assert all(r["runs"] == r["agreements"] == 5 for r in results)
    miss = {r["method"]: r for r in results if r["size"] == 500000 and r["scenario"] == "miss"}
    assert miss["frequency"]["meanComparisons"] == 4996
    assert miss["frequency"]["indexBytes"] == 119904
    assert miss["pointer"]["meanComparisons"] == 499999
    assert miss["naive"]["meanComparisons"] == 124999750000
    assert client.get("/benchmarks").json() == []
