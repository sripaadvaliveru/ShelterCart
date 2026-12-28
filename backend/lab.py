"""Read-only algorithm lab. Neither traces nor saved measurements redeem stock."""
import csv
import json
from itertools import product
from math import isfinite
from pathlib import Path

from . import algorithms
from .algorithms.frequency import FrequencyIndex

RESULTS = Path(__file__).resolve().parents[1] / "benchmarks" / "three_way_results"
METHODS = ("pointer", "naive", "frequency")
SIZES = (1000, 10000, 50000, 100000, 500000)


def replay(rows, target, method):
    data = algorithms.Catalogue.from_sorted_stock(rows)
    pointer = algorithms.two_pointer(data, target, trace=True)
    baseline = algorithms.brute_force(data, target)
    index = FrequencyIndex.build(data)
    indexed = index.search(target)
    if not pointer.pair == baseline.pair == indexed.pair:
        raise RuntimeError("Lab searches disagree")

    # Step coordinates always index the original sorted products, even if
    # the display groups them by price. Never expose a redeemable match ID.
    steps = []
    if method == "pointer":
        steps = list(pointer.steps)
        result = pointer
    elif method == "naive":
        result = baseline
        for left in range(len(rows) - 1):
            for right in range(len(rows) - 1, left, -1):
                total = rows[left]["price"] + rows[right]["price"]
                action = "return" if total == target else "next_row" if right == left + 1 else "next_pair"
                steps.append(dict(left=left, right=right, total=total, action=action))
                if total == target:
                    break
            if total == target:
                break
    else:
        result = indexed
        buckets = index.buckets.reshape(-1, 3).tolist()
        lo, hi = 0, len(buckets) - 1
        while lo < hi or (lo == hi and buckets[lo][2] >= 2):
            price, left, _ = buckets[lo]
            other, first, count = buckets[hi]
            total = price + other
            action = "return" if total == target else "advance_left" if total < target else "retreat_right"
            steps.append(dict(left=left, right=first + count - 1, total=total, action=action))
            if total == target:
                break
            if total < target:
                lo += 1
            else:
                hi -= 1
    if len(steps) != result.comparisons:
        raise RuntimeError("Trace and compiled search counts differ")
    if method != "pointer" and result.found:
        last = steps[-1]
        if (data.ids[last["left"]], data.ids[last["right"]]) != result.pair:
            raise RuntimeError("Trace returned different IDs")
    return dict(products=rows, steps=steps, found=result.found, pairIds=result.pair,
                targetAmount=target, comparisons=result.comparisons,
                counts=dict(pointer=pointer.comparisons, naive=baseline.comparisons,
                            frequency=indexed.comparisons))


def study(root=RESULTS):
    """Read the separate saved study, without running Numba or updating SQLite."""
    started = json.loads((root / "environment.json").read_text())["started"]
    with (root / "batch_means.csv").open(newline="") as file:
        batches = {int(r["size"]): r for r in csv.DictReader(file)}
    missing = set(product(SIZES, ("match", "miss"), METHODS))
    records = []
    with (root / "means.csv").open(newline="") as file:
        for r in csv.DictReader(file):
            size, scenario, method = int(r["size"]), r["scenario"], r["method"]
            missing.remove((size, scenario, method))
            batch = batches[size]
            if int(r["runs"]) != 5 or int(batch["runs"]) != 5 or int(batch["queries"]) != 100:
                raise ValueError("Incomplete study")
            metrics = dict(meanComparisons=float(r["mean_comparisons"]), meanTimeMs=float(r["mean_ms"]),
                           meanPeakMb=float(r["mean_peak_mb"]), buildMs=float(r["mean_build_ms"]),
                           firstMs=float(r["mean_first_query_ms"]), indexBytes=int(r["index_bytes"]),
                           distinct=int(r["distinct"]), minMs=float(r["min_ms"]), maxMs=float(r["max_ms"]),
                           pointerBatch=float(batch["pointer_ms"]), indexedBatch=float(batch["indexed_ms"]),
                           withBuild=float(batch["estimated_with_build_ms"]))
            if any(not isfinite(v) or v < 0 for v in metrics.values()):
                raise ValueError("Invalid measurement")
            records.append(dict(size=size, scenario=scenario, method=method, environment=started,
                                runs=5, agreements=int(r["agreements"]), **metrics))
    if missing:
        raise ValueError("Missing results")
    return records
