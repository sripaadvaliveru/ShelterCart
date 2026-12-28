"""Validate all trials, export summaries and publish a complete batch to SQLite."""
import argparse
import csv
import json
import math
import statistics
from collections import defaultdict
from contextlib import closing
from itertools import product
from pathlib import Path

from backend import database
from .run import METHODS, ROOT, SIZES, dataset, validate
from .charts import chart
from .sheet import page

DB = Path(database.__file__).with_name("sheltercart.sqlite3")


def read_records(path):
    with path.open(newline="", encoding="utf8") as file:
        records = list(csv.DictReader(file))
    for row in records:
        for field in ("size", "seed", "target", "run", "position", "comparisons", "agreement"):
            row[field] = int(row[field])
        row["elapsed_ms"] = float(row["elapsed_ms"])
        if row["total"] != "":
            row["total"] = int(row["total"])
        if row["found"] not in ("True", "False"):
            raise ValueError("Invalid found flag")
        row["found"] = row["found"] == "True"
    return records


def check(records):
    expected = set(product(SIZES, ("match", "miss"), range(1, 6), METHODS))
    keys = {(r["size"], r["scenario"], r["run"], r["method"]) for r in records}
    if keys != expected or len(keys) != len(records):
        raise ValueError("Incomplete, duplicate or unexpected trials")
    for size in SIZES:
        seed, rows, _, hit = dataset(size)
        indices = {key: i for i, (_, key) in enumerate(rows)}
        outcomes = {}
        for r in records:
            if r["size"] != size:
                continue
            case = r["scenario"]
            found = case == "match"
            target = hit if found else 10001
            pair = r["left_id"], r["right_id"]
            left, right = (indices.get(key, -1) for key in pair)
            first = "naive" if r["run"] % 2 else "pointer"
            if not (r["seed"] == seed and r["target"] == target and r["agreement"] == 1
                    and r["found"] == found and r["total"] == (target if found else "")
                    and (found or pair == ("", ""))
                    and pair == outcomes.setdefault(case, pair)
                    and r["position"] == (1 if r["method"] == first else 2)
                    and 0 <= r["elapsed_ms"] < math.inf
                    and validate(rows, target, r["method"], (left, right, r["comparisons"]))):
                raise ValueError(f"Inconsistent result: {r}")


def attach_memory(root, records):
    if not (root / "memory.csv").exists():
        return
    meta = json.loads((root / "memory-environment.json").read_text())
    if meta["source"] != json.loads((root / "environment.json").read_text())["started"]:
        raise ValueError("Memory measurements belong to another batch")
    with (root / "memory.csv").open(newline="") as file:
        for trial, sample in zip(records, csv.DictReader(file), strict=True):
            if any(str(trial[k]) != sample[k] for k in
                   ("size", "seed", "scenario", "target", "run", "method")):
                raise ValueError("Memory sample does not match the timed trial")
            peak = int(sample["python_peak_bytes"])
            if peak < 0 or peak / 1_000_000 != float(sample["python_peak_mb"]):
                raise ValueError("Invalid memory sample")
            trial["python_peak_bytes"] = peak
            trial["python_peak_mb"] = sample["python_peak_mb"]


def attach_native(root, records):
    """Join one independently measured native peak to each timed search."""
    if not (root / "native.csv").exists():
        return
    source = json.loads((root / "environment.json").read_text())
    meta = json.loads((root / "native-environment.json").read_text())
    if (meta["source"] != source["started"]
            or any(meta[k] != source[k] for k in ("cpu", "os", "build", "python"))
            or any(meta["packages"][k] != source["packages"][k]
                   for k in ("numba", "llvmlite", "numpy"))):
        raise ValueError("Native profile and timed build differ")
    frames = {}
    with (root / "native.csv").open(newline="") as file:
        for trial, sample in zip(records, csv.DictReader(file), strict=True):
            if any(str(trial[k]) != sample[k] for k in
                   ("size", "seed", "scenario", "target", "run", "method", "comparisons")):
                raise ValueError("Native profile does not match timed trial")
            stack = int(sample["stack_bytes"])
            if (stack <= 0 or stack % 8 or stack != frames.setdefault(trial["method"], stack)
                    or int(sample["heap_bytes"]) != 0 or float(trial["nrt_extra_mb"]) != 0
                    or int(trial["nrt_baseline"]) != 1 or int(trial["nrt_allocations"]) != 1
                    or float(sample["peak_mb"]) != stack / 1_000_000):
                raise ValueError("Invalid fixed-frame native measurement")
            trial.update(stack_bytes=stack, heap_bytes=0, peak_mb=sample["peak_mb"])


def summarise(records):
    groups = defaultdict(list)
    for row in records:
        groups[row["size"], row["scenario"], row["method"]].append(row)
    summary = []
    for (size, scenario, method), group in sorted(groups.items()):
        def mean(key):
            values = [r.get(key, "NA") for r in group]
            if "NA" in values:
                return "NA"
            return statistics.fmean(map(float, values))

        baseline = statistics.fmean(r["elapsed_ms"] for r in groups[size, scenario, "naive"])
        elapsed = mean("elapsed_ms")
        reduction = 100 * (1 - elapsed / baseline) if method == "pointer" and baseline > 0 else "NA"
        summary.append(dict(size=size, scenario=scenario, method=method, target=group[0]["target"],
                            runs=len(group), agreements=sum(r["agreement"] for r in group),
                            mean_ms=elapsed, mean_comparisons=mean("comparisons"),
                            mean_peak_mb=mean("peak_mb"), mean_nrt_extra_mb=mean("nrt_extra_mb"),
                            mean_python_peak_mb=mean("python_peak_mb"),
                            reduction_pct=reduction))
    return summary


def trial_values(r):
    pair = json.dumps([r["left_id"], r["right_id"]]) if r["found"] else None
    return (r["seed"], r["size"], r["scenario"], r["target"], r["method"], r["run"],
            r["elapsed_ms"], r["comparisons"], None if r["peak_mb"] == "NA" else float(r["peak_mb"]),
            pair, r["total"] or None, r["agreement"])


def publish(path, records, environment):
    database.initialise(path)
    with closing(database.connect(path)) as db, db:
        for r in records:
            saved = db.execute("""
                INSERT INTO benchmark_runs
                (seed,size,scenario,target,method,run_number,elapsed_ms,comparisons,
                 peak_mb,pair_ids,total,agreement,environment)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(seed,size,scenario,target,method,run_number,environment)
                DO UPDATE SET elapsed_ms=excluded.elapsed_ms, comparisons=excluded.comparisons,
                  peak_mb=excluded.peak_mb, pair_ids=excluded.pair_ids,
                  total=excluded.total, agreement=excluded.agreement
                RETURNING id
            """, (*trial_values(r), environment)).fetchone()
            if "python_peak_bytes" in r:
                db.execute("INSERT INTO python_peaks VALUES (?,?) ON CONFLICT(run_id) DO UPDATE SET peak_bytes=excluded.peak_bytes",
                           (saved["id"], r["python_peak_bytes"]))


def load_evidence(root):
    records = read_records(root / "raw.csv")
    timings = read_records(root / "timings.csv")
    if len(timings) != len(records) or any(
        any(profile[k] != v for k, v in timing.items())
        for timing, profile in zip(timings, records)
    ):
        raise ValueError("Timed and profiled trials do not correspond")
    attach_memory(root, records)
    attach_native(root, records)
    metadata = json.loads((root / "environment.json").read_text())
    return records, metadata


def import_bundle(root, path):
    """Read bundled evidence only. Leave other experiment batches untouched."""
    records, metadata = load_evidence(root)
    environment = metadata["started"]
    if len(records) != len(SIZES) * 2 * 5 * len(METHODS) or any(
            "stack_bytes" not in r or "python_peak_bytes" not in r for r in records):
        raise ValueError("Missing bundled trials or memory profiles")
    # Avoid reconstructing the large validation datasets on unchanged restarts.
    with closing(database.connect(path)) as db:
        saved = {tuple(dict(r).values()) for r in db.execute("""
            SELECT seed,size,scenario,target,method,run_number,elapsed_ms,comparisons,
                   peak_mb,pair_ids,total,agreement,peak_bytes
            FROM benchmark_runs LEFT JOIN python_peaks ON run_id=id
            WHERE environment=?
        """, (environment,))}
    expected = {(*trial_values(r), r["python_peak_bytes"]) for r in records}
    if len(expected) == len(records) and expected <= saved:
        return
    check(records)
    publish(path, records, environment)


def report(root=ROOT, path=DB):
    records, metadata = load_evidence(root)
    check(records)
    summary = summarise(records)
    with (root / "trials.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=records[0])
        writer.writeheader()
        writer.writerows(records)
    with (root / "means.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=summary[0])
        writer.writeheader()
        writer.writerows(summary)
    for metric in ("comparisons", "ms"):
        (root / f"{metric}.svg").write_text(chart(summary, metric), encoding="utf8")
    (root / "report.html").write_text(page(summary, metadata), encoding="utf8")
    environment = metadata["started"]
    publish(path, records, environment)
    print(f"Published {len(records)} verified trials in {len(summary)} groups for {environment}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    parser.add_argument("--database", type=Path, default=DB)
    args = parser.parse_args()
    report(args.output, args.database)
