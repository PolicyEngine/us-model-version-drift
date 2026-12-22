"""Ohio's change against plain main: ceilings, two years of the all-state sweep, and every variable for seven households."""
import json
import os
import subprocess
import sys

W = "/w/us-hub/fixes/pr-1221/11094/ws"
MAIN = "20a2bd7f49e1b1bd34532465a792040caa2ce311"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
OLD = f"{W}/tmp/main"
os.makedirs(OLD, exist_ok=True)
subprocess.run(f"git -C {W}/repo archive {MAIN} policyengine_us pyproject.toml | tar -x -C {OLD}", shell=True, check=True)
trees = {"main": OLD, "new": f"{W}/repo"}
runs = {
    name: subprocess.Popen(
        [sys.executable, "-B", "-W", "ignore", f"{W}/out/hub/measure_ohio.py", root, f"{W}/tmp/{name}.json"],
        env=dict(os.environ, PYTHONPATH=f"{CORE}{os.pathsep}{root}"),
    )
    for name, root in trees.items()
}
assert not any([run.wait() for run in runs.values()])
a, b = (json.load(open(f"{W}/tmp/{name}.json")) for name in ("main", "new"))
print("ceilings [ages 0, 3, 10]")
for label, data in (("main", a), ("new", b)):
    for cov, tier in (("has_esi", "insured"), ("None", "uninsured"), ("has_esi", "uninsured")):
        print(label, cov, tier, {s: [data["ceilings"].get(f"{cov}|{tier}|{s}|{g}") for g in (0, 3, 10)] for s in range(1, 13)})
for k in a["sweep"]:
    x, y = a["sweep"][k], b["sweep"][k]
    if "ERROR" in x + y:
        print(k, "main:", x[:200], "| new:", y[:200])
        continue
    moved = [(g, i, j) for g, i, j in zip(a["grid"], x, y) if i != j]
    print(k, "moved", len(moved), "of", len(x), "states", sorted({g[0] for g, *_ in moved}), "ages", sorted({int(g[1]) for g, *_ in moved}),
          "sources", sorted({g[2] for g, *_ in moved}), "levels", sorted({g[3] for g, *_ in moved}), "gained", sum(j == "1" for *_, j in moved))
print("fail in one only", set(a["errors"]) ^ set(b["errors"]), "in both", len(set(a["errors"]) & set(b["errors"])))
for name in a["households"]:
    print("--", name, a["order"][name])
    for v, x in a["households"][name].items():
        y = b["households"][name].get(v)
        if x != y:
            print("    ", v, x, "->", y)
