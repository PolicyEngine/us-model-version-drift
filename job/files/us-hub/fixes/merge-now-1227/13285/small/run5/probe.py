"""probe.py <tree> <core folder> <label> <out.json>: limits and entries of 13285, each beside an amount worked out here from the law (nothing of the model is used for that, except the family's cash grant). Homes that enter a calculated variable run apart."""
import json, random, sys, time
from fractions import Fraction as F
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT = sys.argv[1:5]; sys.path[:0] = [CORE, TREE]
import policyengine_us
from policyengine_us.system import system
from policyengine_core.simulations import SimulationBuilder
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
KNOWN = system.variables; START = time.time(); ROWS = []
TIME, MEETS, NC = "meets_snap_abawd_work_requirements", "meets_snap_work_requirements_person", "is_tanf_work_requirement_noncompliant"
MOST = {2025: (292, 536, 768, 975), 2026: (298, 546, 785, 994), 2027: (306, 562, 808, 1023)}; LESS = {2025: (204, 204, 204, 217), 2026: (209, 209, 209, 223), 2027: (217, 217, 217, 229)}; LEAST = {2025: 23, 2026: 24, 2027: 24}


def month_amount(size, cash, wages, y, m):
    """SNAP for a month in exact fractions: maximum less 30 percent of net income, rounded up to a dollar (7 CFR 273.10(e)); no housing costs."""
    if not size: return 0
    f = y + (m > 9); net = max(F(str(round(cash, 2))) / 12 + F(str(wages)) / 12 * F(4, 5) - LESS[f][size - 1], 0); cut = net * 3 / 10
    return max(MOST[f][size - 1] - int(-(-cut // 1)), LEAST[f] if size < 3 else 0)


def by_law(y, cash, months):
    """months: for each month (people in, wages that count a year)."""
    return sum(month_amount(n, cash, w, y, m) for m, (n, w) in enumerate(months, 1))


def build(homes, y, form):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    for i, h in enumerate(homes):
        everybody, returns, pairs = [], {}, {}
        for j, p in enumerate(h["people"]):
            key = f"h{i}_{j}"; p = dict(p); ret, pair = p.pop("ret", 0), p.pop("pair", f"alone{j}")
            s["people"][key] = {k: v if isinstance(v, dict) else {y: v} for k, v in p.items() if k in KNOWN}
            for k, v in p.items():
                if k.startswith("bare "): s["people"][key][k[5:]] = v     # an entry without a period
            everybody.append(key); returns.setdefault(ret, []).append(key); pairs.setdefault(pair, []).append(key)
        for n, m in returns.items(): s["tax_units"][f"h{i}_t{n}"] = {"members": m}
        for n, m in pairs.items(): s["marital_units"][f"h{i}_m{n}"] = {"members": m}
        s["families"][f"h{i}"] = {"members": everybody}; s["households"][f"h{i}"] = {"members": everybody, "state_code": {y: h.get("state", "AR")}}
        s["spm_units"][f"h{i}"] = {"members": everybody, "takes_up_tanf_if_eligible": {y: h.get("aid", True)}, **({"tanf": {y: h["grant"]}} if "grant" in h else {})}
    if form == "file":      # as a YAML household file is read
        b = SimulationBuilder(); b.set_default_period(str(y)); return b.build_from_dict(system, s)
    return policyengine_us.Simulation(situation=s)


def run(group, homes, y, form="website", show=()):
    try:
        sim = build(homes, y, form); snap, cash = (sim.calculate(v, y) for v in ("snap", "tanf")); more = {v: sim.calculate(v, w).tolist() for v, w in show}
    except Exception as e: print(LABEL, group, "STOP", type(e).__name__, str(e)[:400], flush=True); ROWS.append([group, "STOP", None, None, None, form]); return
    k = 0
    for i, h in enumerate(homes):
        law = h["law"](float(cash[i])) if callable(h["law"]) else h["law"]; n = len(h["people"])
        ROWS.append([group, h["name"], round(float(snap[i]), 2), law, round(float(cash[i]), 2), form, *(v[k:k + n] for v in more.values())]); k += n
    print(LABEL, group, form, len(homes), f"{time.time() - START:.0f} s", flush=True)


ALL = lambda n, w=0: [(n, w)] * 12
P, C = (lambda **k: {"age": 43, **k}), (lambda a, **k: {"age": a, "own_children_in_household": 0, **k})
hours = lambda h, w: {"weekly_hours_worked_before_lsr": h, "employment_income": w}
Y = 2026; L = []
for h, w in ((18.46, 2400), (18.47, 2400), (19.99, 2400), (20, 2400), (20.01, 2400), (10, 11309.99), (10, 11310), (10, 11310.01)):
    out = h < 18.465 and w < 11310 or h == 10 and w < 11310
    L.append({"name": f"no cash aid, child 15, {h} hours, wages {w}", "aid": False, "people": [P(**hours(h, w)), C(15)], "law": by_law(Y, 0, ALL(1, w / 2) if out else ALL(2, w))})
    if w == 2400: L.append({"name": f"cash aid, child 15, {h} hours, wages {w}", "people": [P(**hours(h, w)), C(15)], "law": lambda g, w=w: by_law(Y, g, ALL(2, w)) if g > 0 else None})
for a in (13, 14, 15, 17):
    for aid in (True, False): L.append({"name": f"{'' if aid else 'no '}cash aid, child {a}", "aid": aid, "people": [P(), C(a)], "law": by_law(Y, 0, ALL(2 if aid or a < 14 else 1))})
for what, e, n in (("full time", {"is_full_time_college_student": True}, 2), ("half time", {"is_part_time_college_student": True}, 2), ("less than half time", {}, 3)):
    L.append({"name": f"cash aid, child 13, brother of 19 in college {what}", "people": [P(), C(13), {"age": 19, "ret": 1, **e}], "law": by_law(Y, 0, ALL(n))})
    L.append({"name": f"cash aid, child 15, the parent in college {what}", "people": [P(**e), C(15)], "law": by_law(Y, 0, ALL(2))})
for h in (19.99, 20, 20.01):
    L.append({"name": f"cash aid, child 13, student of 19 works {h} hours for 10400", "people": [P(), C(13), {"age": 19, "ret": 1, "is_full_time_college_student": True, **hours(h, 10400)}], "law": lambda g, h=h: by_law(Y, g, ALL(3, 10400) if h >= 20 else ALL(2)) if g > 0 else None})
L.append({"name": "cash aid, child 15, doesn't follow its work rule from July", "people": [P(**{NC: {f"{Y}-{m:02}": m > 6 for m in range(1, 13)}}), C(15)], "law": by_law(Y, 0, [(2, 0)] * 6 + [(1, 0)] * 6)})
run("limits 2026", L, Y)
Z = [{"name": f"{'' if aid else 'no '}cash aid, child 15, 2025", "aid": aid, "people": [P(), C(15)], "law": by_law(2025, 0, ALL(2) if aid else [(2, 0)] * 7 + [(1, 0)] * 5)} for aid in (True, False)]
run("limits 2025: July and August", Z, 2025, show=((MEETS, "2025-07"), (MEETS, "2025-08")))
turns = {f"{Y}-{m:02}": 13 + (m > 5) for m in range(1, 13)}
run("the child turns 14 in June", [{"name": f"{'' if aid else 'no '}cash aid, child of 13 turns 14 in June", "aid": aid, "people": [P(), C(13, monthly_age=turns)], "law": by_law(Y, 0, ALL(2) if aid else [(2, 0)] * 5 + [(1, 0)] * 7)} for aid in (True, False)], Y, show=((MEETS, "2026-05"), (MEETS, "2026-06")))
run("grant entered, wage test", [{"name": f"grant {g} entered, child 15, 10 hours, wages {w}", "grant": g, "people": [P(**hours(10, w)), C(15)], "law": by_law(Y, g, ALL(2, w) if g or w >= 11310 else ALL(1, w / 2))} for g in (0, 1200) for w in (11309.99, 11310, 11310.01)], Y)
# Entries of the time limit's result: by month, year (text or number) and without a period; true and false; one home, two and three; one parent and couples.
sure = {TIME: True}      # the children have their own entry: main stores false for everybody without one
JAN = f"{Y}-01"
for form in ("website", "file"):
    for how in ("month", "year", "year as a number", "no period"):
        for answer in (False, True):
            e = {f"bare {TIME}": answer} if how == "no period" else {TIME: {{"month": JAN, "year": str(Y), "year as a number": Y}[how]: answer}}
            gone = [] if answer else [1] if how == "month" else range(1, 13)
            A = {"name": f"parent entered as {answer}", "people": [P(**e), C(15, **sure)], "law": by_law(Y, 0, [(2 - (m in gone), 0) for m in range(1, 13)])}
            B = {"name": "neighbor on cash aid without an entry", "people": [P(), C(15, **sure)], "law": by_law(Y, 0, ALL(2))}
            D = {"name": f"couple, one entered as {answer}", "people": [{"age": 43, "pair": "c", **e}, {"age": 45, "pair": "c"}, C(15, **sure)], "law": by_law(Y, 0, [(3 - (m in gone), 0) for m in range(1, 13)])}
            for word, some in (("alone", [A]), ("couple alone", [D]), ("before a neighbor", [A, B]), ("three homes", [D, B, A])):
                run(f"entry by {how}, {word}", some, Y, form, show=((MEETS, JAN), (MEETS, f"{Y}-02")))
# Arkansas's membership entered in one home only; every home enters the grant.
member = lambda v: {"ar_tea_unit_member": v}
G = [{"name": "aunt entered as member", "grant": 1200, "people": [{"age": 57, "person_id": 1, **member(False)}, C(13, person_id=2, parent_1_id=8, parent_2_id=9, **member(True)), {"age": 29, "ret": 1, "person_id": 3, "parent_1_id": 1, "is_full_time_college_student": True, **member(True)}], "law": by_law(Y, 0, ALL(3))},
     {"name": "neighbor: student parent without an entry", "grant": 1200, "people": [{"age": 35, "is_full_time_college_student": True, "person_id": 11}, C(13, person_id=12, parent_1_id=11, parent_2_id=99)], "law": by_law(Y, 0, ALL(2))}]
for form in ("website", "file"): run("membership entered in one home", G, Y, form); run("membership entered in one home, other order", G[::-1], Y, form)
# Drawn homes on cash aid, half of the parents with an entry of their own, all in one calculation and in groups of three.
def drawn(seed, number):
    r = random.Random(f"{seed}"); out = []
    for i in range(number):
        kids = [C(r.randint(14, 17), **sure) for _ in range(r.choice((1, 1, 2)))]; two = len(kids) == 1 and r.random() < 0.4; people, gone = [], []
        for _ in range(1 + two):
            p = {"age": r.randint(36, 56), "pair": "c"}; off = set()
            if r.random() < 0.5:
                answer = r.random() < 0.5; m = r.randint(1, 12); how = r.choice(("month", "year", "number")); p[TIME] = {{"month": f"{Y}-{m:02}", "year": str(Y), "number": Y}[how]: answer}
                if not answer: off = {m} if how == "month" else set(range(1, 13))
            people.append(p); gone.append(off)
        n = len(kids) + len(people); months = [(n - sum(m in o for o in gone), 0) for m in range(1, 13)]
        out.append({"name": f"{seed} {i}: " + json.dumps(people), "state": r.choice(("AR", "TX", "MO", "IN", "FL", "NC", "GA", "OH")), "people": people + kids, "law": lambda g, months=months: by_law(Y, g, months) if g > 0 else None})
    return out
for form in ("website", "file"):
    d = drawn(f"entries {form}", 300); run("drawn entries together", d, Y, form)
    for i in range(0, 60, 3): run("drawn entries, three homes", d[i:i + 3], Y, form)
json.dump(ROWS, open(OUT, "w")); print(LABEL, "probe done", f"{time.time() - START:.0f} s", flush=True)
