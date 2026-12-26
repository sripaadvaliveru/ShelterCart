# ShelterCart · Brute-force baseline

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
- backend/main.py exposes the API documented below. Run a single API worker
  because pending matches live in that worker's memory.
- backend/database.py initialises backend/sheltercart.sqlite3 on first use.
  Subsequent starts preserve quantities. For a fresh demo, stop the servers
  and rename the database to a unique backup filename before restarting.
  Only Flood has seed data. Other supported emergency types return empty lists.
- backend/algorithms contains the independent Numba brute-force search.

## API

Use http://127.0.0.1:8000/docs to try requests or prefix the paths with
/api through Vite. All monetary values are integer rupees.

| Method and path | Contract |
| --- | --- |
| GET /health | Server status |
| GET /supplies?emergency=Flood&categories=Food&categories=Hygiene | In-stock eligible rows sorted by price and ID. Repeated categories are alternatives. |
| POST /match | Return found, pairIds, products, total, remaining, comparisons and matchId. A miss returns HTTP 200 with null pair, amounts, products and ID. |
| POST /redeem | Submit only the matchId. Return the confirmed receipt with updatedStock at confirmation time. |
Example request for /match

```json
{"emergency":"Flood","categories":[],"targetAmount":1500}
```

Omit categories or use an empty list to include all categories. Cancel by
discarding the match ID without posting it. Confirm by sending
`{"matchId":"<ID returned by /match>"}` to /redeem. Retry the same ID after
a network interruption. SQLite saves the receipt and both deductions in one
transaction. Confirmed IDs replay the original receipt even after a restart.
Refresh /supplies for current quantities.

Invalid input returns 422. Search again after a 404 (unknown or lost pending
ID) or 409 (stale selection). The demo retains abandoned matches in memory
until restart. The React inventory is still read-only.

## Pair search

Pass eligibility for the selected emergency and categories to each Supply.
Preparation rejects duplicate IDs, removes unavailable items and sorts by
price then case-sensitive ID. The baseline scans left indices in ascending order and right indices in descending order.

```python
from backend.algorithms import Supply, prepare, brute_force

prices = [100, 300, 500, 700, 800, 900]
data = prepare(Supply(f"P{i}", price) for i, price in enumerate(prices, 101))
print(brute_force(data, 1500))             # P104, P105 after 14 comparisons
```

The search uses constant auxiliary space and up to n(n-1)/2 comparisons after sorting.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend -q
npm --prefix frontend run build
```

Tests use temporary databases. The frontend build writes frontend/dist.
Production hosting will need an equivalent /api reverse proxy.
