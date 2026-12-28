"""Standalone SVG exports. Both panels share a scale within each figure."""
from math import ceil, floor, log10


def chart(summary, metric):
    key = "mean_" + metric
    title = "Mean execution time (ms)" if metric == "ms" else "Mean pair comparisons"
    values = [r[key] for r in summary]
    if min(values) <= 0:
        raise ValueError("Log charts require positive values. Check clock resolution.")
    lo = floor(log10(min(values)))
    hi = max(lo + 1, ceil(log10(max(values))))
    sizes = sorted({r["size"] for r in summary})
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 600" width="1280" height="600">',
             f'<title>ShelterCart | {title}</title>',
             '<rect width="1280" height="600" fill="#f8f7f3"/>',
             '<g font-family="Segoe UI, sans-serif" font-size="15" fill="#202823">']

    def text(x, y, label, anchor="start", style=""):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" {style}>{label}</text>')

    def marker(x, y, color, method):
        if method == "frequency":
            parts.append(f'<path d="M{x} {y-7}l6 12h-12z" fill="{color}" stroke="white"/>')
        elif method == "pointer":
            parts.append(f'<circle cx="{x}" cy="{y}" r="4.5" fill="{color}" stroke="white"/>')
        else:
            parts.append(f'<path d="M{x} {y-9}l9 9 -9 9 -9 -9z" fill="{color}"/>')

    text(42, 38, "SHELTERCART   /   ALGORITHM LAB", style='font-weight="700" fill="#174d3e"')
    text(40, 85, title, style='font-family="Georgia,serif" font-size="36" font-weight="bold"')
    methods = [("naive", "Brute Force", "#a53d28"), ("pointer", "Two-Pointer", "#174d3e")]
    if any(r["method"] == "frequency" for r in summary):
        methods.append(("frequency", "Indexed", "#5044ae"))
    legend_x = 920 - (len(methods) - 2) * 160
    for i, (method, name, color) in enumerate(methods):
        marker(legend_x+i*160, 67, color, method)
        text(legend_x+18+i*160, 73, name, style='font-weight="600"')

    def y(value):
        return round(475 - 285 * (log10(value)-lo) / (hi-lo), 2)

    for offset, case, label in [(30, "match", "Valid pair"), (650, "miss", "No pair")]:
        parts.append(f'<rect x="{offset}" y="115" width="600" height="425" fill="white" rx="14"/>')
        text(offset+28, 156, label, style='font-size="23" font-weight="600"')
        start = offset+88
        def x(n):
            return round(start + 464*log10(n/sizes[0])/log10(sizes[-1]/sizes[0]), 2)
        for power in range(lo, hi+1):
            value = 10**power
            tick = f"{value:g}" if power < 3 else f"{value/10**(power//3*3):g}{' kMBT'[power//3]}"
            text(start-12, y(value)+5, tick, "end")
            parts.append(f'<path d="M{start} {y(value)}h464" stroke="#dceae1"/>')
        for size in sizes:
            text(x(size), 502, f"{size//1000}k", "middle")
        text(start+232, 527, "Products", "middle")
        for method, name, color in methods:
            points = sorted((x(r["size"]), y(r[key]), r["size"], r[key]) for r in summary
                            if r["scenario"] == case and r["method"] == method)
            coords = " ".join(f"{a},{b}" for a, b, _, _ in points)
            parts.append(f'<polyline points="{coords}" fill="none" stroke="{color}" stroke-width="3"/>')
            for a, b, n, value in points:
                display = f"{value:,.6f} ms" if metric == "ms" else f"{value:,.0f} comparisons"
                parts.append(f'<g><title>{name} · {n:,} products · {display}</title>')
                marker(a, b, color, method)
                parts.append('</g>')
    text(42, 578, "Five trials per point   ·   Both axes logarithmic   ·   Search only, excluding sorting and compilation")
    return "".join(parts) + "</g></svg>"
