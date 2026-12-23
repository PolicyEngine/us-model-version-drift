"""Markdown tables from the saved timings and counts. Reads results only; runs no model."""
import collections, json, os, re
OUT = "/w/us-hub/fixes/deeming-speed-1221/ws/out"
NAMES = {
    "batch UT-VT-VA-WA-WV": "Batch: UT, VT, VA, WA, WV", "batch SC-SD-TN-TX": "Batch: SC, SD, TN, TX",
    "UT+VAx30": "UT + VA, ten types x 30", "UT+VA": "UT + VA, ten types", "MO+UT+VA": "Missouri caretaker + UT + VA",
    "CO+VA": "**CO + VA, ten types**", "six": "CO, IN, KS, OH, UT, VA, ten types", "MO+CO+VA": "**Missouri caretaker + CO + VA**",
    "UT+VA with a candidate": "UT + VA + one Utah facility resident", "full batch UT-VT-VA-WA-WV": "Batch: the same five states, full size",
    "all states": "**Batch: all states**", "all states but CO": "Batch: all states but CO", "all states but VA": "Batch: all states but VA",
    "all states but CO and VA": "Batch: all states but CO and VA", "all states, full size": "**Batch: all states, full size**",
    "all states but CO, full size": "Batch: all states but CO, full size", "MO+UT": "Missouri caretaker + UT", "MO+CO": "Missouri caretaker + CO",
}
runs = collections.defaultdict(lambda: collections.defaultdict(list))
for name in ("perf", "perf-mixed", "perf-more"):
    if os.path.exists(f"{OUT}/{name}.jsonl"):
        for line in open(f"{OUT}/{name}.jsonl"):
            d = json.loads(line)
            runs[d["case"]][d["label"]].append(d)
print("| Situation | People | Wall time, s | CPU time, s | Peak memory, MB | Of which loading, MB | Runs each |\n|---|---:|---:|---:|---:|---:|---:|")
for case, name in NAMES.items():
    if case not in runs:
        continue
    b, n = runs[case]["base"], runs[case]["new"]
    totals = {d["total"] for d in b + n}
    assert len(totals) == 1, (case, totals)
    mean = lambda ds, key: sum(d[key] for d in ds) / len(ds) if ds else None
    pair = lambda key, form: " -> ".join("not run" if mean(ds, key) is None else form.format(mean(ds, key)) for ds in (b, n))
    print(f"| {name} | {(b + n)[0]['people']:,} | {pair('wall', '{:.1f}')} | {pair('cpu', '{:.1f}')} | {pair('peak_mb', '{:,.0f}')} | {mean(b + n, 'before_mb'):,.0f} | {len(b)}, {len(n)} |")
counts = collections.defaultdict(dict)
for kind in ("measured", "mixed"):
    for label in ("base", "new"):
        path = f"{OUT}/{kind}-{label}.txt"
        for line in open(path) if os.path.exists(path) else ():
            if found := re.match(rf"{label} (.*) (\d+) people wall", line):
                case = found[1]
                counts[case][label] = {}
            else:
                key, value = line.split()[:2]
                counts[case][label][key] = int(value)
COLUMNS = ["_calculate", "branches", "_ssi_established_spouse_indices", "ssi_parental_child_allocation_total", "_ssi_is_married", "_parent_indices", "ssi_student_earnings", "value_nth_person"]
print("\n| Situation | " + " | ".join(f"`{c}`" if c != "branches" else "Branches" for c in COLUMNS) + " |\n|---|" + "---:|" * len(COLUMNS))
for case, name in NAMES.items():
    if len(counts.get(case, {})) == 2:
        print(f"| {name} | " + " | ".join(f"{counts[case]['base'][c]:,} -> {counts[case]['new'][c]:,}" for c in COLUMNS) + " |")
