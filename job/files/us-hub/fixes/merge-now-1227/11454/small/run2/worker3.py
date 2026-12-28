"""One version of the model: worker3.py <tree> <core folder> <label> <out.json> <folder>. Homes that enter the same calculated variables share a simulation, others never. Each home alone in the list, with another home before it, and in a list that starts with a home that enters is_parent."""
import datetime, json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]; sys.path[:0] = [CORE, TREE, HERE]
import homes3 as W
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
SYSTEM = policyengine_us.CountryTaxBenefitSystem(); LOTTERY = "ma_ccfa_lottery_lump_sum" in SYSTEM.variables; Sim = policyengine_us.Simulation
ROLE = {"H": "HEAD", "S": "SPOUSE", "D": "DEPENDENT"}; DAY = {2025: ("2025-01-13", "2025-01-06"), 2026: ("2026-01-12", "2026-01-05")}


def build(pairs, year, group):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}; months = [f"{year}-{m:02}" for m in range(1, 13)]; day, paid = DAY[year]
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
            s["people"][key] = {k: {str(year): v} for k, v in row.items()}
            if LOTTERY and q["win"]: s["people"][key]["ma_ccfa_lottery_lump_sum"] = {paid: q["win"]}
            if LOTTERY and q["inst"]: s["people"][key]["ma_ccfa_lottery_monthly_installments"] = {m: q["inst"] for m in months}
            s["tax_units"].setdefault(f"{name}_{q['unit']}", {"members": []})["members"].append(key); s["marital_units"].setdefault(f"{name}_{q['mar'] or i}", {"members": []})["members"].append(key)
        s["families"][name] = {"members": keys}; s["households"][name] = {"members": keys, "state_code": {str(year): "MA"}}
        unit = {"members": keys, "spm_unit_pre_subsidy_childcare_expenses": {str(year): 12 * W.FEE / 100 * sum(q["days"] > 0 for q in h.p)}, "spm_unit_assets": {str(year): 0}, "ma_ccfa_enrolled": {m: True for m in months}}
        if LOTTERY: unit["ma_ccfa_authorization_date"] = {m: day for m in months}
        s["spm_units"][name] = unit
    return s


def paid(sim, year): return sum(sim.calculate("ma_ccfa", f"{year}-{m:02}").astype(float) for m in range(1, 13))
def run(pairs, year, group):
    sim = Sim(situation=build(pairs, year, group)); v = paid(sim, year); w = sim.calculate("ma_ccfa_countable_income", f"{year}-06").astype(float); assert len(v) == len(pairs)
    return {n: (round(float(x), 2), round(float(y), 2)) for (n, _), x, y in zip(pairs, v, w)}


start = time.time(); result = {}
flag = W.H("flag", "x"); flag.add(35, pay=36000); flag.kid(3, [0], 20); W.enter(flag, "is_parent")
for year in (2025, 2026):
    H = W.homes(year); groups = {}; got = {"together": {}, "after another home": {}, "after a home with is_parent": {}}
    for i, h in enumerate(H): groups.setdefault(W.group_of(h), []).append((f"h{i}", h))
    for g, pairs in groups.items():
        got["together"].update(run(pairs, year, g)); k = max(1, len(pairs) // 2); mixed = [x for j, pair in enumerate(pairs) for x in ((f"n{pair[0]}", pairs[(j + k) % len(pairs)][1]), pair)]
        got["after another home"].update({n: v for n, v in run(mixed, year, g).items() if n[0] == "h"})
        if g != "is_parent": got["after a home with is_parent"].update({n: v for n, v in run([("n", flag), *pairs], year, g).items() if n[0] == "h"})
    result[year] = got; print(LABEL, year, {g: len(v) for g, v in groups.items()}, f"{time.time() - start:.0f} s", flush=True)


def fill(s, year):
    """What policyengine.org's API does: every plain input that is blank gets its default for the year."""
    n = 0
    for v in SYSTEM.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable(): continue
        d = v.default_value; d = getattr(d, "name", d); d = str(d) if isinstance(d, datetime.date) else d
        for e in s[v.entity.plural].values():
            if v.name not in e: e[v.name] = {str(year): d}; n += 1
    return n


F = result[2026]["together"]; homes = list(enumerate(W.homes(2026))); pool = [(i, h) for i, h in homes if h.group == "fixed" and h.p and W.group_of(h) != "is_parent"][:12] + [(i, h) for i, h in homes if h.group == "ordinary" and h.luck and W.group_of(h) != "is_parent"][:12]; bad = stops = 0
for i, h in pool:
    try: s = build([("x", h)], 2026, W.group_of(h)); n = fill(s, 2026); v = round(float(paid(Sim(situation=s), 2026)[0]), 2)
    except Exception as e: stops += 1; stops == 1 and print(LABEL, "WEBSITE stops:", type(e).__name__, str(e)[:300], flush=True); continue
    if abs(v - F[f"h{i}"][0]) > .01: bad += 1; print(LABEL, "WEBSITE", i, h.kind, "|", h.mode, "| with the defaults", v, "without", F[f"h{i}"][0], "|", W.text(h), flush=True)
print(LABEL, "WEBSITE", len(pool), "homes, defaults entered:", n if pool and stops < len(pool) else None, "| changed", bad, "| stopped", stops, flush=True)
json.dump(result, open(OUT, "w")); print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
