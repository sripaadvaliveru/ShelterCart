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
- backend/algorithms contains the independent Numba searches. Matching,
  trace, redemption and benchmark endpoints are future work.

## Pair search

Pass eligibility for the selected emergency and categories to each Supply.
Preparation rejects duplicate IDs, removes unavailable items and sorts by
price then case-sensitive ID. Reuse the prepared catalogue for both searches.

```python
from backend.algorithms import Supply, prepare, brute_force, two_pointer

prices = [100, 300, 500, 700, 800, 900]
data = prepare(Supply(f"P{i}", price) for i, price in enumerate(prices, 101))
print(brute_force(data, 1500))             # P104, P105 after 14 comparisons
print(two_pointer(data, 1500, trace=True)) # same pair after 5 comparisons
```

Prices and targets are positive whole rupees within signed 64-bit range.
Steps use zero-based indices into data.ids and data.prices. A left advance
discards the current left item and a right retreat discards the right item.
Trace capture is opt-in for at most 100 eligible products.

Sorting takes O(n log n). After sorting, brute force takes O(n²) worst case
and two pointers O(n). Both use constant auxiliary space without traces.
For future timings, warm and time only naive_loop and pointer_loop in
backend.algorithms.search on identical prepared prices without trace positions.

Run the slow 500,000-item miss separately with
` .venv\Scripts\python.exe -m pytest backend/tests/large_miss.py -q `.
This verifies counts only. The full benchmark protocol is a separate milestone.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend -q
npm --prefix frontend run build
```

Tests use temporary databases. The frontend build writes frontend/dist.
Production hosting will need an equivalent /api reverse proxy.
