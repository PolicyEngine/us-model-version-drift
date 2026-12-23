"""Main against the change, on random homes with a seed of its own. Prints every variable that differs, and checks the changed rules against main with the flags filled in."""
import os, pickle, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from chk_lib import BASE, HERE, OUT, REPO, RULES, TMP, run_all, worktree

import numpy as np

worktree(BASE)
PLAN = [(2026, "none,annual,vary", "any,june,january", 330, 40971), (2023, "none,annual,vary", "any", 260, 5113), (2027, "none,vary", "any", 260, 77003)]
PLAN = [row for row in PLAN if str(row[0]) == os.environ.get("CHK_YEAR", str(row[0]))]
jobs = []
for year, modes, fills, count, seed in PLAN:
    jobs.append((f"new-{year}", REPO, HERE / "chk_calc.py", [TMP / f"new-{year}.pkl", year, modes, count, seed, "down"]))
    jobs.append((f"main-{year}", BASE, HERE / "chk_calc.py", [TMP / f"main-{year}.pkl", year, modes + "," + fills, count, seed, "down"]))
codes = run_all(jobs, 2)
for name, *_ in jobs:
    print("\n==", name, codes[name], "\n" + "\n".join((OUT / f"{name}.log").read_text(errors="replace").splitlines()[-8:])[:3500])


def differ(a, b):
    if a.shape != b.shape:
        return np.ones(max(a.size, b.size), bool)
    if a.dtype.kind in "fiub" and b.dtype.kind in "fiub":
        return ~np.isclose(a.astype(float), b.astype(float), rtol=1e-6, atol=0.005, equal_nan=True)
    return a.astype(str) != b.astype(str)


for year, modes, fills, count, seed in PLAN:
    if codes[f"new-{year}"][0] or codes[f"main-{year}"][0]:
        continue
    new, entity, reads = pickle.load(open(TMP / f"new-{year}.pkl", "rb"))
    old, _, _ = pickle.load(open(TMP / f"main-{year}.pkl", "rb"))
    for mode in modes.split(","):
        (a, ea, la), (b, eb, lb) = old[mode], new[mode]
        same = moved = 0
        print(f"\n######## {year} {mode}: loops main {la} new {lb}; errors only on one side {sorted(set(ea) ^ set(eb))[:10]}")
        for key in b:
            if key not in a:
                continue
            d = differ(a[key], b[key])
            if not d.any():
                same += 1
                continue
            moved += 1
            i = int(np.flatnonzero(d)[0])
            up = int((b[key][d].astype(float) > a[key][d].astype(float)).sum()) if a[key].dtype.kind in "fiub" else -1
            where = ""
            if entity.get(key[0]) == "person":
                where = dict(zip(*np.unique(b[("STATE", "")][d], return_counts=True)))
            if moved <= (70 if mode != "vary" else 45) or key[0] in sum(RULES.values(), []):
                print(f"  {key[0]} {key[1]} [{entity.get(key[0])}] {int(d.sum())} differ, {up} up; first #{i}: {a[key][i]} -> {b[key][i]} {where}")
        print(f"  {same} equal, {moved} differ")
    print(f"\n######## {year}: the new answers with months that differ, against main with every month set to the reading the rule should take")
    b = new["vary"][0]
    for reading, names in RULES.items():
        if reading not in fills.split(","):
            continue
        a = old[reading][0]
        for name in names:
            key = (name, str(year))
            if key in a and key in b:
                d = differ(a[key], b[key])
                changed_from_main = int(differ(old["vary"][0][key], b[key]).sum())
                print(f"  {name}: {int(d.sum())} of {d.size} differ from main filled with {reading}; {changed_from_main} moved from main as is", [(int(i), str(a[key][i]), str(b[key][i])) for i in np.flatnonzero(d)[:4]])
    print(f"######## {year}: yearly formulas that read a monthly yes/no flag for the whole year on the changed tree")
    print("  ", reads)
