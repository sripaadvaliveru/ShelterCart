"""Reproduce the SRS trials with python -m benchmarks.run."""
import argparse
import csv
import ctypes
import json
import os
import platform
import random
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import distributions
from pathlib import Path

import numba
import numpy as np
from numba.core.runtime import _nrt_python as nrt

from backend.algorithms.search import naive_loop, pointer_loop

SIZES = (1000, 10000, 50000, 100000, 500000)
METHODS = {"naive": naive_loop, "pointer": pointer_loop}
ROOT = Path(__file__).parent / "results"


def dataset(size):
    seed = 20261225 + size
    rng = random.Random(seed)
    rows = sorted((rng.randrange(10, 10001, 2), f"P{i:06d}") for i in range(size))
    if not any(a[0] == b[0] for a, b in zip(rows, rows[1:])):
        raise ValueError("Dataset lacks duplicate prices")
    a, b = rng.sample(rows, 2)
    prices = np.array([p for p, _ in rows], dtype=np.int64)
    prices.flags.writeable = False
    return seed, rows, prices, a[0] + b[0]


def environment():
    if os.name == "nt":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0]
        status = (ctypes.c_uint64 * 8)()
        status[0] = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError("Memory query failed")
        ram = status[1]
    else:
        cpu = platform.processor() or platform.machine()
        ram = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    return dict(started=datetime.now(timezone.utc).isoformat(), cpu=cpu, ramBytes=ram,
                os=platform.platform(), python=sys.version, logicalCpus=os.cpu_count(),
                packages={p.name: p.version for p in distributions()},
                build=dict(opt=str(numba.config.OPT), cpu=numba.config.CPU_NAME or "native",
                           jit=True, fastmath=False, parallel=False, dtype="int64", cache=True),
                clock=vars(time.get_clock_info("perf_counter")))


def timed(fn, prices, target):
    start = time.perf_counter_ns()
    result = fn(prices, target)
    elapsed = time.perf_counter_ns() - start
    return result, elapsed / 1e6


def profile(fn, prices, target):
    # The dispatcher creates one input MemInfo wrapper even for an empty vector.
    nrt.memsys_enable_stats()
    try:
        def call(array):
            before = nrt.memsys_get_stats_alloc()
            result = fn(array, target)
            return result, nrt.memsys_get_stats_alloc() - before

        _, baseline = call(prices[:0])
        result, allocations = call(prices)
        return result, baseline, allocations
    finally:
        nrt.memsys_disable_stats()


def validate(rows, target, method, result):
    left, right, count = result
    n = len(rows)
    if target == 10001:
        expected = n - 1 if method == "pointer" else n * (n - 1) // 2
        return result == (-1, -1, expected)
    return (0 <= left < right < n and rows[left][1] != rows[right][1]
            and rows[left][0] + rows[right][0] == target and count > 0)


def trials():
    for size in SIZES:
        seed, rows, prices, hit = dataset(size)
        for fn in METHODS.values():
            fn(prices, hit)
        for scenario, target in [("match", hit), ("miss", 10001)]:
            for run in range(1, 6):
                order = list(METHODS) if run % 2 else list(reversed(METHODS))
                pair = {}
                for method in order:
                    pair[method] = timed(METHODS[method], prices, target)
                agree = pair["naive"][0][:2] == pair["pointer"][0][:2]
                for position, method in enumerate(order, 1):
                    result, elapsed = pair[method]
                    left, right, count = result
                    found = left >= 0
                    yield dict(size=size, seed=seed, scenario=scenario, target=target,
                               run=run, position=position, method=method, elapsed_ms=elapsed,
                               comparisons=count, found=found,
                               left_id=rows[left][1] if found else "",
                               right_id=rows[right][1] if found else "",
                               total=rows[left][0]+rows[right][0] if found else "",
                               agreement=int(agree and validate(rows, target, method, result)))
                print("Timed", size, scenario, run, flush=True)


def write_rows(path, records):
    with path.open("x", newline="", encoding="utf8") as stream:
        writer = None
        for record in records:
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=record.keys())
                writer.writeheader()
            writer.writerow(record)
            stream.flush()


def profiled(records):
    from itertools import groupby
    for size, group in groupby(records, lambda r: r["size"]):
        _, rows, prices, _ = dataset(size)
        for fn in METHODS.values():
            fn(prices, int(prices[0]) + int(prices[-1]))
        for row in group:
            method, target = row["method"], row["target"]
            result, baseline, allocations = profile(METHODS[method], prices, target)
            left, right, count = result
            if (not validate(rows, target, method, result) or count != row["comparisons"]
                    or (left >= 0 and (rows[left][1], rows[right][1]) !=
                        (row["left_id"], row["right_id"]))):
                raise ValueError(f"Profile result differs: {row}")
            yield dict(**row, nrt_baseline=baseline, nrt_allocations=allocations,
                       nrt_extra_mb=0 if allocations == baseline == 1 else "NA",
                       peak_mb="NA")
            if row["position"] == 2:
                print("Profiled", size, row["scenario"], row["run"], flush=True)


def run(root):
    root.mkdir(exist_ok=True, parents=True)
    with (root / "environment.json").open("x") as file:
        json.dump(environment(), file, indent=2)
    records = []

    def capture():
        for row in trials():
            records.append(row)
            yield row

    write_rows(root / "timings.csv", capture())
    if not all(r["agreement"] for r in records):
        raise ValueError("Inspect timings.csv for disagreements")
    write_rows(root / "raw.csv", profiled(records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT)
    run(parser.parse_args().output)
