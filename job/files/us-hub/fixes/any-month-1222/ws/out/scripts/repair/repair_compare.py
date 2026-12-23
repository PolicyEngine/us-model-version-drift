"""Compare main with the change on 1,500 random made-up households, with months that agree and with months that differ."""
import json, os, pickle, sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import numpy as np
from repair_lib import BASE, HERE, OUT, REPO, TMP, changed, child, main_tree

YEAR = os.environ.get("AM_YEAR", "2026")
MODE = os.environ.get("AM_MODE", "same")
NUMBER = os.environ.get("AM_N", "1100")
PARTS = int(os.environ.get("AM_PARTS", "15"))
main_tree()
OUT.mkdir(parents=True, exist_ok=True)
rules = [p.rsplit("/", 1)[1][:-3] for p in changed()]
trees = {"main": BASE, "new": REPO}
runs = [(t, MODE, k) for k in range(PARTS) for t in ("main", "new")]
if MODE == "vary":
    runs.insert(2, ("main", "same", 0))
if os.environ.get("AM_ONLY"):  # the changed rules and the programs they lead to, not every variable
    runs = [(t, m, 0) for m in ("same", "vary") for t in ("main", "new")]
running, waiting = [], list(runs)
while running or waiting:
    while waiting and len(running) < 2:
        tree, mode, part = waiting.pop(0)
        file, log = TMP / f"{tree}-{mode}-{part}.pkl", OUT / f"calc-{YEAR}-{tree}-{mode}-{part}.log"
        running.append(child(trees[tree], HERE / "repair_calc.py", file, YEAR, mode, NUMBER, 1500, ",".join(rules), part, PARTS, log=log))
    running = [r for r in running if r.poll() is None]
    time.sleep(1)
data = {}
for tree, mode, part in runs:
    file = TMP / f"{tree}-{mode}-{part}.pkl"
    text = open(OUT / f"calc-{YEAR}-{tree}-{mode}-{part}.log").read()
    print(tree, mode, part, text.splitlines()[-1][:300] if text else "no log")
    if not file.exists():
        print("  NO RESULT:", text[-600:])
        continue
    results, meta, entities = pickle.load(open(file, "rb"))
    if (tree, mode) in data:
        data[tree, mode][0].update(results)
        data[tree, mode][1]["errors"].update(meta["errors"])
        data[tree, mode][1]["spirals"].update({f"{k} part {part}": v for k, v in meta["spirals"].items()})
    else:
        data[tree, mode] = (results, meta, entities)


def differ(a, b):
    if a.shape != b.shape:
        return np.ones(max(a.size, b.size), dtype=bool)
    if a.dtype.kind in "fc" or b.dtype.kind in "fc":
        x, y = a.astype(float), b.astype(float)
        return ~((x == y) | (np.isnan(x) & np.isnan(y)))
    return a != b


def report(left, right, title):
    (a, ma, entities), (b, mb, _) = data[left], data[right]
    rows = []
    for key in a:
        if key in b:
            d = differ(a[key], b[key])
            if d.any():
                x, y = a[key], b[key]
                row = dict(variable=key[0], period=key[1], entity=entities[key[0]], count=int(d.sum()))
                if x.dtype.kind in "fiu" and x.shape == y.shape:
                    row["change"] = round(float(y.astype(float).sum() - x.astype(float).sum()), 2)
                elif x.dtype.kind == "b":
                    row["to_true"], row["to_false"] = int((~x & y).sum()), int((x & ~y).sum())
                if entities[key[0]] == "person":
                    states, counts = np.unique(ma["state_person"][d], return_counts=True)
                    row["states"] = dict(zip(map(str, states), map(int, counts)))
                rows.append(row)
    only = sorted(set(a) ^ set(b))
    print(f"\n## {title}: {len(set(a) & set(b))} values compared, {len(rows)} differ, {len(only)} calculated on one side only {only[:5]}")
    print("errors same:", ma["errors"] == mb["errors"], len(ma["errors"]), len(mb["errors"]), "spirals", ma["spirals"], mb["spirals"])
    if ma["errors"] != mb["errors"]:
        keys = [k for k in set(ma["errors"]) | set(mb["errors"]) if ma["errors"].get(k) != mb["errors"].get(k)]
        for k in keys[:10]:
            print("  error differs", k, ma["errors"].get(k), "|", mb["errors"].get(k))
    for r in rows:
        print("  ", json.dumps(r))
    return rows


if os.environ.get("AM_ONLY"):
    report(("main", "same"), ("new", "same"), "same months: main against the change")
out = {MODE: report(("main", MODE), ("new", MODE), f"{MODE} months: main against the change")}
if MODE == "vary":
    out["oracle"] = [r for r in report(("main", "same"), ("new", "vary"), "main with every month set to the any-month answer, against the change with months that differ") if r["variable"] in rules]
    print("\n## changed rules that differ from that any-month answer:", json.dumps(out["oracle"], indent=1))
moved = {r["variable"] for r in out[MODE]}
print("\n## changed rules no household moved:", sorted(set(rules) - moved))

# Computed Medicare Savings Program eligibility that differs by month.
results, meta, _ = data["new", MODE]
base = data["main", MODE][0]
months = np.stack([results[("msp_eligible", f"{YEAR}-{m:02d}")] for m in range(1, 13)], axis=1)
varies = months.any(axis=1) & ~months.all(axis=1)
flip = differ(base[("part_d_lis_deemed_eligible", YEAR)], results[("part_d_lis_deemed_eligible", YEAR)])
print(f"\n## msp_eligible: any month {int(months.any(axis=1).sum())}, every month {int(months.all(axis=1).sum())}, differs by month {int(varies.sum())}, true before December only {int((varies & ~months[:, 11]).sum())}; deemed changes {int(flip.sum())}")
for i in np.flatnonzero(varies)[:60]:
    print("  ", meta["state_person"][i], "".join("x" if v else "." for v in months[i]), "deemed", bool(base[("part_d_lis_deemed_eligible", YEAR)][i]), "->", bool(results[("part_d_lis_deemed_eligible", YEAR)][i]),
          "Extra Help", float(base[("part_d_lis", YEAR)][i]), "->", float(results[("part_d_lis", YEAR)][i]))
true_counts = {n: (int(np.count_nonzero(base[(n, YEAR)])), int(base[(n, YEAR)].size)) for n in rules if (n, YEAR) in base}
print("\n## nonzero values of each changed rule on main:", json.dumps(true_counts))
json.dump(out, open(OUT / f"compare-{YEAR}-{MODE}.json", "w"), indent=1)
