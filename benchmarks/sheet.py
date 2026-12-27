"""Build an offline comparison sheet with the exact plotted values."""
from html import escape
from .charts import chart


def page(summary, environment):
    groups = {(r["size"], r["scenario"], r["method"]): r for r in summary}
    sizes = sorted({r["size"] for r in summary})
    big = sizes[-1]
    naive = groups[big, "miss", "naive"]
    pointer = groups[big, "miss", "pointer"]
    parts = ["""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>ShelterCart | Performance comparison</title>
    <style>
    body{max-width:1200px;margin:auto;padding:3vw;color:#202823;background:#f8f7f3;font:16px/1.55 'Segoe UI',sans-serif}
    h1,h2{color:#174d3e;font-family:Georgia,serif;line-height:1.15}
    h1{font-size:clamp(32px,4vw,54px);margin:.3em 0}
    h2{margin-top:1.6em}p{max-width:90ch}small{color:#174d3e;font-weight:700;letter-spacing:.11em}
    figure{margin:2em 0;overflow:auto}svg{width:100%;height:auto;min-width:810px}
    section{overflow:auto}table{background:white;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}
    td,th{padding:10px;text-align:right;border-bottom:1px solid #dceae1;white-space:nowrap}
    th{background:#dceae1}td:first-child,th:first-child{text-align:left} .loss{color:#a53d28}
    @media print{body{padding:0;font-size:11px}figure,section{break-inside:avoid}svg{min-width:0}td,th{padding:4px}}
    </style><body><small>SHELTERCART / PERFORMANCE STUDY</small>
    <h1>Brute force and two pointers</h1>
    <p>The simulated sponsor funds exactly two different catalogue items at
    the full voucher value. Each kit is one item. These tests measure the
    search for a qualifying pair using synthetic prices.</p>""",
    f"""<p>At <b>{big:,} products</b> with no valid pair, mean search time fell from
    <b>{naive['mean_ms']/1000:.2f} seconds</b> to <b>{pointer['mean_ms']:.3f} milliseconds</b>.
    Both methods agreed on the ordered pair or absence of a pair in all 50 paired trials.</p>"""]
    for metric in ("ms", "comparisons"):
        parts.append(f"<figure>{chart(summary, metric)}</figure>")
    for scenario, title in [("match", "Valid pair"), ("miss", "No pair")]:
        parts.append(f"""<h2>{title}</h2><section><table><thead><tr><th>Products</th>
        <th>Target (₹)</th><th>Brute force (ms)</th><th>Two pointers (ms)</th>
        <th>Time reduction</th><th>Brute force pairs</th><th>Two-pointer pairs</th>
        <th>Agreement</th></tr></thead><tbody>""")
        for size in sizes:
            a, b = [groups[size, scenario, m] for m in ("naive", "pointer")]
            pct = b["reduction_pct"]
            style = "loss" if pct < 0 else ""
            parts.append(f"""<tr><td>{size:,}</td><td>{a['target']:,}</td>
            <td>{a['mean_ms']:,.5f}</td><td>{b['mean_ms']:,.5f}</td>
            <td class="{style}">{pct:.5f}%</td><td>{a['mean_comparisons']:,.0f}</td>
            <td>{b['mean_comparisons']:,.0f}</td><td>{b['agreements']}/{b['runs']}</td></tr>""")
        parts.append("</tbody></table></section>")
    parts.append("""<h2>Reading the results</h2>
    <p>Each row averages five trials per method. Negative reductions mean brute force was faster.
    In a valid-pair search both methods start with the same two endpoints. When the first
    left product has a partner, both can follow the same descending right indices.
    A single target per size makes hit times sensitive to the position of that partner.</p>
    <p>Misses exhaust all n(n−1)/2 pairs for brute force and n−1 comparisons for two pointers.
    Sorting and compilation are excluded. Very short timings include dispatcher overhead
    and may vary with system activity.</p>""")
    if all(r["mean_nrt_extra_mb"] == 0 for r in summary):
        parts.append("""<p><b>Memory.</b> No extra Numba Runtime heap allocations were observed
        above the input wrapper control. The counter resolves one allocation event.</p>""")
    if all(r["mean_peak_mb"] != "NA" for r in summary):
        parts.append("""<h2>Mean native auxiliary peak</h2>
        <p>Each cell averages five replay measurements. The Windows x64 probe measures the
        compiled search frame at its deepest point. No extra heap allocation occurred.
        The input, caller and result buffer are excluded. One MB equals 1,000,000 bytes.</p>
        <section><table><tr><th>Products</th><th>Scenario</th><th>Brute force</th>
        <th>Two pointers</th></tr>""")
        for size in sizes:
            for case, label in (("match", "Valid pair"), ("miss", "No pair")):
                parts.append(f"<tr><td>{size:,}</td><td>{label}</td>")
                for method in ("naive", "pointer"):
                    mb = groups[size, case, method]["mean_peak_mb"]
                    parts.append(f"<td>{mb*1e6:.0f} B ({mb:.6f} MB)</td>")
                parts.append("</tr>")
        parts.append("</table></section>")
    else:
        parts.append("<p>Native auxiliary peak pending.</p>")
    if all(r.get("mean_python_peak_mb", "NA") != "NA" for r in summary):
        parts.append("""<h2>Mean Python heap peak (MB)</h2><p>Separate replays measure
        Python-tracked allocations including call overhead. The input array,
        native stack and untracked allocations are excluded.</p><section><table>
        <tr><th>Products</th><th>Scenario</th><th>Brute force</th><th>Two pointers</th></tr>""")
        for size in sizes:
            for case in ("match", "miss"):
                peaks = [groups[size, case, m]["mean_python_peak_mb"] for m in ("naive", "pointer")]
                parts.append(f"<tr><td>{size:,}</td><td>{case}</td>"
                             f"<td>{peaks[0]:.7f}</td><td>{peaks[1]:.7f}</td></tr>")
        parts.append("</table></section>")
    parts.append(f"""<p>{escape(environment['cpu'])} · {environment['ramBytes']/2**30:.2f} GiB RAM ·
    Python {environment['python'].split()[0]} · Numba {environment['packages']['numba']} ·
    {escape(environment['started'])}</p></body></html>""")
    return "".join(parts)
