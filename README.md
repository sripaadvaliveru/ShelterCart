# ShelterCart

**Voucher Matching uses ordinary two pointers.** The Algorithm Lab lets you
compare that search with brute force and [frequency array + two pointers](benchmarks/three_way.md).
Only a match from the voucher workflow can be redeemed.

Open **Algorithm Visualiser**, select **Frequency + Two Pointers** and enable
**Duplicate-price example**. The six sample IDs occupy three price buckets.
Step through ₹1,000 to see D and F selected at ₹500 each. Switching methods
restarts playback. Clearing the example restores the last voucher query.

**Benchmarks** opens the [150-trial study](benchmarks/three_way.md). Choose
**Original study** for the separate 100-trial batch. The CSV includes both
scenarios for the selected study. SVG export captures the selected scenario.
The indexed search uses a prebuilt array. Check first-query time and retained
index bytes before comparing it with ordinary pointers.

ShelterCart is an academic simulation of a sponsored emergency relief programme.
A volunteer selects an emergency and enters a voucher amount. ShelterCart finds
two different in-stock supplies that cost exactly that amount. The volunteer
reviews the suggestion with the household before confirming.

## Why exactly two items?

The fictional sponsor funds **one unit each of two distinct catalogue IDs**.
Equal prices are allowed. Two units of the same product cannot form a pair.
The voucher must be spent in full, with no change or partial redemption.
The ₹800, ₹1,000 and ₹1,500 buttons are shortcuts. Volunteers can also enter
a positive whole-rupee amount.

For example, a ₹700 hygiene kit (P104) and an ₹800 family food kit (P105)
use a ₹1,500 voucher. A prepacked kit counts as one item. Confirmation
deducts one of each kit and leaves separately stocked components untouched.

The first exact match may be unsuitable. Review the contents, cancel if
needed and offer manual assistance when there is no suitable pair. A failed
search changes no stock and never determines access to relief.

## Catalogue

The [demo catalogue](backend/catalogue.csv) contains 120 illustrated products
across 12 categories, including eight kits. Emergency lists share stock.

| Emergency | Assigned products before stock filtering |
|---|---:|
| Flood | 90 |
| Cyclone | 96 |
| Earthquake | 99 |
| Heatwave | 53 |
| Cold wave | 77 |

Select one or more categories to include products in any selected category.
An empty selection includes all categories. **Kits only** filters by the
kit's own category. The search covers all eligible stock across pages.

## Comparing the implementations

The [naive-brute-force branch](https://github.com/sripaadvaliveru/ShelterCart/tree/naive-brute-force)
isolates the baseline. The [main implementation](backend/algorithms/search.py)
keeps both searches available for independent tests and benchmarking.
The API uses two pointers.

Both methods use ascending price and then case-sensitive product ID.
Brute force advances the left index and scans right indices in descending
order for each left index. It stops at the first exact match and exhausts
all pairs only on a miss. Two pointers start at opposite ends. If the sum
is too low, even the largest remaining partner cannot rescue the left
item. If it is too high, even the smallest partner cannot rescue the right
item. This preserves the baseline's first pair even with duplicate prices.

| Six-item example, ₹1,500 | Brute force | Two pointers |
|---|---:|---:|
| Ordered match | P104, P105 | P104, P105 |
| Pair comparisons | 14 | 5 |
| Worst-case search time | O(n²) | O(n) |
| Worst-case time including sorting | O(n²) | O(n log n) |
| Search auxiliary space | O(1) | O(1) |

Sorting, input storage and optional visualiser traces are separate from
the search space bound.

## Original benchmark results

Five input sizes × two scenarios × two methods × five runs produced
[100 verified trials](benchmarks/results/trials.csv) and
[20 averages](benchmarks/results/means.csv). Both methods agreed in all
50 paired trials. Timings exclude sorting and compilation.

| 500,000 products | Brute force | Two pointers |
|---|---:|---:|
| Mean time with a valid pair | 0.82368 ms | 2.34686 ms |
| Mean time with no pair | 185,825.02004 ms | 5.48110 ms |
| Comparisons with no pair | 124,999,750,000 | 499,999 |
| Native auxiliary peak on the measured build | 64 bytes | 24 bytes |

The two-pointer search reduced mean time by 99.997% on the largest miss.
For the largest valid target both methods reached a match after 293,014
comparisons and brute force finished sooner. Hit times depend on where the
first pair occurs.

[Native peaks](benchmarks/results/native.csv) cover the compiled search frame
and extra heap on the measured Windows x64 build. [Python heap peaks](benchmarks/results/memory.csv)
include dispatcher overhead in a separate run. Do not add these measurements
or interpret them as total process RAM.

[Execution time graph](benchmarks/results/ms.svg) · [Comparison graph](benchmarks/results/comparisons.svg) · [Environment](benchmarks/results/environment.json) · [Reproduction and profiling guide](benchmarks/README.md)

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

### Automatic benchmark import

At startup the API reads the bundled evidence in [benchmarks/results](benchmarks/results).
It checks the recorded batch against SQLite, validates missing or changed data
and restores the batch in one transaction. Existing trials from other batches
are preserved. A complete, unchanged batch skips dataset reconstruction and
database updates. No benchmarks run and no report files are written at startup.

The evidence directory can be read-only. SQLite needs a writable directory.
If evidence is missing or invalid, check the startup warning, restore the
original evidence files and restart. The app remains available with any
previously saved results. To deliberately regenerate CSV, SVG and HTML
reports in a writable checkout, run `python -m benchmarks.report` in the
virtual environment. This also imports the verified batch.

## Volunteer Demo

**Submission mode** is active on [ShelterCart](https://sheltercart.onrender.com).
Anyone with the link can confirm demo vouchers, change shared stock and view
simulated receipts. Use synthetic data only. Remove SHELTERCART_PUBLIC_DEMO
from the Blueprint and Render API environment or set it to "false", then
redeploy the API to restore volunteer protection.

When protection is enabled, the [hosted demo](https://sheltercart.onrender.com) supports public searches,
inventory, the Visualiser and benchmarks. Choose **Volunteer access** before
matching to confirm a voucher or see receipts. The key stays in tab session
storage until you select **Lock demo** or close the tab. Locking reloads the
page. A key holder can change shared stock, so keep the key private.

When using Neon, run `python -m backend.access` from the project root with
`DATABASE_URL_UNPOOLED` in the ignored .env.local file. The command creates
an ignored .env.volunteer file containing one 30-day key and stores its
digest in Neon. It refuses to overwrite the file. To revoke all shared
volunteer keys early, run `DELETE FROM public.sheltercart_access WHERE workspace = 'public'`
in the project SQL console. Removing the local file alone does not revoke a key.
This is a simulated demo with shared access, not an identity system.

The steps below work in submission mode, with volunteer access or on private SQLite.

1. **Voucher Matching:** Open Voucher Matching, choose Flood and enable the Six-item example. Enter ₹1,500 and press Enter. Review matching products P104 and P105, and examine the five algorithm comparisons. Return using Edit Voucher. The visualiser retrieves the latest stock information for the previous search.

2. **Kit Exploration:** Expand the Kit Contents section and cancel to keep the stock unchanged. Enter ₹1,501 to demonstrate the manual assistance workflow. A failed match does not mean that assistance is denied.

3. **Voucher Confirmation:** Search for ₹1,500 again and confirm the voucher once. Inspect the generated receipt and verify updated quantities in Overview, Inventory, and Redemptions. Receipts can be printed from either receipt view.

4. **Benchmark Analysis:** Open the Benchmarks section. Switch between both scenarios and all five dataset sizes. Use Export CSV to download the latest batch of mean results. Use Export Graphs to download the displayed pair of charts in SVG format. Missing measurements are displayed as Pending.

### Keyboard Navigation

- Use `Tab` and `Enter` to navigate through the application.
- Press `Space` to toggle category checkboxes.
- Press `Escape` to close the filter menu.
- In narrow layouts, navigation is accessible through the Menu.
- The low-stock warning uses five units as the demonstration threshold.

## Architecture

ShelterCart follows a modular architecture that separates the frontend, backend, database, and algorithm implementations.

### Frontend

- `frontend/src` contains the React and TypeScript application.
- Vite serves Tailwind CSS and the shared design-system styles.
- During development, requests under `/api` are forwarded to FastAPI with the `/api` prefix removed.

### Backend

- `backend/main.py` exposes the application API and its documentation.
- A single API worker is used because pending voucher matches are maintained in memory.

### Database

The hosted API uses [Neon PostgreSQL](deploy/postgres.md). DATABASE_URL takes
precedence over SQLite, including when loaded from .env.local. Keep local
SQLite instances on loopback because their demo workflows are unlocked.
The following reset instructions apply only to SQLite.

- `backend/database.py` initializes the SQLite database at `backend/sheltercart.sqlite3` on first use.
- Subsequent application starts preserve existing inventory quantities.
- For a fresh demonstration, stop the servers and rename the database file to a unique backup filename before restarting.
- Restarting after a reset seeds the catalogue and imports the bundled measurements automatically.
- All emergency categories share the same stock.
- Schema version 4 adds the expanded catalogue to earlier installations while preserving existing quantities and receipts.

### Algorithm Module

- `backend/algorithms` contains independent Numba-based search implementations for identifying matching supply combinations.

## API

ShelterCart provides REST API endpoints through FastAPI for managing supplies, voucher matching, inventory, redemptions, and benchmark results.

Use the interactive API documentation at `http://127.0.0.1:8000/docs` to test requests. Frontend requests can use the `/api` prefix through Vite.

All monetary values are represented as integer rupees.

### API endpoints

| Method | Endpoint | Behaviour |
|---|---|---|
| GET | `/health` | Reports whether the API is running. |
| GET | `/supplies` | Returns eligible in-stock supplies for an emergency and optional filters. |
| GET | `/inventory` | Lists the full catalogue including sold-out stock. |
| GET | `/access` | Reports protection status and whether this request may redeem. |
| GET | `/redemptions` | Lists confirmed simulation receipts. Hosted access requires a volunteer key. |
| POST | `/match` | Returns the first pair, prices, balance, comparisons and match ID. A miss returns HTTP 200 with `found=false` and null pair and total. |
| POST | `/trace` | Returns sorted products and pointer steps for up to 100 eligible products. Narrow filters for larger inputs. |
| POST | `/redeem` | Accepts a match ID, rechecks stock, prices and eligibility, then deducts both units atomically. |
| GET | `/benchmarks` | Returns saved means, agreement counts and run IDs grouped by batch. |
| POST | `/lab/trace?method=frequency` | Replay up to 100 products using frequency, pointer or naive. Add `&duplicates=true` for the isolated example. No match ID is issued. |
| GET | `/lab/benchmarks` | Reads the three-method study and repeated-query averages without running or importing benchmarks. |

### Example API Request

Example request for `/match` or `/trace`:

**Request Body:**

```json
{
  "emergency": "Flood",
  "categories": [],
  "targetAmount": 1500,
  "example": true
}
```

The optional `example` and `kitsOnly` flags apply to supplies, matching and
tracing. The six-item example shares live demo stock. Invalid inputs return
422. A stale selection returns 409 without a partial deduction. Unconfirmed
matches expire on restart. Run another search after a 404. Replaying a
confirmed match ID returns the original receipt without deducting again.

### Python Example

```python
from backend.algorithms import Supply, prepare, brute_force, two_pointer

prices = [100, 300, 500, 700, 800, 900]

data = prepare([
    Supply(f"P{i}", price)
    for i, price in enumerate(prices, 101)
])

print(brute_force(data, 1500))
# P104, P105 after 14 comparisons

print(two_pointer(data, 1500, trace=True))
# Same pair after 5 comparisons
```

## Scope and future work

The simulation does not issue vouchers, identify beneficiaries, process
payments or rank household needs. Replay protection is tied to a confirmed
match ID. A new search with the same amount is allowed. A future programme
could explore variable bundle sizes through a separately benchmarked
bounded subset-sum algorithm with explicit quantity limits.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend -q
npm --prefix frontend run build
```

Backend tests use temporary databases to avoid modifying the existing application data. The frontend build generates production files inside frontend/dist. Production hosting requires an equivalent /api reverse proxy to forward frontend API requests to the backend.

The [algorithm tests](backend/tests/test_algorithms.py) cover ordered matches,
duplicate prices and edge cases. [API tests](backend/tests/test_api.py) cover
stock changes and replay. [Import tests](backend/tests/test_benchmark_import.py)
cover read-only evidence, repairs and repeated startups. The slow 500,000-item
comparison check runs separately with
`python -m pytest backend/tests/large_miss.py -q` in the virtual environment.
