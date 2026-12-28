# ShelterCart acceptance report

All 11 cases in SRS v1.0 §6.1 passed again after the [UI refinements](../docs/ui-ux-audit.md).
The production frontend build ran in headless Microsoft Edge
against FastAPI and a temporary SQLite database. This checks local integration.
For the hosted application, use the separate live runner below. It checks the
public site in a fresh browser before switching to an isolated dataset.

| Case | Observed result | Status |
|---|---|---|
| T01 | Six-item ₹1,500 example returned P104 and P105 with ₹0 remaining. Two pointers used 5 comparisons and brute force used 14. | Pass |
| T02 | Prices 400, 200, 300, 100 with target 500 returned D then A despite another valid pair. | Pass |
| T03 | Three prices of 500 with target 1,000 returned distinct IDs A and C. | Pass |
| T04 | Empty stock and one ₹500 ID with quantity two both showed assistance and disabled confirmation before submission. Both searches returned zero comparisons. | Pass |
| T05 | A sold-out B and an ineligible C were both excluded. A alone could not be redeemed. | Pass |
| T06 | Blank, -1, 0, 2.5 and text gave inline feedback without a match request. | Pass |
| T07 | Prices 100, 200, 300 with target 600 produced a miss after 3 baseline and 2 pointer comparisons. | Pass |
| T08 | Cancellation preserved stock. Confirmation deducted one unit per selected ID. Replaying the ID returned the same receipt with no second deduction. | Pass |
| T09 | P105 sold out after matching. Confirmation returned HTTP 409 and rolled back the P104 update. No new receipt appeared. | Pass |
| T10 | The five sums were 1,000, 1,200, 1,400, 1,600 and 1,500. Pointer IDs, moves, discards and playback controls worked. The suite also verified duplicate-price selection, both studies (100 and 150 trials), CSV rows and six exported SVG series. | Pass |
| T11 | The independent 500,000-item miss counted 124,999,750,000 versus 499,999 comparisons. Enter, Tab, Space and Escape worked. After a dropped search request, retry retained Flood, Food and ₹400 and returned A and C. | Pass |

## Repeat the checks

Use the [project setup](../README.md#local-setup) with Python 3.11, Node 24
and Microsoft Edge. Run from the repository root in PowerShell. Playwright
is a test-only dependency. The browser runner starts and stops its own server.

```powershell
.\.venv\Scripts\python.exe -m pytest backend -q
.\.venv\Scripts\python.exe -m pytest backend/tests/large_miss.py -q
npm --prefix frontend run build
npm install --prefix acceptance --no-save --package-lock=false playwright-core@1.66.1
.\.venv\Scripts\python.exe -m acceptance.run
```

The integrated application passed 50 routine tests. The separate largest-miss check previously passed
in 233.79 seconds on the latest run. This is test duration, separate from
the recorded benchmark timings. Additional checks cover mobile focus order,
inventory filtering, benchmark summaries, step markers and navigation through
six receipts across two pages. The browser runner exercises the
optimised API. The independent Python tests cover both algorithms.
The runner changes inventory only in its disposable database. It simulates
the T11 network failure by aborting one browser request. All successful
searches and redemptions use the real API.

## Hosted submission verification

All T01 through T11 passed against [ShelterCart](https://sheltercart.onrender.com)
on Render revision `0b64409`. The public site and direct API both permitted
keyless access. A new browser showed an enabled confirmation button after
matching and no volunteer prompt. The test schema was removed and the shared
inventory and receipts were unchanged.

T01 through T07 compared the ordered results from both searches for valid
requests. T08 verified single deductions and replay. T09 returned 409 without
partial deductions. T10 reconciled both sets of charts against all 250 timing
rows. T11 passed keyboard and retry checks on Render. The separate local
500,000-product miss passed in 118.48 seconds of test time with the exact
counts listed above.

## Reproduce the live run

Use the same dependencies as the local suite. From the repository root, with
the matching Neon direct connection in the ignored .env.local file, run
`python -m acceptance.live`. The database role needs schema creation privileges.
Keep the machine online until cleanup completes.

The runner checks the static site proxy and direct API. It opens the deployed
UI in a fresh Edge context and checks the confirmation and access controls.
A temporary PostgreSQL schema then holds the six-item catalogue, simulated
redemptions and letter-ID fixtures. The runner attaches an expiring workspace
identifier to API requests. This selects the test schema without replacing
API responses. The public benchmark queries still read the published study.
The only simulated network error is a single aborted T11 match request.

The runner deletes its generated schema and registration on exit and compares
the shared products and redemption rows with their pre-run values. A concurrent
visitor confirming a voucher can cause that comparison to fail. If the process
is forcibly interrupted, inspect only its generated schema and registration
before cleanup. The temporary access grant expires after 30 minutes.

Run `python -m pytest backend/tests/large_miss.py -q` separately to reproduce
the T11 computation. The browser checks the stored result on Render. Running
the brute-force benchmark itself on a free web worker would tie up the API.
