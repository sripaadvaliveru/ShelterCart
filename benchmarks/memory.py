"""Supplement native NRT counters with separately measured Python heap peaks."""
import argparse
import json
import tracemalloc
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

from .report import check, read_records
from .run import METHODS, ROOT, dataset, environment, write_rows


@lru_cache(maxsize=1)
def inputs(size):
    _, rows, prices, _ = dataset(size)
    for fn in METHODS.values():
        fn(prices, int(prices[0]) + int(prices[-1]))
    return rows, prices


def measure(row):
    rows, prices = inputs(row["size"])
    fn = METHODS[row["method"]]
    target = row["target"]
    # Attaching after warm-up excludes the catalogue and compiler allocations.
    tracemalloc.start(1)
    try:
        tracemalloc.clear_traces()
        result = fn(prices, target)
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    left, right, comparisons = result
    ids = ("", "") if left < 0 else (rows[left][1], rows[right][1])
    if comparisons != row["comparisons"] or ids != (row["left_id"], row["right_id"]):
        raise ValueError("Memory replay diverged from the recorded trial")
    return {key: row[key] for key in ("size", "seed", "scenario", "target", "run", "method")} | {
        "python_peak_bytes": peak, "python_peak_mb": peak / 1_000_000,
    }


def profile_batch(root, workers):
    records = read_records(root / "raw.csv")
    check(records)
    metadata = environment()
    metadata["source"] = json.loads((root / "environment.json").read_text())["started"]
    metadata["workers"] = workers
    metadata["scope"] = "tracemalloc, one frame, Python-tracked allocations only"
    with (root / "memory-environment.json").open("x") as stream:
        json.dump(metadata, stream, indent=2)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        write_rows(root / "memory.csv", pool.map(measure, records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    profile_batch(args.output, args.workers)
