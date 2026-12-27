"""On a GitHub runner: draw families, work out main and the new commit, print counts and at most 60 losers."""
import collections, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"]); SEED = int(os.environ["COUNTSEED"]); HERE = str(pathlib.Path(__file__).resolve().parent)
word = lambda name: (F / name).read_text().split()[0]
MAIN = word("main.txt")


def tree(path, patched):
    git = lambda *a: subprocess.run(["git", "-C", path, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", path], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patched:
        git("apply", "--index", str(F / "count.patch"))
        assert git("write-tree") == word("counttree.txt")
    return path


CALC = """
import json, sys
sys.path[:0] = [CORE, TREE, HERE]
import draw_nh
from policyengine_us import Simulation
homes = draw_nh.draw(SEED); out = []
for start in range(0, len(homes), 1600):
    out += [float(x) for x in Simulation(situation=draw_nh.situation(homes[start:start + 1600])).calculate("nh_child_care_subsidies", 2026)]
assert len(out) == len(homes)
json.dump(out, open(OUT, "w"))
"""
got = {}
for name in ("main", "head"):
    t = tree(f"/w/t-{name}", name == "head"); out = f"/w/tmp/{name}-own.json"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"CORE, TREE, HERE, SEED, OUT = {CORE!r}, {t!r}, {HERE!r}, {SEED}, {out!r}\n" + CALC], capture_output=True, text=True)
    print(name, r.stderr[-2500:] if r.returncode else "done", flush=True); assert not r.returncode
    got[name] = json.load(open(out))
sys.path.insert(0, HERE)
import draw_nh  # noqa: E402
homes = draw_nh.draw(SEED); c = collections.defaultdict(collections.Counter); worst = collections.defaultdict(float); lose = collections.defaultdict(list)
for h, m, n in zip(homes, got["main"], got["head"]):
    k, l = h["kind"], h["law"]; a, b = abs(m - l) <= 0.03, abs(n - l) <= 0.03
    c[k]["both" if a and b else "only now" if b else "only main" if a else "neither"] += 1
    f = abs(n - l) - abs(m - l)
    if f > 0.03: c[k]["further"] += 1; worst[k] = max(worst[k], f); lose[k].append((f, m, n, l, h))
    if f < -0.03: c[k]["closer"] += 1
print(f"main {MAIN} new {word('counthead.txt')} core {CORE.split('core-')[-1].split('/')[0]} seed {SEED} families {len(homes)}")
print("kind | n | both | only now | only main | neither | further | closer | most further")
for k in sorted(c):
    print(k, "|", sum(c[k][x] for x in ("both", "only now", "only main", "neither")), *[f"| {c[k][x]}" for x in ("both", "only now", "only main", "neither", "further", "closer")], f"| {worst[k]:.2f}")
for k in sorted(lose):
    for f, m, n, l, h in sorted(lose[k], key=lambda x: -x[0])[:8]:
        print(k[0], f"| {f:.2f} | main {m:.2f} | now {n:.2f} | law {l:.2f} | mother {h['mother']} {h['w']:.2f} {h['hours']}h | dep {h['dep']} ss {h['ss']:.2f} | {h['kids']}")
print("SUMMARY: count done")
