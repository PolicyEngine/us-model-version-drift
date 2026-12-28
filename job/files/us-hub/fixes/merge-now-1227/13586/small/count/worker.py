"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <this folder>. Yearly aid by program of every made-up home, alone in its set, behind a second household, and with the website's defaults entered."""
import json, sys, time
from collections import defaultdict

sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import numpy as np  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_us.system import system  # noqa: E402

start = time.time()
say = lambda *a: print(LABEL, *a, f"{time.time() - start:.0f} s", flush=True)
CALCULATED = lambda n: bool(getattr(system.variables[n], "formulas", None) or getattr(system.variables[n], "adds", None) or getattr(system.variables[n], "subtracts", None))
PROGRAMS = {"tanf": ["tanf"], "snap": ["snap"], "wic": ["wic"], "place": ["head_start", "early_head_start"], "meals": ["free_school_meals", "reduced_price_school_meals"], "energy": ["az_liheap"], "net": ["household_net_income"]}
GROUPS = ("people", "tax_units", "families", "spm_units", "marital_units", "households")
MARK = {"applicant": "az_tanf_child_only_applicant", "foster": "az_tanf_kinship_foster_child"}


def place(s, name, h, defaults=False):
    y = str(h["year"]); keys = []
    months = lambda v: {f"{y}-{m:02d}": v for m in range(1, 13)}
    def person(role, age, **more):
        k = f"{name}_{role}"; keys.append(k); s["people"][k] = {"age": {y: age}, **{v: {y: a} if not isinstance(a, dict) else a for v, a in more.items() if a}}
        if defaults:
            for v in ("employment_income", "social_security_retirement", "child_support_received", "pre_subsidy_rent"): s["people"][k].setdefault(v, {y: 0})
            s["people"][k].setdefault("is_full_time_college_student", {y: False}); s["people"][k].setdefault("own_children_in_household", {y: 0})
        return k
    adults = [person(f"adult{i}", a[0], employment_income=a[1], pension_income=a[2], social_security_retirement=a[3], is_full_time_college_student=bool(a[4]),
                     pre_subsidy_rent=0 if i else h["rent"]) for i, a in enumerate(h["adults"])]
    kids = [person(f"child{i}", k, child_support_received=0 if i else h["support"], **({MARK[h["mark"]]: months(True)} if h["mark"] else {})) for i, k in enumerate(h["kids"])]
    s["tax_units"][name] = {"members": keys}; s["marital_units"][name] = {"members": adults}
    for k in kids: s["marital_units"][k] = {"members": [k]}
    unit = {"members": keys}
    if h["power"]: unit["heating_type"] = {y: "ELECTRICITY"}
    if h["power"] or defaults: unit["pre_subsidy_electricity_expense"] = {y: h["power"]}
    if not h["snap"] or defaults: unit["takes_up_snap_if_eligible"] = {y: h["snap"]}
    if not h["tanf"] or defaults: unit["takes_up_tanf_if_eligible"] = {y: h["tanf"]}
    if defaults: unit["receives_tanf"] = months(False); unit["receives_snap"] = months(False)
    s["spm_units"][name] = unit; s["families"][name] = {"members": keys}
    s["households"][name] = {"members": keys, "state_code": {y: h["state"]}}


def entered(h):
    s = {g: {} for g in GROUPS}; place(s, "x", h)
    return frozenset(v for g in GROUPS for e in s[g].values() for v in e if v != "members" and CALCULATED(v))


OTHERS = {y: H.home(y, "", mark="applicant", adults=[(45, 25000, 0, 0, 0)], kids=[4], support=2388, snap=False) for y in (2025, 2026)}
PLAIN = {y: H.home(y, "", adults=[(30, 6000, 0, 0, 0)], kids=[4, 8]) for y in (2025, 2026)}


def run(rows, behind=False, defaults=False, net=False):
    out = [None] * len(rows); groups = defaultdict(list)
    for i, h in enumerate(rows): groups[h["year"], entered(h)].append(i)
    for (y, names), which in groups.items():
        s = {k: {} for k in GROUPS}
        for i in which:
            # A second household before each home: a niece with a withheld grant where homes with a mark stand, otherwise a plain Arizona family.
            if behind: place(s, f"n{i}", OTHERS[y] if MARK["applicant"] in names else PLAIN[y])
            place(s, f"h{i}", rows[i], defaults)
        sim = policyengine_us.Simulation(situation=s); order = {k: j for j, k in enumerate(s["spm_units"])}
        of = {p: order[n] for n, u in s["spm_units"].items() for p in u["members"]}; index = np.array([of[p] for p in s["people"]])
        total = {}
        for name, variables in PROGRAMS.items():
            if name == "net" and not net: continue
            t = np.zeros(len(order))
            for v in variables:
                a = np.asarray(sim.calculate(v, y), dtype=float)
                if system.variables[v].entity.key == "person": a = np.bincount(index, weights=a, minlength=len(order))
                t = t + a
            total[name] = t
        for i in which: out[i] = {k: round(float(v[order[f"h{i}"]]), 2) for k, v in total.items()}
    run.groups = len(groups); return out


result = {}; say("ready")
result["values"] = {f"{y} {k}": run([H.home(y, "", adults=[(30, 0, 0, 0, 0)], kids=[k])])[0] for y in (2025, 2026) for k in (2, 4)}
for name, rows in H.sets().items():
    result[name] = run(rows, net="other" in name); say(name, len(rows), "homes in", run.groups, "groups by the calculated variables that they enter")
    result[name + " | behind"] = run(rows, behind=True); say(name, "behind a second household")
    if "ordinary" in name or "small" in name: result[name + " | defaults"] = run(rows, defaults=True)
homes = [n[1] for n in H.named()]
result["named"], result["named | behind"], result["named | alone"] = run(homes), run(homes, behind=True), [run([h])[0] for h in homes]
json.dump(result, open(OUT, "w")); say("done")
