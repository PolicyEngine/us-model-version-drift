"""Ohio's change against plain main: health, food and phone benefits for three households."""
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
for name, root in trees.items():
    subprocess.run([sys.executable, "-B", "-W", "ignore", f"{W}/out/hub/measure_family.py", root, f"{W}/tmp/{name}.json"],
                   env=dict(os.environ, PYTHONPATH=f"{CORE}{os.pathsep}{root}"), check=True)
a, b = (json.load(open(f"{W}/tmp/{name}.json")) for name in ("main", "new"))
print("fail in one only", set(a["errors"]) ^ set(b["errors"]), "in both", a["errors"])
for name in a["households"]:
    print("--", name, a["order"][name])
    for v, x in a["households"][name].items():
        y = b["households"][name].get(v)
        if x != y:
            print("    ", v, x, "->", y)
