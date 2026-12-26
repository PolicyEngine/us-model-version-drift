"""compare_wa.py OLD NEW: what a new commit changes against an earlier count: the families whose grant with the repair differs, nearer the law or further."""
import collections, importlib, os, pathlib, sys
OLD, NEW = map(pathlib.Path, sys.argv[1:3]); print("\n== what the new commit changes against", OLD.name); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = ["", str(NEW / "file")]
import tally_file_wa as F
new = {u: F.f(r["wa_tanf@1"]) for u, r in F.units["repair"].items()}; people, rows = dict(F.people), {v: dict(x) for v, x in F.units.items()}
sys.argv = ["", str(OLD / "file")]; importlib.reload(F); old = {u: F.f(r["wa_tanf@1"]) for u, r in F.units["repair"].items()}
F.people.update({u: p for u, p in people.items() if u not in F.people}); [F.units[v].update({u: r for u, r in rows[v].items() if u not in F.units[v]}) for v in rows]; c = collections.Counter()
for u in sorted(set(old) | set(new)):
    a, b = old.get(u, 0), new.get(u, 0)
    if abs(a - b) < .005: continue
    l = F.by_law(F.home(u, 1), (2026, 1))[0]; k = "nearer" if abs(b - l) < abs(a - l) else "further" if abs(b - l) > abs(a - l) else "as far"; c[k] += 1; print(f"  file unit {u}: before {a:.2f}, now {b:.2f}, law {l}, {k}") if c.total() <= 40 else None
print("file, every state's units, January:", dict(c) or "no unit differs")
from sweep_homes_wa import results, true_home
from law_wa import by_law
rd = lambda d, n: results(d / "sweep", n); H, A, B, M = rd(NEW, "homes"), rd(OLD, "repair"), rd(NEW, "repair"), rd(NEW, "main")
if [h for h in H if h["kind"] != "anchor"] != [h for h in rd(OLD, "homes") if h["kind"] != "anchor"]: sys.exit("the made-up homes differ, so the sweeps can't be compared family by family")
at = {h["n"]: a for h, a in zip(rd(OLD, "homes"), A) if h["kind"] != "anchor"}
for word, m in (("January", 1), ("November", 11)):
    c = collections.Counter()
    for h, b, x in zip(H, B, M):
        if h["kind"] == "anchor" or abs(at[h["n"]]["tanf"][m - 1] - b["tanf"][m - 1]) < .005: continue
        l = sum(n[4] for n in by_law(true_home(h, x["ssi"]), (2026, m))[1] if n[3] == "TANF"); p, q, r = at[h["n"]]["tanf"][m - 1], b["tanf"][m - 1], x["tanf"][m - 1]
        c["differ"] += 1; c["nearer"] += abs(q - l) < abs(p - l); c["further"] += abs(q - l) > abs(p - l); c["now as on main"] += abs(q - r) < .005
    print(f"sweep, {word}:", dict(c) or "no family differs")
