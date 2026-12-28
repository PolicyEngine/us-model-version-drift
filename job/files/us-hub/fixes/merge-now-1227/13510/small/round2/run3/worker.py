"""One version of the model: worker.py <tree> <core folder> <label> <out.json> <folder with homes.py>. Homes that enter the same calculated variables share a simulation, others never."""
import json, sys, time
sys.dont_write_bytecode = True
TREE, CORE, LABEL, OUT, HERE = sys.argv[1:6]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H
import policyengine_us
assert policyengine_us.__file__.startswith(TREE), policyengine_us.__file__
ROLE = {"H": "HEAD", "S": "SPOUSE", "D": "DEPENDENT"}


def situation(pairs, year, group):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}; number = 0
    for name, home in pairs:
        ps = home["people"]; keys = [f"{name}_{i}" for i in range(1, len(ps) + 1)]
        for i, (key, p) in enumerate(zip(keys, ps), 1):
            row = {"age": p["age"], "tax_unit_role_input": ROLE[p["role"]]}
            if p["inc"]: row["employment_income_before_lsr"] = round(p["inc"] * 12, 2)
            if p["hrs"] and not p["blank"]: row["weekly_hours_worked_before_lsr"] = p["hrs"]
            if p["dis"]: row["is_disabled"] = True
            if p["own"]: row["own_children_in_household"] = p["own"]
            if p["care"]: row.update(childcare_days_per_week=5, childcare_hours_per_day=p["care"] / 5)
            if p["age"] < 18: row["hi_ccap_provider_category"] = "REGISTERED_FAMILY"
            if "person_id" in group:
                row["person_id"] = number * 10 + i
                for slot in ("p1", "p2"):
                    if p[slot]: row[f"parent_{slot[1]}_id"] = number * 10 + p[slot] if p[slot] < 90 else 9_000_000 + number
            if "is_full_time_student" in group: row["is_full_time_student"] = bool(p["stu"] or 5 <= p["age"] < 18)
            if "social_security_disability" in group: row["social_security_disability"] = p["dib"] * 12
            if p["fam"] is not None: row["hi_ccap_is_family_unit_member"] = p["fam"]
            s["people"][key] = {k: {year: v} for k, v in row.items()}
            s["tax_units"].setdefault(f"{name}_{p['unit']}", {"members": []})["members"].append(key)
            s["marital_units"].setdefault(f"{name}_{p['mar'] or i}", {"members": []})["members"].append(key)
        s["families"][name] = {"members": keys}; s["households"][name] = {"members": keys, "state_code": {year: "HI"}}
        s["spm_units"][name] = {"members": keys, "spm_unit_pre_subsidy_childcare_expenses": {year: 7200}, "takes_up_tanf_if_eligible": {year: False}}
        number += 1
    return s


def run(pairs, year, group):
    s = situation(pairs, year, group); v = policyengine_us.Simulation(situation=s).calculate("hi_child_care_subsidies", year)
    assert len(v) == len(pairs), (len(v), len(pairs)); return {n: round(float(x), 2) for (n, _), x in zip(pairs, v)}


start = time.time(); result = {}
for year in (2025, 2026):
    homes = H.homes(year); groups = {}; got = {"together": {}, "beside": {}, "alone": {}, "mixed": {}}
    for i, h in enumerate(homes): groups.setdefault(H.entered(h), []).append((f"h{i}", h))
    for group, pairs in groups.items():
        got["together"].update(run(pairs, year, group)); k = max(1, len(pairs) // 3); mixed = []
        for j, pair in enumerate(pairs): mixed += [(f"n{pair[0]}", pairs[(j + k) % len(pairs)][1]), pair]
        got["beside"].update({n: v for n, v in run(mixed, year, group).items() if n[0] == "h"})
        for pair in pairs[:: max(1, len(pairs) // 4)][:4]: got["alone"].update(run([pair], year, group))
        other = "+".join(x for x in group.split("+") if x != "family") or "none"
        if other != group and other in groups:   # homes that enter the family beside homes that don't
            mixed = [x for i in range(max(len(pairs), min(len(groups[other]), 250))) for x in (groups[other][i : i + 1] if i < 250 else []) + pairs[i : i + 1]]; got["mixed"].update(run(mixed, year, group))
        print(LABEL, year, group, len(pairs), "homes", f"{time.time() - start:.0f} s", flush=True)
    result[year] = got
json.dump(result, open(OUT, "w")); print(LABEL, "done", f"{time.time() - start:.0f} s", flush=True)
