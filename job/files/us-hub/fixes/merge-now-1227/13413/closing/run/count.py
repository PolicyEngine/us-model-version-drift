"""On a GitHub runner: main, the change before the repair and the change now, against the lawful tax."""
import json, os, pathlib, subprocess, sys, time
from collections import Counter, defaultdict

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

print("\n##### named homes: gains deduction | tax before credits | tax, each main / before / now / by law")
off = 0
for name, (year, h) in H.EXAMPLES.items():
    lw = H.law(h, year)
    line = " | ".join(" / ".join(f"{got[t][name][i]:,.2f}" for t in TREES) + f" / {lw[i]:,.2f}" for i in (0, 2, 3))
    print(f"  {name} ({year}): {line}")

hs = H.homes()
young = [i for i, h in enumerate(hs) if not h["kind"].startswith("other")]
print("\n##### homes", len(hs), "| with minor or young couples", len(young))
for year in H.YEARS:
    y = str(year)
    print(f"\n===== {year}")
    others = [i for i in range(len(hs)) if i not in set(young)]
    for a, b in (("main", "before"), ("before", "now"), ("main", "now")):
        moved = [i for i in others if any(abs(got[a][y][v][i] - got[b][y][v][i]) > .02 for v in range(4))]
        print(f"  other homes {a} -> {b}: moved {len(moved)} of {len(others)}", Counter(hs[i]["kind"] for i in moved))
    law = {i: H.law(hs[i], year) for i in young}
    roles = got["now"][y + " roles"]
    agree = [abs(roles[3][n] - law[i][3]) < .06 for n, i in enumerate(young)]
    print(f"  hand law equals the model with every role entered: {sum(agree)} of {len(young)}; the others by kind", Counter(hs[i]["kind"] for n, i in enumerate(young) if not agree[n]).most_common(6))
    for what, v in (("tax", 3), ("tax before credits", 2), ("gains deduction", 0)):
        for a, b in (("main", "before"), ("before", "now"), ("main", "now")):
            c, worst, best, total = Counter(), 0, 0, 0
            for i in young:
                x, z, w = got[a][y][v][i], got[b][y][v][i], law[i][v]
                d = abs(z - w) - abs(x - w)
                c["same" if abs(x - z) < .03 else "nearer" if d < -.03 else "further" if d > .03 else "moved, same distance"] += 1
                worst, best, total = max(worst, d), max(best, -d), total - d
            print(f"  {what}, {a} -> {b}: {dict(c)}; most nearer {best:,.2f}, most further {worst:,.2f}, sum nearer {total:,.0f}")
        print(f"  {what}: at the lawful amount " + ", ".join(f"{t} {sum(abs(got[t][y][v][i] - law[i][v]) < .06 for i in young)}" for t in TREES))
    kinds = defaultdict(list)
    for i in young:
        kinds[hs[i]["kind"] + (", deductions" if hs[i]["off"] else "") + ("" if hs[i].get("same_age", True) else ", other age")].append(i)
    print("  by kind, tax: homes | lawful main, before, now | before against main: nearer, further | now against main: nearer, further | now against before: nearer, further")
    for k, idx in sorted(kinds.items()):
        near = lambda a, b, s: sum(s * (abs(got[a][y][3][i] - law[i][3]) - abs(got[b][y][3][i] - law[i][3])) > .03 for i in idx)
        print(f"    {k}: {len(idx)} | " + ", ".join(str(sum(abs(got[t][y][3][i] - law[i][3]) < .06 for i in idx)) for t in TREES)
              + f" | {near('main', 'before', 1)}, {near('main', 'before', -1)} | {near('main', 'now', 1)}, {near('main', 'now', -1)} | {near('before', 'now', 1)}, {near('before', 'now', -1)}")
    for a in ("main", "before"):
        rows = sorted(((abs(got["now"][y][3][i] - law[i][3]) - abs(got[a][y][3][i] - law[i][3]), i) for i in young), reverse=True)
        rows = [q for q in rows if q[0] > .03]
        print(f"  now further than {a}: {len(rows)}")
        for d, i in rows[:14]:
            h = hs[i]
            print("    ", i, h["kind"], h["status"], "AGI", h["agi"], [(p["role"][0], p["age"], p["wages"], p["gains"]) for p in h["people"]], "|", ", ".join(f"{t} {got[t][y][3][i]:,.2f}" for t in TREES), f"law {law[i][3]:,.2f}")
net = [abs(got["main"]["2024 net"][i] - got["now"]["2024 net"][i] - got["now"]["2024"][3][i] + got["main"]["2024"][3][i]) for i in range(len(hs))]
print("\nnet income moves only by the state tax, 2024: largest gap", max(net))
print("SUMMARY: count done")
