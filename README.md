# ShelterCart

The first working slice is a read-only Flood inventory with six sample products.
The approved artwork, shared styles and local fonts come from design-system.

## Local setup

From the project root in PowerShell, using Python 3.11 and Node 24:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm --prefix frontend ci
.\.venv\Scripts\python.exe dev.py
```

On later runs use only the last command. Open http://127.0.0.1:5173
and http://127.0.0.1:8000/docs. Stop both with Ctrl+C. Vite updates the
frontend automatically. Restart the launcher after changing Python files.

## Architecture

- frontend/src contains React and TypeScript. Vite serves Tailwind and the
  shared design-system CSS. Development requests under /api are forwarded
  to FastAPI with that prefix removed.
- backend/main.py exposes GET /health and GET /supplies. Example query:
  /supplies?emergency=Flood&categories=Food&categories=Hygiene
- backend/database.py initialises backend/sheltercart.sqlite3 on first use.
  Subsequent starts preserve quantities. For a fresh demo, stop the servers
  and rename the database to a unique backup filename before restarting.
  Only Flood has seed data. Other supported emergency types return empty lists.
- backend/algorithms is reserved for the shared pair searches. benchmarks
  is reserved for offline Numba runs. Matching, trace, redemption and
  benchmark endpoints are future work.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend -q
npm --prefix frontend run build
```

Tests use temporary databases. The frontend build writes frontend/dist.
Production hosting will need an equivalent /api reverse proxy.
