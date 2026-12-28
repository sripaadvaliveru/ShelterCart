"""Separate three-method experiment. Never writes to the dashboard database."""
import argparse
import json
import random
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path
from time import perf_counter_ns

from numba.core.runtime import _nrt_python as nrt

from backend.algorithms.frequency import build_index, frequency_loop
from .native import compile_probe, probe
from .run import METHODS, SIZES, dataset, environment, timed, validate, write_rows

SEARCHES = {**METHODS, "frequency": frequency_loop}
OUTPUT = Path(__file__).with_name("three_way_results")


def order(run):
    names = list(SEARCHES)
    start = (run - 1) % 3
    names = names[start:] + names[:start]
    return names if run <= 3 else names[::-1]


def ready(size):
    seed, rows, prices, hit = dataset(size)
    buckets = build_index(prices)
    arrays = dict(naive=prices, pointer=prices, frequency=buckets)
    warm = int(prices[0]) + int(prices[-1])
    for name, fn in SEARCHES.items():
        fn(arrays[name], warm)
    return seed, rows, arrays, hit


def verify(rows, target, method, result, distinct):
    left, right, count = result
    if method == "frequency":
        if not 0 < count <= distinct:
            return False
        if target == 10001:
            return (left, right) == (-1, -1)
    return validate(rows, target, method, result)


def trials():
    for size in SIZES:
        seed, rows, arrays, hit = ready(size)
        distinct = arrays["frequency"].size // 3
        for scenario, target in (("match", hit), ("miss", 10001)):
            for run in range(1, 6):
                # Time the whole build + first query separately from the warmed scan.
                start = perf_counter_ns()
                buckets = build_index(arrays["pointer"])
                built = perf_counter_ns()
                first = frequency_loop(buckets, target)
                cold_ms = (perf_counter_ns() - start) / 1e6
                build_ms = (built - start) / 1e6
                arrays["frequency"] = buckets
                measured = {m: timed(SEARCHES[m], arrays[m], target) for m in order(run)}
                agree = all(res[:2] == first[:2] and verify(rows, target, m, res, distinct)
                            for m, (res, _) in measured.items())
                agree = agree and measured["frequency"][0] == first
                for position, (method, (result, ms)) in enumerate(measured.items(), 1):
                    left, right, count = result
                    found = left >= 0
                    indexed = method == "frequency"
                    yield dict(size=size, seed=seed, scenario=scenario, target=target, run=run,
                               position=position, method=method, elapsed_ms=ms, comparisons=count,
                               found=found, left_id=rows[left][1] if found else "",
                               right_id=rows[right][1] if found else "",
                               total=rows[left][0]+rows[right][0] if found else "",
                               agreement=int(agree), distinct=distinct, build_ms=build_ms if indexed else 0,
                               first_query_ms=cold_ms if indexed else ms,
                               index_bytes=buckets.nbytes if indexed else 0)
                if not agree:
                    raise ValueError("Ordered results disagree")
                print("Timed", size, scenario, run, flush=True)


@lru_cache(maxsize=1)
def native_frequency():
    frequency_loop.recompile()
    sig, = frequency_loop.signatures
    asm = frequency_loop.inspect_asm(sig)
    body = asm.split("@function\n", 1)[1].split("\n", 1)[1].split(".Lfunc_end0:", 1)[0]
    return compile_probe(body)


cached_inputs = lru_cache(maxsize=1)(ready)


def profile_row(row):
    _, rows, arrays, _ = cached_inputs(row["size"])
    method = row["method"]
    scan = native_frequency() if method == "frequency" else probe(method)
    nrt.memsys_enable_stats()
    try:
        before = nrt.memsys_get_stats_alloc()
        (left, right, count), stack = scan(arrays[method], row["target"])
        allocations = nrt.memsys_get_stats_alloc() - before
    finally:
        nrt.memsys_disable_stats()
    ids = ("", "") if left < 0 else (rows[left][1], rows[right][1])
    if allocations or count != row["comparisons"] or ids != (row["left_id"], row["right_id"]):
        raise ValueError("Unexpected native allocation or replay mismatch")
    return dict(row, stack_bytes=stack, nrt_allocations=allocations, peak_mb=stack / 1e6,
                peak_with_index_mb=(stack + int(row["index_bytes"])) / 1e6)


def batches():
    for size in SIZES:
        seed, rows, arrays, _ = ready(size)
        rng = random.Random(seed)
        targets = [sum(r[0] for r in rng.sample(rows, 2)) if i % 2 else 10001 for i in range(100)]
        for run in range(1, 6):
            results = {}
            for method in (("pointer", "frequency") if run % 2 else ("frequency", "pointer")):
                fn, array = SEARCHES[method], arrays[method]
                start = perf_counter_ns()
                answers = [fn(array, t) for t in targets]
                ms = (perf_counter_ns() - start) / 1e6
                results[method] = [a[:2] for a in answers]
                yield dict(size=size, run=run, method=method, queries=len(targets), batch_ms=ms)
            if results["pointer"] != results["frequency"]:
                raise ValueError("Repeated queries disagree")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    root = args.output
    root.mkdir(parents=True, exist_ok=False)
    metadata = environment()
    metadata["profile_workers"] = args.workers
    (root / "environment.json").write_text(json.dumps(metadata, indent=2))
    records = []

    def capture():
        for row in trials():
            records.append(row)
            yield row

    write_rows(root / "timings.csv", capture())
    write_rows(root / "batches.csv", batches())
    print("Profiling native replays", flush=True)
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        write_rows(root / "trials.csv", pool.map(profile_row, records))
