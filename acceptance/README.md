# ShelterCart acceptance report

All 11 cases in SRS v1.0 §6.1 passed again after the [UI refinements](../docs/ui-ux-audit.md).
The production frontend build ran in headless Microsoft Edge
against FastAPI and a temporary SQLite database. This checks local integration.
A hosted deployment still needs its own fresh-browser smoke test.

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
| T10 | The five sums were 1,000, 1,200, 1,400, 1,600 and 1,500. Pointer IDs, moves, discards and playback controls worked. The experimental branch also verified duplicate-price selection, both studies (100 and 150 trials), CSV rows and six exported SVG series. | Pass |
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

The experimental branch passed 50 routine tests. The separate largest-miss check previously passed
in 233.79 seconds on the latest run. This is test duration, separate from
the recorded benchmark timings. Additional checks cover mobile focus order,
inventory filtering, benchmark summaries, step markers and navigation through
six receipts across two pages. The browser runner exercises the
optimised API. The independent Python tests cover both algorithms.
The runner changes inventory only in its disposable database. It simulates
the T11 network failure by aborting one browser request. All successful
searches and redemptions use the real API.
