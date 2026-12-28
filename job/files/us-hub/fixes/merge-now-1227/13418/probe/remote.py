"""On a GitHub runner: the Chicago transit benefit of made-up Illinois homes at two commits, beside the amount the statute gives."""
import json, os, pathlib, subprocess, sys, time

BASE, HEAD = "4a9de59244b371f50fd1eb147ad3602e6ba710fe", "0cf3c944c2100d764e37ec4ea29fe67d303b8f06"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
CHILD = r'''
import json, random, sys
Y = "2026"
LIMIT = {1: 33562, 2: 44533, 3: 55500}
rng = random.Random(1341826)
homes = []

def P(age, wages=0, pension=0, ss=0, role="HEAD", tax=0, spm=0, couple=None, own=True, qar=False, **more):
    # own: belongs to the claimant couple; qar: supported by the claimant and files no claim
    return dict(age=age, wages=wages, pension=pension, ss=ss, role=role, tax=tax, spm=spm, couple=couple, qar=qar, more=more)

def home(kind, claimants, people):
    """claimants: indexes of the claimant and spouse, whose household the law looks at."""
    homes.append((kind, claimants, people))

D = dict(is_disabled=True, is_permanently_and_totally_disabled=True)
# Fixed homes
home("F1 parent 67, pension 16,000, SS 22,000; child 12 with SS 8,000", [0], [P(67, 0, 16000, 22000), P(12, ss=8000, role="DEPENDENT", qar=True)])
home("F2 the same with the resident entry for the child", [0], [P(67, 0, 16000, 22000), P(12, ss=8000, role="DEPENDENT", qar=True, is_il_bap_qualified_additional_resident=True)])
home("F3 disabled worker 45 with SS 24,000, spouse with wages 22,000, two children with SS 6,000 each", [0, 1], [P(45, ss=24000, couple=0, **D), P(44, 22000, role="SPOUSE", couple=0), P(10, ss=6000, role="DEPENDENT", qar=True), P(8, ss=6000, role="DEPENDENT", qar=True)])
home("F4 parent 70, pension 15,000, SS 24,000; daughter 40 with wages 45,000 and her child 9", [0], [P(70, 0, 15000, 24000), P(40, 45000, tax=1), P(9, role="DEPENDENT", tax=1)])
home("F5 parent 70, pension 8,000, SS 22,000; the same daughter and child", [0], [P(70, 0, 8000, 22000), P(40, 45000, tax=1), P(9, role="DEPENDENT", tax=1)])
home("F6 couple 70 and 68, pension 12,000, SS 36,000; the same daughter and child", [0, 1], [P(70, 0, 12000, 24000, couple=0), P(68, 0, 0, 12000, role="SPOUSE", couple=0), P(40, 45000, tax=1), P(9, role="DEPENDENT", tax=1)])
home("F7 claimant 70 with wages 40,000; another family of three in its own SPM unit", [0], [P(70, 40000), P(35, 30000, tax=1, spm=1), P(9, role="DEPENDENT", tax=1, spm=1), P(7, role="DEPENDENT", tax=1, spm=1)])
home("F8 parent 70, pension 13,000, SS 20,000; disabled dependent 30 with SS 12,000", [0], [P(70, 0, 13000, 20000), P(30, ss=12000, role="DEPENDENT", **D)])
home("F9 claimant 70 alone, pension 14,000, SS 24,000", [0], [P(70, 0, 14000, 24000)])
home("F10 claimant 70 alone, SS 24,000", [0], [P(70, 0, 0, 24000)])
home("F11 claimant 70 with wages 30,000; minor 17 with wages 16,000 on a return of their own in another SPM unit", [0], [P(70, 30000), P(17, 16000, tax=1, spm=1, qar=True)])
home("F12 parent 70, wages 42,000; dependent 17 with wages 4,000; independent adult 28 with wages 18,000", [0], [P(70, 42000), P(17, 4000, role="DEPENDENT", qar=True), P(28, 18000, tax=1)])
home("F13 couple 70 and 68 on one return, pension 14,000, SS 24,000 and 12,000", [0, 1], [P(70, 0, 14000, 24000, couple=0), P(68, ss=12000, role="SPOUSE", couple=0)])
home("F14 claimant 70 with wages 38,000; supported adult 30 with wages 6,000, no entry", [0], [P(70, 38000), P(30, 6000, tax=1, qar=True)])

def ss(): return max(6000, min(48000, round(rng.gauss(24000, 8000))))
def other(): return 0 if rng.random() < .35 else round(rng.expovariate(1 / 16000))
N = 250
for _ in range(N):
    home("R1 senior alone, Social Security", [0], [P(rng.randint(66, 85), 0, other(), ss())])
for _ in range(N):
    home("R2 couple on one return, Social Security", [0, 1], [P(rng.randint(66, 85), 0, other(), ss(), couple=0), P(rng.randint(66, 80), 0, other(), ss() // 2, role="SPOUSE", couple=0)])
for _ in range(N):
    home("R3 senior and an adult child who files alone", [0], [P(rng.randint(66, 85), 0, other(), ss()), P(rng.randint(24, 50), round(rng.uniform(8000, 60000)), tax=1)])
for _ in range(N):
    home("R4 senior, adult child who files alone, and their child", [0], [P(rng.randint(66, 85), 0, other(), ss()), P(rng.randint(28, 50), round(rng.uniform(8000, 60000)), tax=1), P(rng.randint(1, 17), role="DEPENDENT", tax=1)])
for _ in range(N):
    home("R5 senior couple, adult child who files alone, and their child", [0, 1], [P(rng.randint(66, 85), 0, other(), ss(), couple=0), P(rng.randint(66, 80), 0, 0, ss() // 2, role="SPOUSE", couple=0), P(rng.randint(28, 50), round(rng.uniform(8000, 60000)), tax=1), P(rng.randint(1, 17), role="DEPENDENT", tax=1)])
for _ in range(N):
    home("R6 senior with a supported minor who has Social Security", [0], [P(rng.randint(66, 80), 0, other(), ss()), P(rng.randint(3, 17), ss=round(rng.uniform(2000, 11000)), role="DEPENDENT", qar=True)])
for _ in range(N):
    home("R7 disabled worker, working spouse and two supported minors with Social Security", [0, 1], [P(rng.randint(35, 64), ss=round(rng.uniform(12000, 32000)), couple=0, **D), P(rng.randint(35, 64), round(rng.uniform(10000, 45000)), role="SPOUSE", couple=0), *[P(rng.randint(3, 17), ss=round(rng.uniform(1500, 7000)), role="DEPENDENT", qar=True) for _ in range(2)]])
for _ in range(N):
    home("R8 senior with a supported minor without Social Security", [0], [P(rng.randint(66, 80), 0, other(), ss()), P(rng.randint(3, 17), role="DEPENDENT", qar=True)])

sit = {k: {} for k in ("people", "households", "families", "tax_units", "marital_units", "spm_units")}
for h, (kind, claimants, people) in enumerate(homes):
    ids = [f"h{h}p{i}" for i in range(len(people))]
    for i, p in enumerate(people):
        d = dict(age=p["age"], employment_income=p["wages"], taxable_private_pension_income=p["pension"], social_security=p["ss"], tax_unit_role_input=p["role"], **p["more"])
        sit["people"][ids[i]] = {k: {Y: v} for k, v in d.items()}
        sit["tax_units"].setdefault(f"h{h}t{p['tax']}", {"members": []})["members"].append(ids[i])
        sit["spm_units"].setdefault(f"h{h}s{p['spm']}", {"members": []})["members"].append(ids[i])
        sit["families"].setdefault(f"h{h}f{p['spm']}", {"members": []})["members"].append(ids[i])
        sit["marital_units"].setdefault(f"h{h}c{p['couple']}" if p["couple"] is not None else f"h{h}m{i}", {"members": []})["members"].append(ids[i])
    sit["households"][f"h{h}"] = {"members": ids, "state_code": {Y: "IL"}}

from policyengine_us import Simulation
sim = Simulation(situation=sit)
fare = sim.calculate("il_cta_benefit", Y)
ok = sim.calculate("il_bap_eligible", Y)
agi = sim.calculate("adjusted_gross_income_person", Y)
fare, ok, agi = (list(map(float, getattr(x, "values", x))) for x in (fare, ok, agi))
rows, at = [], 0
for kind, claimants, people in homes:
    n = len(people)
    income = sum(people[i]["wages"] + people[i]["pension"] + people[i]["ss"] for i in claimants)
    size = min(3, len(claimants) + sum(p["qar"] for p in people))
    law, got = [], []
    for i in claimants:
        p = people[i]
        if p["age"] >= 65 or p["more"].get("is_permanently_and_totally_disabled"):
            law.append(900 if income < LIMIT[size] else 480)
            got.append(round(fare[at + i], 2))
    rows.append([kind, income, size, law, got, [round(x) for x in agi[at:at + n]]])
    at += n
json.dump(rows, open(sys.argv[1], "w"))
'''
res = {}
for name, sha in (("base", BASE), ("head", HEAD)):
    tree = f"/w/probe-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for _ in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    print(name, git("rev-parse", "HEAD"), flush=True)
    pathlib.Path(f"/w/child.py").write_text(CHILD)
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}]\nsys.argv = ['child.py', '/w/{name}.json']\nimport policyengine_us\nprint('package from', policyengine_us.__file__)\nrunpy.run_path('/w/child.py', run_name='__main__')"], capture_output=True, text=True)
    print(done.stdout[-600:], done.stderr[-2500:] if done.returncode else "", flush=True)
    if done.returncode:
        sys.exit(1)
    res[name] = json.load(open(f"/w/{name}.json"))
from importlib.metadata import version
import re
print("policyengine-us", re.search(r'version = "([^"]+)"', open("/w/probe-head/pyproject.toml").read()).group(1), "core folder", CORE)
table = {}
for a, b in zip(res["base"], res["head"]):
    kind, income, size, law, old, _ = a
    new = b[4]
    if kind[0] == "F":
        print("FIXED", kind, "| income by law", income, "size", size, "| base", old, "change", new, "law", law, "| AGI", a[5])
        continue
    t = table.setdefault(kind, dict(homes=0, moved=0, nearer=0, further=0, same=0, wrong_both=0, near_usd=0, far_usd=0, examples=[]))
    da, db = (sum(abs(x - y) for x, y in zip(v, law)) for v in (old, new))
    t["homes"] += 1
    t["moved"] += old != new
    t["nearer"] += db < da
    t["further"] += db > da
    t["wrong_both"] += da > 0 and db > 0
    t["near_usd"] += max(0, da - db)
    t["far_usd"] += max(0, db - da)
    if db > da and len(t["examples"]) < 3:
        t["examples"].append(dict(income=income, size=size, law=law, base=old, change=new, agi=a[5]))
for kind, t in table.items():
    print("RANDOM", kind, {k: v for k, v in t.items() if k != "examples"})
    for e in t["examples"]:
        print("   further:", e)
print("SUMMARY done")
