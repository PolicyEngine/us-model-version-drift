"""Compare main with the change on 1,500 random made-up households, with months that agree and with months that differ."""
import json, os, pickle, sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import numpy as np
from code_lib import BASE, HERE, OUT, REPO, TMP, changed, child, main_tree

YEAR = os.environ.get("AM_YEAR", "2026")
NUMBER = os.environ.get("AM_N", "1500")
LIMIT = os.environ.get("AM_LIMIT", "2700")
main_tree()
OUT.mkdir(parents=True, exist_ok=True)
rules = [p.rsplit("/", 1)[1][:-3] for p in changed()]
trees = {"main": BASE, "new": REPO}
runs = [(t, m) for m in ("same", "vary") for t in ("main", "new")]
running, waiting = [], list(runs)
while running or waiting:
    while waiting and len(running) < 2:
        tree, mode = waiting.pop(0)
        file, log = TMP / f"{tree}-{mode}.pkl", OUT / f"calc-{YEAR}-{tree}-{mode}.log"
        running.append((child(trees[tree], HERE / "code_calc.py", file, YEAR, mode, NUMBER, LIMIT, ",".join(rules), log=log), tree, mode))
    running = [r for r in running if r[0].poll() is None]
    time.sleep(2)
data = {}
for tree, mode in runs:
    file = TMP / f"{tree}-{mode}.pkl"
    print(tree, mode, open(OUT / f"calc-{YEAR}-{tree}-{mode}.log").read()[-700:])
    data[tree, mode] = pickle.load(open(file, "rb"))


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


out = {"same": report(("main", "same"), ("new", "same"), "same months: main against the change")}
out["vary"] = report(("main", "vary"), ("new", "vary"), "months differ: main against the change")
out["oracle"] = [r for r in report(("main", "same"), ("new", "vary"), "main with every month set to the any-month answer, against the change with months that differ") if r["variable"] in rules]
print("\n## changed rules that differ from that any-month answer:", json.dumps(out["oracle"], indent=1))
moved = {r["variable"] for r in out["vary"]}
print("\n## changed rules no household moved:", sorted(set(rules) - moved))

# Computed Medicare Savings Program eligibility that differs by month.
results, meta, _ = data["new", "same"]
base = data["main", "same"][0]
months = np.stack([results[("msp_eligible", f"{YEAR}-{m:02d}")] for m in range(1, 13)], axis=1)
varies = months.any(axis=1) & ~months.all(axis=1)
flip = differ(base[("part_d_lis_deemed_eligible", YEAR)], results[("part_d_lis_deemed_eligible", YEAR)])
print(f"\n## msp_eligible: any month {int(months.any(axis=1).sum())}, every month {int(months.all(axis=1).sum())}, differs by month {int(varies.sum())}, true before December only {int((varies & ~months[:, 11]).sum())}; deemed changes {int(flip.sum())}")
for i in np.flatnonzero(varies)[:60]:
    print("  ", meta["state_person"][i], "".join("x" if v else "." for v in months[i]), "deemed", bool(base[("part_d_lis_deemed_eligible", YEAR)][i]), "->", bool(results[("part_d_lis_deemed_eligible", YEAR)][i]),
          "Extra Help", float(base[("part_d_lis", YEAR)][i]), "->", float(results[("part_d_lis", YEAR)][i]))
true_counts = {n: (int(np.count_nonzero(base[(n, YEAR)])), int(base[(n, YEAR)].size)) for n in rules if (n, YEAR) in base}
print("\n## nonzero values of each changed rule on main (same months):", json.dumps(true_counts))
json.dump(out, open(OUT / f"compare-{YEAR}.json", "w"), indent=1)
