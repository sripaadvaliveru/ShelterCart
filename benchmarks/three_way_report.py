"""Validate three-way trials, then export CSV means, SVG charts and an offline report."""
import argparse
import csv
import json
import math
from collections import defaultdict
from html import escape
from itertools import product
from pathlib import Path
from statistics import fmean

from .charts import chart
from .report import read_records
from .three_way import OUTPUT, SEARCHES, SIZES, dataset, order, verify

NAMES = {"naive": "Brute force", "pointer": "Two pointers", "frequency": "Indexed"}
CASES = {"match": "Valid pair", "miss": "No pair"}


def reduction(base, value):
    return 100 * (1 - value / base) if base > 0 else "NA"


def aggregate(root):
    records = read_records(root / "trials.csv")
    timed = read_records(root / "timings.csv")
    expected = set(product(SIZES, CASES, range(1, 6), SEARCHES))
    seen = {(r["size"], r["scenario"], r["run"], r["method"]) for r in records}
    if seen != expected or len(seen) != len(records):
        raise ValueError("Missing, duplicate or unexpected method trials")
    for sample, timing in zip(records, timed, strict=True):
        if any(sample[k] != v for k, v in timing.items()):
            raise ValueError("Profile and timing rows differ")

    groups = defaultdict(list)
    for size in SIZES:
        seed, rows, prices, hit = dataset(size)
        lookup = {name: i for i, (_, name) in enumerate(rows)}
        distinct = len(set(prices))
        pairs = {}
        for r in records:
            if r["size"] != size:
                continue
            case, method = r["scenario"], r["method"]
            found = case == "match"
            target = hit if found else 10001
            ids = (r["left_id"], r["right_id"])
            result = (*[lookup.get(key, -1) for key in ids], r["comparisons"])
            index = 24 * distinct if method == "frequency" else 0
            stack = int(r["stack_bytes"])
            build, first = float(r["build_ms"]), float(r["first_query_ms"])
            if not (r["seed"] == seed and r["target"] == target and r["found"] == found
                    and ids == pairs.setdefault(case, ids) and (found or ids == ("", ""))
                    and r["total"] == (target if found else "") and r["agreement"] == 1
                    and r["position"] == order(r["run"]).index(method) + 1
                    and int(r["distinct"]) == distinct and int(r["index_bytes"]) == index
                    and 0 < r["elapsed_ms"] < math.inf and 0 <= build <= first < math.inf
                    and (build > 0 if index else build == 0 and first == r["elapsed_ms"])
                    and stack > 0 and int(r["nrt_allocations"]) == 0
                    and float(r["peak_mb"]) == stack / 1e6
                    and float(r["peak_with_index_mb"]) == (index + stack) / 1e6
                    and verify(rows, target, method, result, distinct)):
                raise ValueError(f"Inconsistent trial: {r}")
            groups[size, case, method].append(r)

    summary = []
    for size, case, method in product(SIZES, CASES, SEARCHES):
        group = groups[size, case, method]

        def mean(key, name=method):
            return fmean(float(r[key]) for r in groups[size, case, name])

        ms = mean("elapsed_ms")
        summary.append(dict(size=size, scenario=case, method=method, target=group[0]["target"],
                            distinct=int(group[0]["distinct"]), runs=len(group),
                            agreements=sum(r["agreement"] for r in group),
                            mean_ms=ms, min_ms=min(r["elapsed_ms"] for r in group),
                            max_ms=max(r["elapsed_ms"] for r in group),
                            mean_comparisons=mean("comparisons"),
                            mean_build_ms=mean("build_ms"), mean_first_query_ms=mean("first_query_ms"),
                            mean_peak_mb=mean("peak_mb"), index_bytes=int(group[0]["index_bytes"]),
                            mean_peak_with_index_mb=mean("peak_with_index_mb"),
                            vs_naive_pct=reduction(mean("elapsed_ms", "naive"), ms),
                            vs_pointer_pct=reduction(mean("elapsed_ms", "pointer"), ms),
                            comparisons_vs_pointer_pct=reduction(mean("comparisons", "pointer"),
                                                                 mean("comparisons"))))
    return summary


def batch_means(root, summary):
    with (root / "batches.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    expected = set(product(SIZES, range(1, 6), ("pointer", "frequency")))
    keys = {(int(r["size"]), int(r["run"]), r["method"]) for r in rows}
    if len(keys) != len(rows) or keys != expected or any(
            r["queries"] != "100" or not 0 < float(r["batch_ms"]) < math.inf for r in rows):
        raise ValueError("Incomplete repeated-query sample")
    for size in SIZES:
        def average(method):
            return fmean(float(r["batch_ms"]) for r in rows
                         if int(r["size"]) == size and r["method"] == method)

        build = fmean(r["mean_build_ms"] for r in summary
                      if r["size"] == size and r["method"] == "frequency")
        yield dict(size=size, queries=100, runs=5, pointer_ms=average("pointer"),
                   indexed_ms=average("frequency"), estimated_with_build_ms=build+average("frequency"))


def page(summary, repeated, env):
    out = ['''<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>ShelterCart | Frequency index experiment</title>
    <style>
    body{max-width:1200px;margin:auto;padding:4%;background:#f8f7f3;color:#182f29;font:16px/1.5 system-ui}
    h1,h2{font-family:Georgia,serif;color:#174d3e}h1{font-size:clamp(30px,4vw,54px);margin:.3em 0}
    p{max-width:85ch}section{overflow:auto;margin:1.5em 0}svg{display:block;width:100%;height:auto;min-width:800px}
    table{background:white;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
    th,td{padding:10px;border-bottom:1px solid #dceae1;white-space:nowrap;text-align:right}
    th{background:#dceae1}td:nth-child(2){text-align:left}tr.frequency{color:#5044ae;font-weight:600}
    @media print{body{font-size:11px}svg{min-width:0}section{break-inside:avoid}th,td{padding:4px}}
    </style><body><b>SHELTERCART &nbsp; / &nbsp; ALGORITHM LAB</b>
    <h1>Does grouping equal prices help?</h1>
    <p>150 timed searches on the same sorted inputs. Each row averages five trials.
    All three methods returned the same ordered IDs or agreed there was no match.
    Indexed searches scan occupied prices. The first query includes index construction.</p>''']
    for metric in ("comparisons", "ms"):
        out.append(f"<section>{chart(summary, metric)}</section>")
    out.append("""<p>The generator uses even prices, so at most 4,996 prices occur.
    The full integer range allows 9,991. Hit costs depend on where the first
    solution occurs. Short runs are sensitive to scheduling and cache state.
    Search ranges in the table show the minimum and maximum of all five trials.</p>""")
    for case, label in CASES.items():
        out.append(f"""<h2>{label}</h2><section><table><tr><th>Products</th><th>Method</th>
          <th>Comparisons</th><th>Search ms</th><th>Range ms</th><th>Build ms</th><th>First query ms</th>
          <th>Peak B</th><th>Index B</th><th>Time saved vs baseline</th></tr>""")
        for r in summary:
            if r["scenario"] != case:
                continue
            method = r["method"]
            out.append(f"""<tr class="{method}"><td>{r['size']:,}</td><td>{NAMES[method]}</td>
              <td>{r['mean_comparisons']:,.0f}</td><td>{r['mean_ms']:,.5f}</td>
              <td>{r['min_ms']:.5f}–{r['max_ms']:.5f}</td>
              <td>{r['mean_build_ms']:.5f}</td><td>{r['mean_first_query_ms']:,.5f}</td>
              <td>{r['mean_peak_mb']*1e6:.0f}</td><td>{r['index_bytes']:,}</td>
              <td>{r['vs_naive_pct']:.5f}%</td></tr>""")
        out.append("</table></section>")
    out.append("""<h2>100 queries on unchanged stock</h2>
    <p>Five batches of 50 hits and 50 misses. The last column adds the mean measured
    build time to the mean indexed batch. Rebuild after changing stock or filters.</p>
    <section><table><tr><th>Products</th><th>Pointer ms</th><th>Indexed ms</th>
    <th>Estimated indexed + one build ms</th></tr>""")
    for r in repeated:
        out.append(f"""<tr><td>{r['size']:,}</td><td>{r['pointer_ms']:.5f}</td>
          <td>{r['indexed_ms']:.5f}</td><td>{r['estimated_with_build_ms']:.5f}</td></tr>""")
    out.append("""</table></section><p>Peak covers the native search frame. All native leaf replays
    allocated zero extra heap. Index bytes cover the retained array payload. Construction also
    uses a temporary 79,928-byte count array. Sorting, input storage, runtime and compiler
    overhead are excluded. Negative savings indicate a slower search.</p>""")
    out.append(f"<small>{escape(env['cpu'])} · {escape(env['started'])}</small></body></html>")
    return "".join(out)


def report(root):
    summary = aggregate(root)
    repeated = list(batch_means(root, summary))
    for name, rows in (("means", summary), ("batch_means", repeated)):
        with (root / f"{name}.csv").open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
    for metric in ("comparisons", "ms"):
        (root / f"{metric}.svg").write_text(chart(summary, metric), encoding="utf8")
    env = json.loads((root / "environment.json").read_text())
    (root / "report.html").write_text(page(summary, repeated, env), encoding="utf8")
    print("Verified 150 searches, 150 native replays and 50 batches.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    report(parser.parse_args().output)
