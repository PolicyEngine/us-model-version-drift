"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <folder with homes.py>. Homes that enter a calculated variable stand in a simulation of their own."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H
import policyengine_us
from policyengine_us.system import system
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
start = time.time(); KNOWN = system.variables; NC = "is_tanf_work_requirement_noncompliant"
result, clock = {}, {}
print(LABEL, "has the new entry:", NC in KNOWN, flush=True)
DEFAULTS = {"is_complying_with_tanf_work_requirements": False, NC: False, "own_children_in_household": 0, "parent_1_id": 0, "parent_2_id": 0, "is_pregnant": False, "is_in_secondary_school": False,
            "is_snap_work_registration_noncompliant": False, "is_disabled": False, "is_incapable_of_self_care": False}
DEFAULTS = {k: v for k, v in DEFAULTS.items() if k == NC or not (KNOWN[k].formulas or getattr(KNOWN[k], "adds", None))}
q = lambda role, age, ret, **k: H.person(role, age, ret, **k)
NEIGHBORS = [{"state": "AR", "aid": True, "people": [q("parent", 41, 0, nc=True), q("child", 16, 0)]},
             {"state": "TX", "aid": False, "people": [q("parent", 39, 0, own_children_in_household=2), q("child", 15, 0), q("child", 9, 0)]},
             {"state": "OH", "aid": True, "people": [q("parent", 50, 0, is_complying_with_tanf_work_requirements=True), q("child", 17, 0), q("student", 20, 1, student=True)], "spm": {"receives_tanf": True}},
             {"state": "WI", "aid": True, "people": [q("parent", 36, 0, student=True), q("child", 14, 0, is_in_secondary_school=True)]},
             {"state": "AR", "aid": True, "people": [q("adult", 30, 0)]}]


def situation(homes, year, beside, defaults=False, extra=None, text=False):
    """beside: another household stands before each home. extra: entries of the SPM unit that every home makes."""
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    def put(name, h):
        everybody, returns, couple = [], {}, []
        for i, p in enumerate(h["people"]):
            key = f"{name}_{i}"; row = {"age": p["age"], "employment_income": p["wages"], "weekly_hours_worked_before_lsr": p["hours"], "is_full_time_college_student": p["student"]}
            if defaults: row.update(DEFAULTS)
            if p["nc"] or defaults: row[NC] = p["nc"]
            row.update(p["more"]); row = {k: {year: v} for k, v in row.items() if k in KNOWN}
            s["people"][key] = row; everybody.append(key); returns.setdefault(p["ret"], []).append(key)
            if p["role"] == "parent" and p["ret"] == 0: couple.append(key)
        for n, m in returns.items(): s["tax_units"][f"{name}_t{n}"] = {"members": m}
        s["families"][name] = {"members": everybody}; s["households"][name] = {"members": everybody, "state_code": {year: h["state"]}}
        unit = {"members": everybody, "takes_up_tanf_if_eligible": {year: h["aid"]}}
        for k, v in h.get("spm", {}).items(): unit[k] = {year: v}
        if "grant" in h: unit["tanf"] = {year: h["grant"]}
        elif extra == "grant": unit["tanf"] = {year: 0}
        s["spm_units"][name] = unit
        if len(couple) == 2: s["marital_units"][name + "_m"] = {"members": couple}
        for key in everybody:
            if len(couple) != 2 or key not in couple: s["marital_units"][key + "_m"] = {"members": [key]}
    for i, h in enumerate(homes):
        if beside: put(f"n{i}", NEIGHBORS[i % len(NEIGHBORS)])
        put(f"h{i}", h)
    return json.loads(json.dumps(s)) if text else s     # text: the year as text, as the website sends it


def run(homes, year, beside=False, defaults=False, extra=None, more=(), text=False):
    sim = policyengine_us.Simulation(situation=situation(homes, year, beside, defaults, extra, text)); out = {}
    for name in ("snap", "tanf", *more):
        try: v = sim.calculate(name, year)
        except Exception as e:
            out[name] = f"STOP {type(e).__name__}: {str(e)[:300]}"; print(LABEL, name, out[name], flush=True); continue
        v = [round(float(x), 4) for x in v]
        if KNOWN[name].entity.key == "spm_unit": v = v[1::2] if beside else v; assert len(v) == len(homes), (name, len(v))
        out[name] = v
    return out


def group(name, homes, year, **k):
    t = time.time(); result[f"{year} {name}"] = run(homes, year, **k); result[f"{year} {name} | beside"] = run(homes, year, beside=True, **k)
    print(LABEL, year, name, len(homes), f"{time.time() - t:.0f} s", flush=True)


if sys.argv[6:] == ["clock"]:   # the time of one large calculation, alone on the machine
    big = H.ordinary(2026, 3000, 7); t = time.time(); s = situation(big, 2026, False); sim = policyengine_us.Simulation(situation=s); clock["build"] = time.time() - t
    t = time.time(); sim.calculate("snap", 2026); clock["snap"] = time.time() - t; clock["people"] = len(s["people"])
    json.dump(clock, open(OUT, "w")); print(LABEL, "clock", clock, flush=True); sys.exit(0)
for y in (2025, 2026):
    o = H.ordinary(y, 700, 13285)
    group("ordinary", o, y); group("defaults", o[:200], y, defaults=True); group("ids", H.with_ids(o[:250]), y)
    group("named", H.named(y), y); group("grant entered", H.tanf_entered(y), y, extra="grant"); group("aunts", H.aunts(y), y); group("aunts, year as text", H.aunts(y), y, text=True); group("fresh", H.ordinary(y, 500, "fresh"), y); group("fresh, year as text", H.ordinary(y, 500, "fresh")[:100], y, text=True); group("check", H.ordinary(y, 400, "check of 28 December"), y)
    result[f"{y} named | alone"] = {"snap": [run([h], y)["snap"][0] for h in H.named(y)]}
# Every state once, with and without a grandmother on SSI; Medicaid too (its work rule starts in 2026 in Nebraska, Montana and Iowa, and everywhere in 2027).
ALL = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
states = [{"id": f"{s}{' grandmother' if g else ''}", "state": s, "aid": True, "people": [q("parent", 43, 0), q("child", 15, 0)] + ([q("grandmother", 72, 1)] if g else [])} for g in (0, 1) for s in ALL]
for y in (2026, 2027): result[f"{y} states"] = run(states, y, more=("is_medicaid_eligible", "medicaid", "ssi"))
for s in ("NE", "CA", "IA", "NY"):   # one home alone, so that every formula runs in its own state
    result[f"2026 alone {s}"] = run([h for h in states if h["state"] == s], 2026, more=("is_medicaid_eligible", "medicaid"))
print(LABEL, "states done", f"{time.time() - start:.0f} s", flush=True)
# Charts over the first person's wages against single results.
def chart(h, year, points=(0, 1200, 2400)):
    s = situation([h], year, False, text=True); s["axes"] = [[{"name": "employment_income", "period": year, "count": 3, "min": points[0], "max": points[-1]}]]
    a = [round(float(x), 2) for x in policyengine_us.Simulation(situation=s).calculate("snap", year)]; b = []
    for w in points:
        g = dict(h, people=[dict(p) for p in h["people"]]); g["people"][0]["wages"] = w; b.append(round(run([g], year)["snap"][0], 2))
    return [a, b]
for y in (2025, 2026): result[f"{y} charts"] = {h["id"]: chart(h, y) for h in H.aunts(y)[::3] + H.named(y)[:3]}
json.dump(result, open(OUT, "w")); print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
