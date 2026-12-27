"""On a GitHub runner: main and the change side by side. Runs the hand-worked homes and a seeded draw on each, then compares."""
import json, os, pathlib, random, shutil, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
D = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/both"); W.mkdir(parents=True, exist_ok=True)
R = random.Random(13343)
def cents(a, b): return round(R.uniform(a, b), 2)
pens, steps = [], []
for i in range(2400):
    yr = R.choice([2016, 2019, 2023, 2026]); ppl = []
    for j in range(R.choice([1, 1, 2])):
        fed = R.choice([0, 9000, 16000, cents(100, 32000), cents(15990, 16010)]); pub = R.choice([fed, fed, fed + 5000, max(0, fed - 1000)])
        e = R.choice([None, None, None, 0, fed, round(fed * R.random(), 2), fed + 500, 16000, 15999.99, 16000.01])
        ppl.append(dict(age=R.choice([45, 58, 60, 61, 61, 62, 62, 63, 70]), w=R.random() < .6, fed=fed, pub=pub, ss=R.choice([0, 0, cents(1, 20000)]), rr=R.choice([0, 0, 0, cents(1, 9000)]), e=e))
    pens.append(dict(yr=yr, ppl=ppl))
for i in range(2400):
    steps.append(dict(yr=R.choice([2019, 2022, 2023, 2026]), rel=R.choice(["married", "married", "married", "partner"]), file=R.choice(["separate", "separate", "separate", "joint"]), flag=R.random() < .8,
        claim=R.choice(["s", "s", "p", "g"]), ids=R.choice(["p", "p", "px", "xp", "s", "sp", "x", "none"]), age=R.choice([0, 1, 9, 17, 18, 19, 20, 23, 24]), stu=R.random() < .5))
(W / "draw.json").write_text(json.dumps([pens, steps]))
CHILD = r'''
import json, sys, pathlib
core, tree, out, new = sys.argv[1:5]; sys.path[:0] = [core, tree]
import numpy as np
from policyengine_us import Simulation
pens, steps = json.loads(pathlib.Path("/w/both/draw.json").read_text()); res = {"d": {}, "x": {}}
def sit(homes, yr):
    s = {k: {} for k in ("people", "marital_units", "families", "spm_units", "tax_units", "households")}
    for h, (people, mar, units) in homes.items():
        ns = [f"{h}_{n}" for n in people]
        for n, p in people.items(): s["people"][f"{h}_{n}"] = {k: {str(yr): v} for k, v in p.items()}
        for k, m in enumerate(mar): s["marital_units"][f"{h}_m{k}"] = {"members": [f"{h}_{n}" for n in m]}
        for k, (m, f) in units.items(): s["tax_units"][f"{h}_{k}"] = {"members": [f"{h}_{n}" for n in m], **{a: {str(yr): b} for a, b in f.items()}}
        s["families"][h] = {"members": ns}; s["spm_units"][h] = {"members": ns}; s["households"][h] = {"members": ns, "state_name": {str(yr): "IN"}}
    return s
for yr in (2016, 2019, 2023, 2026):
    H = {}
    for i, q in enumerate(pens):
        if q["yr"] != yr: continue
        P = {}
        for j, p in enumerate(q["ppl"]):
            P[str(j)] = dict(age=p["age"], is_surviving_spouse=p["w"], taxable_federal_pension_income=p["fed"], taxable_public_pension_income=p["pub"], social_security_retirement=p["ss"], railroad_benefits=p["rr"], tax_unit_role_input="HEAD" if j == 0 else "SPOUSE")
            if new == "1" and p["e"] is not None: P[str(j)]["in_civil_service_survivor_annuity"] = p["e"]
        H[f"h{i}"] = (P, [list(P)], {"t": (list(P), {})})
    sim = Simulation(situation=sit(H, yr)); v = sim.calculate("in_civil_service_annuity_deduction", yr)
    for k, a in zip(H, v): res["d"][k[1:]] = float(a)
for yr in (2019, 2022, 2023, 2026):
    H = {}
    for i, q in enumerate(steps):
        if q["yr"] != yr: continue
        ids = {"p": (2, 0), "px": (2, 9), "xp": (9, 2), "s": (1, 0), "sp": (2, 1), "x": (9, 0), "none": (0, 0)}[q["ids"]]
        b = 10 * i
        ids = tuple(0 if z == 0 else b + z for z in ids)
        P = {"s": dict(person_id=b + 1, age=45, tax_unit_role_input="HEAD"), "p": dict(person_id=b + 2, age=44, tax_unit_role_input="HEAD", parent_1_id=b + 4), "g": dict(person_id=b + 4, age=70, tax_unit_role_input="HEAD"),
             "c": dict(person_id=b + 3, age=q["age"], is_full_time_student=q["stu"], tax_unit_role_input="DEPENDENT")}
        if ids[0]: P["c"]["parent_1_id"] = ids[0]
        if ids[1]: P["c"]["parent_2_id"] = ids[1]
        mar = [["s", "p"], ["g"], ["c"]] if q["rel"] == "married" else [["s"], ["p"], ["g"], ["c"]]
        c = lambda u: ["c"] if q["claim"] == u else []
        if q["rel"] == "married" and q["file"] == "joint":
            P["p"]["tax_unit_role_input"] = "SPOUSE"; kid = ["c"] if q["claim"] in "sp" else []
            U = {"a": (["s", "p"] + kid, dict(filing_status="JOINT"))}
        else:
            f = dict(filing_status="SEPARATE", **({"cohabitating_spouses": True} if q["flag"] else {})) if q["rel"] == "married" else {}
            U = {"a": (["s"] + c("s"), f), "b": (["p"] + c("p"), f)}
        U["g"] = (["g"] + c("g"), {})
        H[f"h{i}"] = (P, mar, U)
    sim = Simulation(situation=sit(H, yr)); v = sim.calculate("in_additional_exemptions", yr, map_to="household")
    for k, a in zip(H, v): res["x"][k[1:]] = float(a)
pathlib.Path(out).write_text(json.dumps(res))
'''
(W / "child.py").write_text(CHILD)
got = {}
for name, commit, probe in (("main", os.environ["MAINC"], D / "main" / "probe.yaml"), ("now", os.environ["CHANGE"], D / "probe.yaml")):
    T = f"/w/tree-{name}"; subprocess.run(["git", "init", "-q", T], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", T, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode: break
        time.sleep(20)
    subprocess.run(["git", "-C", T, "checkout", "-q", "FETCH_HEAD"], check=True)
    print("=====", name, subprocess.run(["git", "-C", T, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    shutil.copy(probe, f"{T}/policyengine_us/tests/policy/probe.yaml")
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {T!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({T!r}, 'policyengine_us/tests/policy/probe.yaml')], {{'verbose': False}}))"""
    print("hand-worked homes rc", subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode, flush=True)
    r = subprocess.run([sys.executable, "-I", "-B", str(W / "child.py"), CORE, T, str(W / f"{name}.json"), "1" if name == "now" else "0"], capture_output=True, text=True)
    print("draw rc", r.returncode, r.stderr[-1500:] if r.returncode else "", flush=True)
    got[name] = json.loads((W / f"{name}.json").read_text()) if not r.returncode else None
if None in got.values(): sys.exit(1)
near = lambda a, b: abs(a - b) <= .02
def ded(p, entry):
    q = min(p["fed"], p["pub"])
    if p["age"] < 62: q = 0 if not p["w"] else (q if entry is None else min(entry, q))
    return max(0, min(q, 16000) - p["ss"] - p["rr"])
T = dict(homes=0, no_entry=0, no_entry_moved=0, entry=0, entry_as_law=0, entry_moved=0, main_right_now_wrong=0); L = []
for i, h in enumerate(pens):
    m, n = got["main"]["d"][str(i)], got["now"]["d"][str(i)]; T["homes"] += 1
    law = sum(ded(p, p["e"]) for p in h["ppl"]); any_e = any(p["e"] is not None for p in h["ppl"])
    if any_e:
        T["entry"] += 1; T["entry_as_law"] += near(n, law); T["entry_moved"] += not near(m, n)
        if near(m, law) and not near(n, law): T["main_right_now_wrong"] += 1
        if not near(n, law): L.append((i, h, m, n, law))
    else:
        T["no_entry"] += 1; T["no_entry_moved"] += not near(m, n)
        if not near(n, law) or not near(m, n): L.append((i, h, m, n, law))
print("PENSION", T, "losers", len(L), L[:20])
T = dict(homes=0, same=0, main_right=0, now_right=0, right_only_now=0, main_right_now_wrong=0, further=0, both_wrong=0); L, B, K = [], {}, {}
for i, h in enumerate(steps):
    m, n = got["main"]["x"][str(i)], got["now"]["x"][str(i)]; T["homes"] += 1
    joint = h["rel"] == "married" and h["file"] == "joint"
    par = {"p": "p", "px": "p", "xp": "p", "s": "s", "sp": "sp", "x": "", "none": "?"}[h["ids"]]
    if par == "?": rel = True  # nothing entered: both sides presume a child of the filer
    elif h["claim"] == "g": rel = False
    else: rel = bool(par) if h["rel"] == "married" else h["claim"] in par
    amt = 3000 if h["age"] < 1 and h["yr"] >= 2023 else 1500
    law = amt if rel and h["age"] <= (23 if h["stu"] else 18) else 0
    a, b = near(m, law), near(n, law)
    T["same"] += near(m, n); T["main_right"] += a; T["now_right"] += b; T["right_only_now"] += b and not a; T["main_right_now_wrong"] += a and not b; T["both_wrong"] += not a and not b
    T["further"] += abs(n - law) > abs(m - law) + .02
    if not near(m, n): key = f"{h['rel']}/{h['file']}/box {h['flag']}/claimed by {h['claim']}/names {h['ids']}"; K[key] = K.get(key, 0) + 1
    if not b: key = f"{h['rel']}/{'joint' if joint else 'separate' if h['rel']=='married' else ''}/box {h['flag']}/claimed by {h['claim']}/names {h['ids']} main {m} now {n} law {law}"; B[key] = B.get(key, 0) + 1
print("STEP", T); print("moved:", json.dumps(K, indent=1)); print("still wrong now:", json.dumps(dict(sorted(B.items())[:60]), indent=1))
