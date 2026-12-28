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

hs = H.homes()
year_sum = lambda rows, i: sum(m[i] for m in rows)
print("homes", len(hs), "| with a member on SSI", sum(any(h["ssi"]) for h in hs), "| parents left, all children on SSI",
      sum(1 for h in hs if any(p[0] == "child" for p in h["people"]) and all(h["ssi"][k] for k, p in enumerate(h["people"]) if p[0] == "child") and any(p[0] == "parent" and not h["ssi"][k] for k, p in enumerate(h["people"]))))
for year in (2015, 2016, 2026):
    print(f"\n===== {year}")
    for i, (name, h) in enumerate(H.EXAMPLES.items()):
        k = f"examples {year}"
        lw = H.law(h, year)
        print(f"  {name}: " + ", ".join(f"{t} {year_sum(got[t][k], i):,.2f}" for t in TREES) + f", by law {sum(lw):,} (January {lw[0]}, December {lw[11]}) | SNAP " + " / ".join(f"{got[t][k + ' snap'][i]:,.0f}" for t in TREES)
              + " | net income " + " / ".join(f"{got[t][k + ' household_net_income'][i]:,.0f}" for t in TREES))
    k = f"homes {year}"
    law = [sum(H.law(h, year)) for h in hs]
    for pop, idx in (("all", range(len(hs))), ("with SSI", [i for i, h in enumerate(hs) if any(h["ssi"])]), ("without SSI", [i for i, h in enumerate(hs) if not any(h["ssi"])])):
        idx = list(idx)
        for a, b in (("main", "before"), ("before", "now"), ("main", "now")):
            c, up, down, worst, best = Counter(), 0, 0, 0, 0
            for i in idx:
                x, z, w = year_sum(got[a][k], i), year_sum(got[b][k], i), law[i]
                d = abs(z - w) - abs(x - w)
                kind = "same" if abs(x - z) < 0.05 else "nearer" if d < -0.05 else "further" if d > 0.05 else "moved, same distance"
                c[kind] += 1
                worst, best = max(worst, d), max(best, -d)
            print(f"  {pop} ({len(idx)}) {a} -> {b}: {dict(c)}; most nearer {best:,.0f}, most further {worst:,.0f}")
        print(f"  {pop}: at the lawful amount: " + ", ".join(f"{t} {sum(abs(year_sum(got[t][k], i) - law[i]) < 0.05 for i in idx)}" for t in TREES)
              + "; mean distance: " + ", ".join(f"{t} {sum(abs(year_sum(got[t][k], i) - law[i]) for i in idx) / len(idx):,.0f}" for t in TREES))
    for a, b in (("main", "now"), ("before", "now")):
        rows = [(abs(year_sum(got[b][k], i) - law[i]) - abs(year_sum(got[a][k], i) - law[i]), i) for i in range(len(hs))]
        rows = sorted((r for r in rows if r[0] > 0.05), reverse=True)
        print(f"  further {a} -> {b}: {len(rows)}; with a grown child at home {sum(any(p[0] == 'grown' for p in hs[i]['people']) for _, i in rows)}")
        for d, i in rows[:12]:
            h = hs[i]
            print("    ", i, [f"{p[0]} {p[1]}" for p in h["people"]], "wages", [w for w in h["wages"] if w], "survivor", h["survivor"], "ssi", h["ssi"], "subsidized months", h["months"],
                  "|", ", ".join(f"{t} {year_sum(got[t][k], i):,.0f}" for t in TREES), "law", law[i])
    off = [i for i in range(len(hs)) if abs(year_sum(got["now"][k], i) - law[i]) > 0.05]
    nog = [i for i in off if not any(p[0] == "grown" for p in hs[i]["people"])]
    print(f"  now off the lawful amount: {len(off)}, without a grown child at home: {len(nog)}")
    for i in nog[:12]:
        h = hs[i]
        print("    ", i, [f"{p[0]} {p[1]}" for p in h["people"]], "wages", h["wages"], "survivor", h["survivor"], "ssi", h["ssi"], "subsidized months", h["months"], "| now", [round(m[i], 2) for m in got["now"][k]], "law", H.law(h, year))
    print("  tanf equals the sum of the months:", all(max(abs(got[t][k + " tanf"][i] - year_sum(got[t][k], i)) for i in range(len(hs))) < 1 for t in TREES))
print("SUMMARY: count done")
