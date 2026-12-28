from secrets import token_urlsafe

from fastapi.testclient import TestClient

from backend import access, database
from backend.main import create_app


def test_public_access_and_expiry(tmp_path, monkeypatch):
    path = tmp_path / "test.sqlite3"
    database.initialise(path)
    url = "postgresql://fixture"
    key = token_urlsafe(32)
    original = database.connect
    monkeypatch.setattr(database, "connect", lambda _: original(path))
    monkeypatch.setattr(database, "initialise", lambda _: None)
    monkeypatch.setattr(access, "install", lambda _: None)
    monkeypatch.setattr(access, "resolve", lambda _, k: "public" if k == key else None)
    with TestClient(create_app(url, protected=True)) as client:
        query = dict(example=True, emergency="Flood", targetAmount=1500)
        assert client.get("/access").json()["canRedeem"] is False
        assert client.get("/redemptions").status_code == 403
        assert client.get("/inventory").status_code == 200
        assert client.get("/access", headers={"X-Volunteer-Key": "bad"}).status_code == 403
        public = client.post("/match", json=query).json()
        assert public["pairIds"] == ["P104", "P105"]
        body = {"matchId": public["matchId"]}
        assert client.post("/redeem", json=body).status_code == 403
        client.headers["X-Volunteer-Key"] = key
        assert client.post("/redeem", json=body).status_code == 404
        body["matchId"] = client.post("/match", json=query).json()["matchId"]
        saved = client.post("/redeem", json=body)
        assert saved.status_code == 200
        assert "no-store" in saved.headers["cache-control"]
        assert client.get("/redemptions").json() == [saved.json()]
        monkeypatch.setattr(access, "resolve", lambda *_: None)
        assert client.get("/redemptions").status_code == 403
        del client.headers["X-Volunteer-Key"]
        assert client.post("/redeem", json=body).status_code == 403
