# ShelterCart

ShelterCart is an academic simulation of a sponsored emergency relief
programme. A volunteer checks whether a household voucher can fund a
**two-item bundle** from the stock available for a selected emergency.
The rules below are design assumptions for this demo, not a claim about
how aid agencies distribute supplies.

## Why exactly two items?

The fictional sponsor funds one unit each of **two distinct catalogue IDs**
whose prices add up exactly to the voucher value. Two different items can
have the same price. Two units of the same product cannot form a bundle.
There is no partial redemption or change. Suggested values of ₹800, ₹1,000
and ₹1,500 are shortcuts. Volunteers can enter any positive whole-rupee
amount supported by the interface.

A prepacked kit is a single priced inventory unit. For example, a ₹700
hygiene kit includes soap, toothbrushes, toothpaste and a towel. Paired with
the ₹800 family food kit, it uses a ₹1,500 voucher. Confirmation deducts
one of each kit. It does not consume separately stocked components.
Use **Kits only** to restrict the eligible list to the eight prepared kits
before matching. Category filters select kit categories, not their contents.

The first exact price match is a suggestion. Volunteers must check whether
both items meet the household's needs before confirmation. If the pair is
unsuitable, cancel. If nothing matches, check the amount, review filters
and offer separate assistance. A failed search changes no stock and never
determines access to relief.

## Scope and future work

The CartBundle exercise fixes the pair size and deterministic traversal.
Matching does not rank needs, choose the best of several pairs, assign
benefits or track issued voucher identities. Replay protection applies to
the confirmed match ID, not to every future search for the same amount.
Future programmes could support a variable number of items through a
separate bounded subset-sum search, with explicit quantity limits and its
own benchmarks. The original two-pointer task would remain independent.

## Comparing the implementations

The [naive-brute-force branch](https://github.com/sripaadvaliveru/ShelterCart/tree/naive-brute-force)
isolates the nested-loop implementation. It was extracted from the project
after both algorithms had already been developed. On main, the API uses
two pointers and retains the baseline for independent tests and comparisons.
The stock query filters eligible products and orders by price and ID once.
The API preserves this order in a linear pass without a second sort.

Run the verification commands below on each branch. In the API docs, submit
the example request below to POST /match. On the baseline branch omit the
example field since its catalogue contains only the six original products.
Both return P104 and P105. The baseline evaluates 14 pairs and main evaluates
5. No stock changes until confirmation.

| Evaluation requirement | Evidence or next step |
| --- | --- |
| Independent core tests and deterministic ties | backend/tests/test_algorithms.py checks both searches against an exhaustive small-input reference on main |
| API and duplicate prices | backend/tests/test_api.py checks ordered results, replay, rollback and concurrent confirmations |
| Largest input | backend/tests/large_miss.py verifies counts for 500,000 products |
| Five trials per method, scenario and size | [100 trials with memory](benchmarks/results/trials.csv) and [20 means](benchmarks/results/means.csv). See the [profiling protocol](benchmarks/README.md#memory-scope) for native auxiliary peaks and separately measured Python overhead. |
| Performance graphs | [Pair comparisons](benchmarks/results/comparisons.svg) and [elapsed time](benchmarks/results/ms.svg) |
| Volunteer workflow | Six live screens cover matching, inventory, receipts, stock overview, pointer playback and benchmark comparison |
| Release | Complete the deployment guide and rehearse a match, miss and benchmark demo |

See the [benchmark protocol](benchmarks/README.md) for reproduction and SQLite import.

## Development setup

The [demo catalogue](backend/catalogue.csv) contains 120 unique supplies, ten per category.
Flood has 90 eligible products, Cyclone 96, Earthquake 99, Heatwave 53 and Cold wave 77.
These lists overlap and share stock. Prices, quantities and eligibility are illustrative.
Inventory pages contain 12 products and voucher pages contain six. Matching always
searches the full eligible selection and brings the pair to the first page.
The six original IDs retain their illustrations. New IDs use P201 plus the
zero-based sheet position across six 5×4 illustration sheets in design-system/assets.
Positions corresponding to original products are reserved.
The approved artwork, shared styles and local fonts come from design-system.

## Local setup

From the project root in PowerShell, using Python 3.11 and Node 24:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm --prefix frontend ci
.\.venv\Scripts\python.exe -m benchmarks.report
.\.venv\Scripts\python.exe dev.py
```

On later runs use only the last command. Open http://127.0.0.1:5173
and http://127.0.0.1:8000/docs. Stop both with Ctrl+C. Vite updates the
frontend automatically. Restart the launcher after changing Python files.

### Volunteer demo

1. Open Voucher Matching and enable Six-item example. Choose ₹1,500 and
   press Enter. Review P104 and P105. View the five comparisons, then return
   via Edit voucher. The visualiser requests the latest stock for the last search.
2. Expand Kit contents, then cancel to keep stock unchanged. Enter 1501
   to demonstrate manual assistance. Explain that a miss is not a denial of aid.
3. Search for 1500 again and confirm once. Inspect the receipt and updated
   quantities on Overview, Inventory and Redemptions. Print from either receipt view.
4. Open Benchmarks. Switch between both scenarios and all five dataset sizes.
   Export CSV downloads the latest batch of means. Export graphs downloads
   the displayed pair of charts as SVG. Missing measurements show Pending.

Use Tab and Enter to navigate. Space toggles category checkboxes, Escape closes
the filter menu, and the narrow layout exposes navigation through Menu.
The low-stock warning uses five units as the demo threshold.

## Architecture

- frontend/src contains React and TypeScript. Vite serves Tailwind and the
  shared design-system CSS. Development requests under /api are forwarded
  to FastAPI with that prefix removed.
- backend/main.py exposes the API documented below. Run a single API worker
  because pending matches live in that worker's memory.
- backend/database.py initialises backend/sheltercart.sqlite3 on first use.
  Subsequent starts preserve quantities. For a fresh demo, stop the servers
  and rename the database to a unique backup filename before restarting.
  After a reset, rerun the benchmark import to restore the measured data.
  All emergency types share stock. Version 3 adds eligibility to existing demo
  supplies while preserving quantities, confirmed receipts and benchmark rows.
- backend/algorithms contains the independent Numba searches.

## API

Use http://127.0.0.1:8000/docs to try requests or prefix the paths with
/api through Vite. All monetary values are integer rupees.

| Method and path | Contract |
| --- | --- |
| GET /health | Server status |
| GET /inventory | All supplies including sold-out stock, emergency eligibility and kit contents |
| GET /redemptions | Confirmed simulated receipts, newest first |
| GET /supplies?emergency=Flood&categories=Bedding&categories=Hygiene | In-stock eligible rows sorted by price and ID. Repeated categories are alternatives. |
| POST /match | Return found, pairIds, products, total, remaining, comparisons and matchId. A miss returns HTTP 200 with null pair, amounts, products and ID. |
| POST /trace | Same input as /match. Return sorted products and ordered zero-based steps. No redeemable ID. Limit 100 eligible products. |
| POST /redeem | Submit only the matchId. Return the confirmed receipt with updatedStock at confirmation time. |
| GET /benchmarks | Read saved run groups, averages, agreements and runIds. Empty until trials are recorded. |

Example request for /match or /trace

```json
{"emergency":"Flood","categories":[],"targetAmount":1500,"example":true}
```

Set `kitsOnly` to true on GET /supplies, POST /match or POST /trace to
search prepacked kits. A nonempty `contents` list describes one unit.
New receipts store the contents at confirmation time. Older receipts
can have empty lists because the information was not captured then.
Omit example for the full catalogue. Use example=true on GET /supplies to
restrict the selection to the six original IDs. The example uses real demo
stock and confirmations update the same database. Version 4 seeds the extra
114 products once without resetting quantities, receipts or benchmarks.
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
This verifies counts only. See the [measured results](benchmarks/results/means.csv)
or run the report command in the [benchmark guide](benchmarks/README.md) to generate the HTML report.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend -q
npm --prefix frontend run build
```

Tests use temporary databases. The frontend build writes frontend/dist.
Production hosting will need an equivalent /api reverse proxy.
