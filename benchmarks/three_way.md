# Frequency array and two pointers

The [experimental search](../backend/algorithms/frequency.py) groups products
with equal prices. It applies to integer prices ₹10–₹10,000. Use the ordinary
search for other ranges. The voucher amount can exceed the product price range.

~~~python
from backend.algorithms import Supply, prepare
from backend.algorithms.frequency import FrequencyIndex

stock = prepare([Supply("C", 500), Supply("A", 500), Supply("B", 500)])
index = FrequencyIndex.build(stock)
assert index.search(1000).pair == ("A", "C")
assert not index.search(1001).found
~~~

## Why it preserves the ordered pair

Use a prepared snapshot with unique IDs sorted by price and then ordinal ID.
Preparation excludes ineligible and sold-out products. Each ID counts once
regardless of quantity. Rebuild whenever eligible IDs or prices change.

The builder counts occurrences in 9,991 slots. For each occupied slot it
retains three int64 values, the price, first offset and count. The last
offset is first + count − 1. Offsets reference the same catalogue's sorted
IDs, avoiding a second copy of all ID strings.

When the sum is low, every ID at the left price fails against even the
highest remaining price. Discarding the entire left bucket skips only
impossible pairs. The symmetric argument holds for a high sum. Equality
selects the first left ID and last right ID, exactly as ordinary pointers do.
When the pointers meet, their bucket needs at least two distinct IDs to
justify a comparison. There is no parity shortcut.

| Stage | Time | Extra storage |
|---|---|---|
| Common preparation from unsorted stock | O(N log N) | O(N) |
| Index after preparation | O(N + R) | 8R temporary bytes plus 24K retained bytes |
| Indexed search | O(K), at most K evaluated sums | O(1) beyond the index |

R is the price range size, K the occupied price count. For N = 500,000,
9,991 comparisons instead of 499,999 is a 98.002% reduction. The SRS uses
even prices, so only 4,996 slots can be occupied. The [full-range test](../backend/tests/test_frequency.py)
also covers odd prices and both boundaries.

## Experiment

### Findings at 500,000 products

| Method | Hit comparisons | Hit ms | Miss comparisons | Miss ms | Search frame |
|---|---:|---:|---:|---:|---:|
| Brute force | 293,014 | 0.65596 | 124,999,750,000 | 201,107.98276 | 64 B |
| Two pointers | 293,014 | 1.92872 | 499,999 | 8.28504 | 24 B |
| Prebuilt frequency index | 2,931 | 0.01306 | 4,996 | 0.26566 | 32 B |

All 50 three-way comparisons agreed. The index reduced comparisons by
99.0008% on the largest miss. Across five repetitions the indexed miss
ranged from 0.0148 to 0.6549 ms and ordinary pointers from 1.6167 to
25.2502 ms. Retain the ranges when discussing the mean speedup.

The 4,996 occupied prices required 119,904 bytes of retained index storage.
Including construction, the first hit took 2.26952 ms and the first miss
5.93010 ms on average. Ordinary pointers were quicker for that one-off hit.
For 100 queries on unchanged stock, ordinary pointers averaged 163.80756 ms
and indexed queries 0.88406 ms, or an estimated 4.94258 ms with one build.
These results support reuse when the eligible catalogue is stable.

### Protocol

The [original protocol](README.md) supplies the five sorted datasets,
seeds, hit and miss scenarios, duplicate checks and warm-up.
For each size and scenario all three methods use the same sorted input
and target for five repetitions. Method order rotates and reverses
across runs. Each call uses a monotonic nanosecond clock. The full miss
executes the actual loops. All five measurements enter each arithmetic mean.

- [150 search timings](three_way_results/timings.csv) and
  [150 trials joined to native profiles](three_way_results/trials.csv)
- [30 group means and ranges](three_way_results/means.csv) and
  [machine and compiler settings](three_way_results/environment.json)
- [Comparison graph](three_way_results/comparisons.svg) and
  [search-time graph](three_way_results/ms.svg)
- [Repeated queries](three_way_results/batches.csv) and
  [batch means](three_way_results/batch_means.csv)
- [Offline report](three_way_results/report.html) with embedded charts

**Timing scope.** Search-only timing excludes common sorting, compilation
and index creation. Each indexed trial also measures a separate build and
first search together, starting with the shared sorted prices. Ordinary
searches need no extra build. API, database and rendering costs are excluded.
One fixed valid target per size cannot predict all early exits. The machine
was shared, so inspect the ranges before interpreting small differences.

**Memory scope.** A second pass replays the native Windows x64 leaf
functions with the project's fixed-frame stack probe and Numba Runtime
allocation counters enabled. It verifies the pair and comparison count
again. The profiler rejects unexpected calls, unsupported frames or extra
heap allocations. Stack measurements resolve bytes in 8-byte register
saves. Input catalogue, caller and Python runtime are excluded.
The retained payload is measured with NumPy nbytes. The peak including
the index adds that payload to the search frame, excluding object headers.
Building also needs a temporary count array of 79,928 bytes. Process RAM
during construction is outside the measurement. One MB is 1,000,000 bytes.

**Reuse.** The extra batch test alternates ordinary and indexed pointer
methods across five runs on an unchanged snapshot. Each batch contains 50
seeded valid targets and 50 guaranteed misses. It includes Python dispatch
and result collection. The estimated cost including a build adds one mean
construction time to the measured batch. Brute force is included in all
SRS trials but omitted from this additional index-reuse test.

## Reproduction

Use the project virtual environment on Windows x64. Run from the repository
root. Choose a new directory for each experiment. Profiling workers
start only after the serial timing runs finish. These commands do not
publish to SQLite or modify the existing dashboard.

~~~powershell
python -m pytest backend/tests/test_frequency.py -q
python -m benchmarks.three_way --output benchmarks/repeat-three --workers 3
python -m benchmarks.three_way_report --output benchmarks/repeat-three
~~~

To rebuild the report from saved trials run
`python -m benchmarks.three_way_report` without an output argument.
