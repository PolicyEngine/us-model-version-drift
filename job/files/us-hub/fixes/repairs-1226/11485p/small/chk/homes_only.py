"""count.py, on a GitHub runner: my own homes on main, on the commit before and on the new one, one calculation at a time. Prints counts and at most 200 homes."""
import collections, json, os, pathlib, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T0 = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def tree(name, sha, patch=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(15)
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); ok = subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip() == word("tree.txt"); print("the tree is the commit's tree:", ok); assert ok
    return d
D = {"main": tree("main", word("main.txt")), "before": tree("before", word("base")), "now": tree("now", word("base"), F / "change.patch")}
import yaml
files = [str(F / "probe.yaml"), str(HERE / "extra.yaml")]; C = {}
for n in D: subprocess.run([sys.executable, "-B", HERE / "cases.py", D[n], CORE, T / f"c-{n}.json", *files], check=True, stdout=subprocess.DEVNULL); C[n] = json.load(open(T / f"c-{n}.json"))
for f in files:
    for c in yaml.safe_load(open(f)): print("HOME", c["name"], "| written", c["output"]["fl_tca"], "|", " | ".join(f"{n} {C[n][c['name']]}" for n in D))
print(f"SUMMARY: done after {time.time() - T0:.0f} s")
