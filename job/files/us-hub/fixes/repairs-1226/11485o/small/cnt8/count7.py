"""count7.py, on a GitHub runner: the households of probe.yaml on main, on the public commit and on the new one, one after another."""
import json, os, pathlib, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; T0 = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p); F_ = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F_ / n).read_text().split()[0]
def tree(name, sha, patch=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True); subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha], check=True); subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch: subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); assert subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip() == word("tree.txt")
    return d
D = {"main": tree("main", word("main.txt")), "before": tree("old", word("base")), "new": tree("new", word("base"), F_ / "change.patch")}; B = {}; json.dump([], open(T / "names.json", "w"))
for n in D: subprocess.run([sys.executable, "-B", HERE / "yamlcases.py", D[n], CORE, F_ / "probe.yaml", T / f"{n}.json", T / "names.json"], check=True, stdout=subprocess.DEVNULL); B[n] = json.load(open(T / f"{n}.json"))
import yaml; bad = 0
for c in yaml.safe_load(open(F_ / "probe.yaml")): w = [float(x) for x in c["output"]["fl_tca"]]; ok = B["new"][c["name"]] == w; bad += not ok; print("OK" if ok else "DIFFERENT", c["name"], "| by hand", w, "| main", B["main"][c["name"]], "| before", B["before"][c["name"]], "| new", B["new"][c["name"]])
print(f"SUMMARY: done after {time.time() - T0:.0f} s, different: {bad}")
