"""On a GitHub runner: main, the change before the repair and the change now, against the lawful grant."""
import json, os, pathlib, subprocess, sys, time
from collections import Counter

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
sys.path.insert(0, str(F))
import homes as H  # noqa: E402

word = lambda n: (F / n).read_text().split()[0]
TREES = {"main": (None, None), "before": ("before.patch", "before-tree.txt"), "now": ("change.patch", "tree.txt")}
got = {}
for name, (patch, want) in TREES.items():
    t = f"/w/count-{name}"
    git = lambda *a: subprocess.run(["git", "-C", t, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", t], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(F / patch))
        assert git("write-tree") == word(want), name
    subprocess.run([sys.executable, "-I", "-B", str(F / "one_tree.py"), t, CORE, f"/w/count-{name}.json"], check=True)
    got[name] = json.load(open(f"/w/count-{name}.json"))
    print("amounts of", name, "done", flush=True)

print("\nEXAMPLES (grant for the year: main / before the repair / now | by law | SNAP | net income)")
for name, (year, _, law) in H.EXAMPLES.items():
    print(f"  {year} {name}: " + " / ".join(f"{got[t][name][0]:,.2f}" for t in TREES) + f" | {law:,} | " + " / ".join(f"{got[t][name][1]:,.0f}" for t in TREES) + " | " + " / ".join(f"{got[t][name][2]:,.0f}" for t in TREES))
hs = H.homes()
print("\nhomes", len(hs), "| parent on SSI", sum(h["ssi"] for h in hs), "| part-time student of 18", sum(h["part18"] for h in hs), "| both", sum(h["ssi"] and h["part18"] for h in hs))
show = lambda h: ", ".join([f"parent {p['age']}{' SSI' if p['ssi'] else ''} pension {p['pension']} pay {p['pay']}/{p['hours']}h pays {p['paid']}" for p in h["parents"]] + [f"child {c['age']} {c['school']} pay {c['pay']}/{c['hours']}h support {c['support']}" for c in h["kids"]]) + f" | count {h['count']} entries {h['entries']}"
for year in (2018, 2026):
    k = f"nj_wfnj {year}"
    law = [sum(H.law(h, year)) for h in hs]
    a = {t: [sum(m) for m in got[t][k]] for t in TREES}
    print(f"\n===== {year}")
    groups = {"all": hs, "parent on SSI": [h for h in hs if h["ssi"]], "part-time student of 18": [h for h in hs if h["part18"]], "no part-time student of 18": [h for h in hs if not h["part18"]]}
    for pop, member in groups.items():
        idx = [i for i, h in enumerate(hs) if any(h is x for x in member)]
        for x, y in (("main", "before"), ("before", "now"), ("main", "now")):
            c, worst, best, nearer, further = Counter(), 0, 0, 0, 0
            for i in idx:
                d = abs(a[y][i] - law[i]) - abs(a[x][i] - law[i])
                c["same" if abs(a[x][i] - a[y][i]) < 0.05 else "nearer" if d < -0.05 else "further" if d > 0.05 else "moved, same distance"] += 1
                worst, best = max(worst, d), max(best, -d)
                nearer, further = nearer + max(-d, 0), further + max(d, 0)
            print(f"  {pop} ({len(idx)}) {x} -> {y}: {dict(c)}; most nearer {best:,.0f}, most further {worst:,.0f}; sum nearer {nearer:,.0f}, sum further {further:,.0f}")
        print(f"  {pop}: at the lawful amount: " + ", ".join(f"{t} {sum(abs(a[t][i] - law[i]) < 0.05 for i in idx)}" for t in TREES) + "; mean distance: " + ", ".join(f"{t} {sum(abs(a[t][i] - law[i]) for i in idx) / len(idx):,.0f}" for t in TREES))
    for x, y in (("main", "before"), ("main", "now"), ("before", "now")):
        rows = sorted(((abs(a[y][i] - law[i]) - abs(a[x][i] - law[i]), i) for i in range(len(hs))), reverse=True)
        rows = [r for r in rows if r[0] > 0.05]
        print(f"  further {x} -> {y}: {len(rows)}")
        for d, i in rows[: 0 if y == "before" else 25]:
            print("    ", i, show(hs[i]), "|", ", ".join(f"{t} {a[t][i]:,.0f}" for t in TREES), "law", f"{law[i]:,.0f}")
    off = [i for i in range(len(hs)) if abs(a["now"][i] - law[i]) > 0.05]
    kinds = Counter(("entries" if hs[i]["entries"] else "no school entries", "count" if hs[i]["count"] else "no count", "SSI" if hs[i]["ssi"] else "no SSI", "part-time 18" if hs[i]["part18"] else "-") for i in off)
    print("  now off the lawful amount:", len(off), dict(kinds))
    for i in [i for i in off if hs[i]["count"] and hs[i]["entries"]][:20]:
        print("     off with count and entries:", i, show(hs[i]), "| now", [round(m, 2) for m in got["now"][k][i]], "law", H.law(hs[i], year))
print("SUMMARY: count done")
