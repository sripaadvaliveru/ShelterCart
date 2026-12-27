# ShelterCart

Smart Relief. Right Supplies. Exact Match.
ShelterCart is an emergency relief voucher management system designed to simplify the distribution of essential supplies during natural disasters and emergency situations. It helps relief volunteers identify two different eligible products whose combined prices exactly match the voucher amount allocated to a household.
By applying the Two-Pointer Algorithm, ShelterCart provides an efficient way to match products while supporting inventory management, voucher redemption and receipt generation.

The project demonstrates how algorithmic problem-solving can be applied to a real-world emergency relief scenario.

## Why exactly two items?

ShelterCart focuses on finding two different eligible items whose combined prices exactly match the voucher value.
This approach makes the relief distribution process simple, transparent and easy to verify.

- Clear allocation: Each voucher is used to select exactly two items within the allocated amount.
- Avoids unnecessary spending: The selected items must add up to the voucher value without exceeding or falling short of it.
- Encourages efficient selection: Instead of checking every possible combination, the system uses the Two-Pointer Algorithm to find a matching pair efficiently.
- Easy verification: Volunteers can quickly confirm the selected items and their combined price before completing the redemption.

Example: If a family receives a voucher worth ₹500, the system searches for two different eligible items, such as a food kit worth ₹300 and a hygiene kit worth ₹200. Since their total is exactly ₹500, the pair is a valid match.

This fixed two-item requirement also gives the project a clear algorithmic objective and makes it easier to demonstrate and compare different pair-search approaches.

## Scope and future work

Current Scope

The current CartBundle implementation focuses on finding exactly two different eligible items whose combined prices match the voucher amount.
The project keeps the matching process focused and predictable through a fixed pair size and deterministic traversal.

The current scope does not include:

- Ranking items based on individual needs.
- Selecting the best option from multiple matching pairs.
- Assigning additional benefits to beneficiaries.
- Tracking the identities of issued vouchers.

Replay protection is applied to a confirmed match ID. It does not prevent every future search using the same voucher amount.

Future Enhancements

The project can be extended with additional capabilities, such as:

- Flexible item selection: Support vouchers that allow more than two items.
- Quantity limits: Introduce clear limits on how many units of each item can be selected.
- Advanced matching: Use a bounded subset-sum approach to find combinations of multiple items.
- Separate performance testing: Benchmark the extended matching approach independently.

These enhancements can expand the system's capabilities while keeping the original Two-Pointer-based pair-matching task independent.

## Comparing the implementations

ShelterCart supports two algorithmic approaches for identifying eligible supply combinations that match the allocated voucher amount.

Algorithm Comparison

1. Naive Brute-Force Approach

- Uses nested loops to examine every possible pair of eligible products.
- Provides a straightforward baseline for validating the matching logic.
- Evaluates all possible combinations, making it less efficient for larger datasets.
- Implemented separately in the ""naive-brute-force" branch" (https://github.com/spurthika257/ShelterCart/tree/naive-brute-force).

2. Optimized Two-Pointer Approach

- Uses the Two-Pointer technique to identify matching product pairs efficiently.
- Filters eligible products and sorts them by price and ID before searching.
- Preserves the sorted order through a single linear traversal without requiring an additional sort.
- Reduces unnecessary pair comparisons and improves search efficiency.
- Implemented in the main branch.

Performance Comparison

Both implementations were tested using the same matching scenario to evaluate their efficiency.

### Performance Comparison

| Evaluation Metric | Brute-Force Approach | Two-Pointer Approach |
|:------------------|:---------------------|:---------------------|
| Matching Results  | P104, P105           | P104, P105           |
| Pair Comparisons  | 14                   | 5                    |
| Search Approach   | Nested Loops         | Two Pointers         |
| Efficiency        | Less Efficient       | More Efficient       |

Result: Both algorithms produce the same matching products. However, the optimized Two-Pointer approach reduces pair comparisons from 14 to 5, improving search efficiency.

### Testing and Verification

The implementations are evaluated using independent tests to ensure correctness, reliability, and performance.

| Testing Area | Verification Details |
|---|---|
| Algorithm Correctness | `backend/tests/test_algorithms.py` validates both approaches against an exhaustive reference implementation. |
| API Functionality | `backend/tests/test_api.py` checks ordered results, replay, rollback, and concurrent confirmations. |
| Large Dataset Testing | `backend/tests/large_miss.py` verifies search counts with up to 500,000 products. |
| Benchmark Testing | Multiple trials are conducted across different methods, scenarios, and input sizes. |
| Performance Analysis | Pair comparisons, execution time, and memory usage are evaluated. |

## Development setup

Demo Catalogue

The demo catalogue contains 120 unique supplies, with ten products in each category.

| Disaster Category | Eligible Products |
|---|---:|
| Flood | 90 |
| Cyclone | 96 |
| Earthquake | 99 |
| Heatwave | 53 |
| Cold Wave | 77 |

Catalogue Details:

- Product lists may overlap and share stock across disaster categories.
- Prices, quantities, and eligibility values are provided for demonstration purposes.
- Inventory pages display 12 products, while voucher pages display 6 products.
- The matching algorithm searches the complete eligible product list and displays the matching pair on the first page.
- The six original product IDs retain their existing illustrations.
- New product IDs begin from "P201" and use zero-based sheet positions across six 5×4 illustration sheets in "design-system/assets".
- Positions corresponding to original products are reserved.
- Approved artwork, shared styles, and local fonts are maintained in the design system.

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
The API imports the bundled verified benchmark results into a new or empty
database during startup.

## Volunteer Demo

Follow these steps to demonstrate the complete ShelterCart voucher workflow.

1. **Voucher Matching:** Open Voucher Matching and enable the Six-item example. Enter ₹1,500 and press Enter. Review matching products P104 and P105, and examine the five algorithm comparisons. Return using Edit Voucher. The visualiser retrieves the latest stock information for the previous search.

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

- `backend/database.py` initializes the SQLite database at `backend/sheltercart.sqlite3` on first use.
- Subsequent application starts preserve existing inventory quantities.
- For a fresh demonstration, stop the servers and rename the database file to a unique backup filename before restarting.
- After resetting the database, rerun the benchmark import to restore measured data.
- All emergency categories share the same stock.
- Database Version 3 adds eligibility information to existing demo supplies while preserving quantities, confirmed receipts, and benchmark records.

### Algorithm Module

- `backend/algorithms` contains independent Numba-based search implementations for identifying matching supply combinations.

## API

ShelterCart provides REST API endpoints through FastAPI for managing supplies, voucher matching, inventory, redemptions, and benchmark results.

Use the interactive API documentation at `http://127.0.0.1:8000/docs` to test requests. Frontend requests can use the `/api` prefix through Vite.

All monetary values are represented as integer rupees.

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/match` | Finds matching supply pairs for the requested voucher amount. Returns matching products, total, remaining amount, comparisons, and match ID. If no match is found, returns HTTP 200 with null matching details. |
| POST | `/trace` | Returns sorted eligible products and ordered zero-based search steps. Supports up to 100 eligible products. |
| POST | `/redeem` | Confirms a voucher using the match ID and returns the receipt with updated stock information. |
| GET | `/benchmarks` | Retrieves saved benchmark run groups, averages, agreements, and run IDs. Returns empty data until benchmark trials are recorded. |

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

## Pair Search

The pair-search module identifies two eligible supplies whose combined prices match the allocated voucher amount.

### Algorithm Preparation

Before searching, the system:
- Applies eligibility rules based on the selected emergency and categories.
- Rejects duplicate product IDs.
- Removes unavailable products.
- Sorts products by price, followed by case-sensitive ID.
- Reuses the prepared catalogue for both search algorithms.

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

### Algorithm Complexity

| Operation | Time Complexity | Space Complexity |
|---|---|---|
| Sorting | O(n log n) | Depends on implementation |
| Brute-Force Search | O(n²) | O(1) Auxiliary Space |
| Two-Pointer Search | O(n) | O(1) Auxiliary Space |

Run the slow 500,000-item miss separately with
` .venv\Scripts\python.exe -m pytest backend/tests/large_miss.py -q `.
This verifies counts only. See the [measured results](benchmarks/results/means.csv)
or run the report command in the [benchmark guide](benchmarks/README.md) to generate the HTML report.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest backend -q
npm --prefix frontend run build
```

Backend tests use temporary databases to avoid modifying the existing application data. The frontend build generates production files inside frontend/dist. Production hosting requires an equivalent /api reverse proxy to forward frontend API requests to the backend.
