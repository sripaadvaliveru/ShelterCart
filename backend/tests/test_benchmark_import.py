from contextlib import closing
from pathlib import Path
from shutil import copyfile

from fastapi.testclient import TestClient

from backend.database import connect
from backend.main import create_app
from benchmarks import report


def test_read_only_bundle_repairs_only_its_own_batch(tmp_path, monkeypatch):
    path = tmp_path / "demo.sqlite3"
    app = create_app(path, report.ROOT)
    original = Path.open

    def read_only(file, mode="r", *args, **kwargs):
        if file.parent == report.ROOT and any(flag in mode for flag in "wax+"):
            raise AssertionError(f"Startup tried to write {file}")
        return original(file, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", read_only)
    with TestClient(app) as client:
        groups = client.get("/benchmarks").json()
        assert len(groups) == 20
        assert all(g["runs"] == g["agreements"] == 5 and g["meanPeakMb"] > 0
                   and g["meanPythonPeakMb"] > 0 for g in groups)
        inventory = client.get("/inventory").json()
    with closing(connect(path)) as db, db:
        db.execute("UPDATE benchmark_runs SET peak_mb=NULL WHERE id=2")
        db.execute("DELETE FROM python_peaks WHERE run_id=3")
    with TestClient(app) as client:
        assert client.get("/benchmarks").json() == groups
    with closing(connect(path)) as db, db:
        db.execute("UPDATE benchmark_runs SET environment='other' WHERE id=1")
    with TestClient(app) as client:
        repaired = client.get("/benchmarks").json()
        assert client.get("/inventory").json() == inventory
        assert sum(g["runs"] for g in repaired if g["environment"] == "other") == 1
        assert [{**g, "runIds": []} for g in repaired if g["environment"] != "other"] == [
            {**g, "runIds": []} for g in groups]

    def unexpected(*args):
        raise AssertionError("Complete batch should skip validation dataset generation and writes")

    monkeypatch.setattr(report, "check", unexpected)
    monkeypatch.setattr(report, "publish", unexpected)
    with TestClient(app) as client:
        assert client.get("/benchmarks").json() == repaired


def test_missing_or_invalid_bundle_keeps_api_available(tmp_path, caplog):
    path = tmp_path / "demo.sqlite3"
    app = create_app(path, tmp_path)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/benchmarks").json() == []
    for file in report.ROOT.glob("*.csv"):
        copyfile(file, tmp_path / file.name)
    for file in report.ROOT.glob("*.json"):
        copyfile(file, tmp_path / file.name)
    native = tmp_path / "native.csv"
    native.write_text("\n".join(native.read_text().splitlines()[:-1]))
    caplog.clear()
    with TestClient(app) as client:
        assert client.get("/benchmarks").json() == []
        assert client.get("/inventory").json()
        assert "Skipping bundled benchmarks" in caplog.text
