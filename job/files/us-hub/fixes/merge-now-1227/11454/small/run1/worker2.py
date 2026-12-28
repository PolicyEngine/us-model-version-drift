"""One version of the model: worker2.py <tree> <core folder> <label> <out.json> <folder>. Homes that enter the same calculated variables share a simulation, others never."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]; sys.path[:0] = [CORE, TREE, HERE]
import draw2 as W
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
SYSTEM = policyengine_us.CountryTaxBenefitSystem(); LOTTERY = "ma_ccfa_lottery_lump_sum" in SYSTEM.variables; Sim = policyengine_us.Simulation
ROLE = {"H": "HEAD", "S": "SPOUSE", "D": "DEPENDENT"}; DAY = {2025: ("2025-01-13", "2025-01-06"), 2026: ("2026-01-12", "2026-01-05")}


def build(pairs, year, group="none", dates=None, new=False, blank_age=False, state="MA"):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}; months = [f"{year}-{m:02}" for m in range(1, 13)]; day, paid = dates or DAY.get(year, (f"{year}-01-12", f"{year}-01-05"))
    for number, (name, h) in enumerate(pairs):
        keys = [f"{name}_{i}" for i in range(1, len(h.p) + 1)]
        for i, (key, q) in enumerate(zip(keys, h.p), 1):
            row = {"age": q["age"], "tax_unit_role_input": ROLE[q["role"]], "employment_income_before_lsr": q["pay"], "weekly_hours_worked_before_lsr": 35 if q["pay"] else 0, "is_full_time_student": bool(q["stu"] or not q["pay"] and 18 <= q["age"] < 65)}
            if q["own"] is not None: row["own_children_in_household"] = q["own"]
            if q["days"]: row.update(childcare_attending_days_per_month=q["days"], childcare_hours_per_day=8)
            if group == "ids":
                row["person_id"] = number * 100 + i
                for slot, v in enumerate(q["ids"] or (0, 0), 1):
                    if v: row[f"parent_{slot}_id"] = number * 100 + v
            if q["isp"] is not None: row["is_parent"] = q["isp"]
            if blank_age and q["age"] >= 18: del row["age"]
            s["people"][key] = {k: {str(year): v} for k, v in row.items()}
            if LOTTERY and q["win"]: s["people"][key]["ma_ccfa_lottery_lump_sum"] = {paid: q["win"]}
            if LOTTERY and q["inst"]: s["people"][key]["ma_ccfa_lottery_monthly_installments"] = {m: q["inst"] for m in months}
            s["tax_units"].setdefault(f"{name}_{q['unit']}", {"members": []})["members"].append(key); s["marital_units"].setdefault(f"{name}_{q['mar'] or i}", {"members": []})["members"].append(key)
        s["families"][name] = {"members": keys}; s["households"][name] = {"members": keys, "state_code": {str(year): state}}
        unit = {"members": keys, "spm_unit_pre_subsidy_childcare_expenses": {str(year): 12 * W.COST * sum(q["days"] > 0 for q in h.p)}, "spm_unit_assets": {str(year): 0}, "ma_ccfa_enrolled": {m: not new for m in months}}
        if LOTTERY: unit["ma_ccfa_authorization_date"] = {m: day for m in months}
        s["spm_units"][name] = unit
    return s


def paid(sim, year, months=range(1, 13)): return sum(sim.calculate("ma_ccfa", f"{year}-{m:02}").astype(float) for m in months)
def run(pairs, year, group):
    sim = Sim(situation=build(pairs, year, group)); v = paid(sim, year); w = sim.calculate("ma_ccfa_countable_income", f"{year}-06").astype(float)
    return {n: (round(float(x), 2), round(float(y), 2)) for (n, _), x, y in zip(pairs, v, w)}
def attempt(f):
    try: return f()
    except Exception as e: return f"STOPS {type(e).__name__}: {str(e)[:90]}"
def P(h, *a, **k): return h.add(*a, **k)
def one(rows, mode="counts"):
    """rows: (age, unit, role, facts, places of the parents)"""
    h = W.Home("fixed")
    for age, unit, role, facts, parents in rows:
        i = h.add(age, unit, role, **facts); h.kin += [(q, i) for q in parents]
    W.enter(h, mode); return h


start = time.time(); result = {}; C = {"days": 20}; Z = {"pay": 48000, "win": 12000}
flag = one([(35, "F", "H", {"pay": 36000}, []), (3, "F", "D", C, [0])], "is_parent"); group_of = lambda h: "is_parent" if any(q["isp"] is not None for q in h.p) else "ids" if any(q["ids"] for q in h.p) else "none"
for year in (2025, 2026):
    H = W.homes(year); groups = {}; got = {"together": {}, "reversed": {}, "beside is_parent": {}, "alone": {}}
    for i, h in enumerate(H): groups.setdefault(group_of(h), []).append((f"h{i}", h))
    for g, pairs in groups.items():
        got["together"].update(run(pairs, year, g)); got["reversed"].update(run(pairs[::-1], year, g))
        if g != "is_parent": got["beside is_parent"].update({n: v for n, v in run([("n", flag), *pairs], year, g).items() if n != "n"})
        for pair in pairs[:: max(1, len(pairs) // 8)][:8]: got["alone"].update(run([pair], year, g))
    result[year] = got; print(LABEL, year, {g: len(v) for g, v in groups.items()}, f"{time.time() - start:.0f} s", flush=True)

A = [(35, "F", "H", Z, []), (3, "F", "D", C, [0])]; homes = {}
homes["one parent"] = one(A); homes["claimed grandmother of 66 wins, count 1 each"] = one([(35, "F", "H", {"pay": 48000}, [2]), (3, "F", "D", C, [0]), (66, "F", "D", {"win": 12000}, [])]); homes["the same, is_parent for both"] = one([(35, "F", "H", {"pay": 48000}, [2]), (3, "F", "D", C, [0]), (66, "F", "D", {"win": 12000}, [])], "is_parent")
homes["the same, ids"] = one([(35, "F", "H", {"pay": 48000}, [2]), (3, "F", "D", C, [0]), (66, "F", "D", {"win": 12000}, [])], "ids"); homes["couple claims his mother of 66, who wins"] = one([(35, "F", "H", {"pay": 48000, "mar": "c"}, [3]), (34, "F", "S", {"pay": 36000, "mar": "c"}, []), (3, "F", "D", C, [0, 1]), (66, "F", "D", {"win": 12000}, [])])
homes["claimed grandmother, the parent wins"] = one([(35, "F", "H", Z, [2]), (3, "F", "D", C, [0]), (66, "F", "D", {}, [])]); homes["carer of 60, own grown child of 30 files alone, count 1"] = one([(60, "F", "H", Z, []), (3, "F", "D", C, []), (30, "X", "H", {"pay": 30000}, [0])]); homes["the same, 21,000 and 6,000"] = one([(60, "F", "H", {"pay": 21000, "win": 6000}, []), (3, "F", "D", C, []), (30, "X", "H", {"pay": 30000}, [0])])
homes["carer of 60, own student of 20 on the return, count 1"] = one([(60, "F", "H", Z, []), (3, "F", "D", C, []), (20, "F", "D", {}, [0])]); homes["parent of 38, brother of 22 apart"] = one([(38, "F", "H", Z, []), (3, "F", "D", C, [0]), (22, "X", "H", {"pay": 30000}, [])]); homes["parent of 42, own child of 20 files alone, count 2"] = one([(42, "F", "H", Z, []), (3, "F", "D", C, [0]), (20, "X", "H", {"pay": 20000}, [0])])
homes["parent of 42, own student of 20 on the return, count of minors 1"] = one([(42, "F", "H", Z, []), (3, "F", "D", C, [0]), (20, "F", "D", {}, [0])], "counts of minors"); homes["three generations, ids, grandparent apart wins"] = one([(35, "F", "H", {"pay": 48000}, [2]), (3, "F", "D", C, [0]), (65, "X", "H", {"win": 12000}, [])], "ids")
homes["couple of 50 and 34"] = one([(50, "F", "H", {**Z, "mar": "c"}, []), (34, "F", "S", {"pay": 36000, "mar": "c"}, []), (3, "F", "D", C, [0, 1])]); homes["partner, children of both in no care entry"] = one([(35, "F", "H", {"pay": 48000}, []), (3, "F", "D", {}, [0]), (30, "X", "H", {"win": 60000}, []), (9, "X", "D", {}, [2])], "ids")
for name, h in homes.items():
    for year in (2025, 2026): r = attempt(lambda: run([("x", h)], year, group_of(h))["x"]); print(LABEL, "| FIXED |", year, name, "|", r, flush=True)
grand = one([(45, "F", "H", Z, []), (20, "F", "D", {}, [0]), (3, "F", "D", C, [1])]); print(LABEL, "| FIXED | 2026 grandparent and student, counts, ages of the adults left blank |", attempt(lambda: round(float(paid(Sim(situation=build([("x", grand)], 2026, blank_age=True)), 2026)[0]), 2)))
print(LABEL, "| FIXED | new applicant, Nov and Dec 2025 |", attempt(lambda: round(float(paid(Sim(situation=build([("x", one(A))], 2025, dates=("2025-11-10", "2025-11-03"), new=True)), 2025, (11, 12))[0]), 2)))
for name, win in (("exactly 7,994", 6000), ("a cent below", 5999.88), ("a cent above", 6000.12)): h = one([(35, "F", "H", {"pay": 89928, "win": win}, []), (3, "F", "D", C, [0])]); s = Sim(situation=build([("x", h)], 2026)); print(LABEL, "| LIMIT |", name, [round(float(s.calculate("ma_ccfa", f"2026-{m:02}")[0]), 2) for m in (1, 9, 10)], round(float(paid(s, 2026)[0]), 2))
if LOTTERY:
    for when in ("2025-12-14", "2025-12-15", "2026-01-11", "2026-01-12", "2026-01-13"): s = Sim(situation=build([("x", one(A))], 2026, dates=("2026-01-12", when))); print(LABEL, "| WINDOW | prize on", when, float(s.calculate("ma_ccfa_lottery_income", "2026-01")[0]), float(s.calculate("ma_ccfa_countable_income", "2026-12")[0]))
    for day in ("2021-09-29", "2021-09-30"): s = Sim(situation=build([("x", one(A))], 2021, dates=(day, "2021-09-22"))); print(LABEL, "| START | authorization", day, attempt(lambda: [round(float(s.calculate(v, "2021-10")[0]), 2) for v in ("ma_ccfa_lottery_income", "ma_ccfa_countable_income")]))
    two = build([("x", one(A)), ("y", one(A))], 2026); two["people"]["y_1"]["ma_ccfa_lottery_lump_sum"] = {"2026-02-20": 6000}; two["spm_units"]["y"]["ma_ccfa_authorization_date"] = {f"2026-{m:02}": "2026-03-02" for m in range(3, 13)}
    s = Sim(situation=two); print(LABEL, "| TWO DATES |", [[round(float(x), 2) for x in s.calculate("ma_ccfa_countable_income", f"2026-{m:02}")] for m in (1, 2, 3, 12)])
bare = one([(35, "F", "H", {"pay": 36000}, []), (3, "F", "D", C, [0])])                       # no new entry: every year must answer, or stop, as on main
for year in (*range(2011, 2031), 2035):
    s = build([("x", bare)], year); s["spm_units"]["x"].pop("ma_ccfa_authorization_date", None); t = Sim(situation=s); print(LABEL, "| YEAR |", year, [attempt(lambda: round(float(t.calculate(v, p)[0]), 2)) for v, p in (("ma_ccfa_countable_income", f"{year}-11"), ("ma_ccfa", f"{year}-11"), ("ma_ccfa", f"{year}-03"), ("household_net_income", year))], flush=True)
if LOTTERY:
    for year in (2015, 2019, 2021, 2022, 2023, 2024, 2027, 2030): t = Sim(situation=build([("x", one(A))], year)); print(LABEL, "| YEAR WITH A PRIZE |", year, [attempt(lambda: round(float(t.calculate(v, f"{year}-11")[0]), 2)) for v in ("ma_ccfa_lottery_income", "ma_ccfa_countable_income", "ma_ccfa")], flush=True)
# Entries for 2025 only beside a home that has them for 2026: which results change, on main too?
def shifted(field, beside):
    h = one([(35, "F", "H", {"pay": 48000, "win": 12000}, []), (3, "F", "D", C, [0])], "ids" if "parent" in field else "counts"); s = build([("a", h), ("b", h)] if beside else [("a", h)], 2026, "ids" if "parent" in field else "none")
    for k in s["people"]:
        if k[0] == "a" and field in s["people"][k]: s["people"][k][field] = {"2025": s["people"][k][field]["2026"]}
    return round(float(paid(Sim(situation=s), 2026)[0]), 2)
for field in ("own_children_in_household", "parent_1_id", "age", "childcare_attending_days_per_month", "tax_unit_role_input", "weekly_hours_worked_before_lsr", "childcare_hours_per_day"): print(LABEL, "| 2025 ONLY |", field, "alone", attempt(lambda: shifted(field, False)), "beside a home with it for 2026", attempt(lambda: shifted(field, True)), flush=True)
# The website: every plain input that is blank gets its default for the year.
def fill(s, year):
    n = 0
    for v in SYSTEM.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable(): continue
        d = v.default_value; d = getattr(d, "name", d); d = str(d) if hasattr(d, "isoformat") else d
        for e in s[v.entity.plural].values():
            if v.name not in e: e[v.name] = {str(year): d}; n += 1
    return n
bad = 0; pool = [(i, h) for i, h in enumerate(W.homes(2026)) if group_of(h) in ("none", "ids") and h.luck][:14]; F = result[2026]["together"]
for i, h in pool:
    s = build([("x", h)], 2026, group_of(h)); n = fill(s, 2026); v = attempt(lambda: round(float(paid(Sim(situation=s), 2026)[0]), 2)); bad += v != F[f"h{i}"][0]
    if v != F[f"h{i}"][0]: print(LABEL, "| WEBSITE |", i, h.kind, h.mode, "filled", v, "not filled", F[f"h{i}"][0], W.text(h))
print(LABEL, "| WEBSITE |", len(pool), "homes with", n, "defaults entered, changed:", bad, flush=True)
credit = one([(35, "F", "H", {"pay": 52000, "win": 21600}, []), (4, "F", "D", C, [0])]); s = build([("x", credit)], 2026); s["spm_units"]["x"]["spm_unit_pre_subsidy_childcare_expenses"] = {"2026": 11400}; t = Sim(situation=s); print(LABEL, "| CREDIT |", round(float(paid(t, 2026)[0]), 2), attempt(lambda: [round(float(t.calculate(v, 2026).sum()), 2) for v in ("cdcc", "household_net_income")]))
s = build([("x", one(A))], 2026); s["axes"] = [[{"name": "employment_income_before_lsr", "min": 0, "max": 90000, "count": 7, "period": "2026", "index": 0}]]; print(LABEL, "| AXES |", attempt(lambda: [round(float(x), 2) for x in paid(Sim(situation=s), 2026)]))
if LOTTERY:
    t = Sim(situation=build([("x", one(A))], 2026)); print(LABEL, "| DATE FOR A YEAR |", attempt(lambda: str(t.calculate("ma_ccfa_authorization_date", 2026)[0])), "|", attempt(lambda: str(t.calculate("ma_ccfa_lottery_lump_sum", 2026)[0])), "|", attempt(lambda: str(t.calculate("ma_ccfa_lottery_income", 2026)[0])))
json.dump(result, open(OUT, "w")); print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
