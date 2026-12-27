"""On a GitHub runner: the named homes one by one on main, without the inputs that main doesn't know. Prints main's amount next to the one by hand."""
import json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); D = pathlib.Path(os.environ["COUNTDIR"]); T = "/w/t-main"; base = (D / "base").read_text().split()[0]
subprocess.run(["git", "init", "-q", T], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
    time.sleep(20)
subprocess.run(["git", "-C", T, "checkout", "-q", "FETCH_HEAD"], check=True)
code = f'''import sys, json
sys.path[:0] = [{CORE!r}, {T!r}]
import numpy as np, policyengine_us
from policyengine_us import Simulation, CountryTaxBenefitSystem
assert policyengine_us.__file__.startswith({T + "/"!r})
known = set(CountryTaxBenefitSystem().variables) | {{"members"}}; good = bad = 0
for t in json.load(open({str(D / "trial.json")!r})):
    if t["main"] is None or t["var"] not in known: print("SKIPPED", t["case"]["name"]); continue
    i = {{g: {{n: {{k: v for k, v in e.items() if k in known}} for n, e in x.items()}} for g, x in t["case"]["input"].items()}}
    sim = Simulation(situation=i); got = {{m: round(float(np.asarray(sim.calculate(t["var"], m), float).sum()), 2) for m in t["main"]}}
    ok = all(abs(got[m] - t["main"][m]) <= .0101 for m in got); good += ok; bad += not ok; print("MAIN ok  " if ok else "MAIN LOOK", t["case"]["name"], "| main", got, "| by hand", t["main"], flush=True)
print("homes on main:", good, "as by hand,", bad, "not")'''
r = subprocess.run([sys.executable, "-I", "-B", "-c", code]); sys.exit(r.returncode)
