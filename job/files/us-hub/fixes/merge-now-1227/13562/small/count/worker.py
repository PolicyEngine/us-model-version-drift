"""One version of the model: worker.py <tree> <core folder> <label> <mode> <out.json> <this folder>. Modes: count, years."""
import json, sys, time

sys.dont_write_bytecode = True
TREE, CORE, LABEL, MODE, OUT, HERE = sys.argv[1:7]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import arkansas as AR  # noqa: E402
import policyengine_us  # noqa: E402

Simulation = policyengine_us.Simulation
start = time.time()


def place(s, name, h, year):
    people, members, couple = s["people"], [], []
    for i, a in enumerate(h["adults"]):
        key = f"{name}_adult{i}"
        p = {"age": 35 - i, "employment_income": a["wages"]}
        if a["benefits"]: p["dependent_care_employer_benefits"] = a["benefits"]
        if a["farm"]: p["farm_operations_income"] = a["farm"]
        if a["partner"]: p.update(partnership_income=a["partner"], partnership_self_employment_net_earnings=a["partner"])
        if a["student"]: p["is_full_time_student"] = True
        p.update(a["entered"])
        if h.get("zeros"): p = {"farm_operations_income": 0.0, "partnership_self_employment_net_earnings": 0.0, "is_full_time_student": False, "dependent_care_employer_benefits": 0.0, "dependent_care_employer_benefits_forfeited_or_carried_forward": 0.0, "self_employment_income": 0.0, **p}
        people[key] = {k: {year: v} for k, v in p.items()}
        members.append(key); couple.append(key)
    for i, age in enumerate(h["kids"]):
        key = f"{name}_kid{i}"
        people[key] = {"age": {year: age}}
        if h.get("by_child"): people[key]["pre_subsidy_childcare_expenses"] = {year: h["care"] / len(h["kids"])}
        members.append(key)
    unit = {"members": members}
    if h.get("by_child"):
        for key in couple: people[key]["pre_subsidy_childcare_expenses"] = {year: 0}
    elif h["care"] is not None:
        unit["tax_unit_childcare_expenses"] = {year: h["care"]}
    q = h["q"] if h["q"] is not None else 0.0 if h.get("zeros") else None
    if q is not None: unit["dependent_care_assistance_qualified_expenses"] = {year: q}
    unit.update({k: {year: v} for k, v in h.get("unit", {}).items()})
    s["tax_units"][name] = unit
    s["families"][name] = {"members": members}
    s["spm_units"][name] = {"members": members}
    s["marital_units"][name + "_m"] = {"members": couple}
    for key in members[len(couple):]: s["marital_units"][key + "_m"] = {"members": [key]}
    s["households"][name] = {"members": members, "state_code": {year: h["state"]}}


def simulate(rows, year, before=False):
    s = {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}
    for i, h in enumerate(rows):
        if before: place(s, f"n{i}", H.neighbour(i), year)
        place(s, f"h{i}", h, year)
    return Simulation(situation=s)


def values(sim, names, year, before=False):
    out = {}
    for name in names:
        try:
            v = [round(float(x), 4) for x in sim.calculate(name, year)]
            out[name] = v[1::2] if before else v
        except Exception as e:
            out[name] = f"STOP {type(e).__name__}: {str(e)[:150]}"
    return out


CREDITS = ["ar_federal_cdcc", "ar_cdcc_potential", "ar_cdcc", "cdcc", "dependent_care_assistance_exclusion", "tax_unit_childcare_expenses", "adjusted_gross_income"]
STATES = ["cdcc", "ar_federal_cdcc", "mn_cdcc", "va_child_dependent_care_expense_deduction", "wi_childcare_expense_credit_potential", "id_household_and_dependent_care_expense_deduction",
          "or_cdcc_relevant_expenses", "co_low_income_cdcc", "ny_cdcc_max", "ky_cdcc_potential", "ma_dependent_care_credit", "income_tax", "state_income_tax"]
result = {}
if MODE == "count":
    for year in AR.YEARS:
        for g, make in AR.GROUPS.items():
            rows = make(year)
            result[f"{year} {g}"] = values(simulate(rows, year), CREDITS + ["income_tax", "state_income_tax"], year)
            result[f"{year} {g} beside"] = values(simulate(rows, year, True), CREDITS, year, True)
            print(LABEL, year, g, len(rows), f"{time.time() - start:.0f} s", flush=True)
        result[f"{year} states"] = values(simulate(H.by_state(year), year), STATES, year)
        sample = AR.named(year)[:12] + AR.drawn(year)[:15] + AR.drawn(year)[700:718]
        result[f"{year} zeros"] = values(simulate([dict(h, zeros=True) for h in sample], year), CREDITS, year)
        result[f"{year} alone"] = [values(simulate([h], year), ["ar_cdcc"], year)["ar_cdcc"] for h in sample[:: 3]]
        print(LABEL, year, "states, zeros, alone", f"{time.time() - start:.0f} s", flush=True)
else:
    A, two = H.adult, [4, 8]
    def full(adults, q=None, status="HEAD_OF_HOUSEHOLD", kids=two, agi=9000, care=6000, **more):
        """AGI, filing status, the number of qualifying children and the counted care costs entered."""
        h = H.home("", adults, kids, None, q, "AR")
        h["unit"] = {"adjusted_gross_income": agi, "filing_status": status, "count_cdcc_eligible": len(kids), "cdcc_qualifying_childcare_expenses": care, **more}
        return h
    grid = {}
    for tag, e in (("", {}), (", earnings entered", {"adjusted_earnings": 3000})):
        for q in (None, 0.0, 6000.0):
            grid[f"parent 6,000 with 3,000, Q {q}{tag}"] = full([A(6000, 3000, **e)], q)
        grid[f"parent 3,000, no benefits{tag}"] = full([A(3000, **e)])
        grid[f"parent 6,000 with 3,000, farm -2,000, Q 6,000{tag}"] = full([A(6000, 3000, -2000, **e)], 6000.0)
        grid[f"parent 6,000 with 3,000, partnership 500, Q 6,000{tag}"] = full([A(6000, 3000, 0, 500, **e)], 6000.0)
        grid[f"parent 6,000 with 3,000, one child, Q 6,000{tag}"] = full([A(6000, 3000, **e)], 6000.0, kids=[4])
        grid[f"separate return, living apart, 6,000 with 3,000, Q 6,000{tag}"] = full([A(6000, 3000, is_separated=True, **e)], 6000.0, "SEPARATE")
        grid[f"separate return, 6,000 with 3,000, Q 6,000{tag}"] = full([A(6000, 3000, **e)], 6000.0, "SEPARATE")
        first = {"adjusted_earnings": 40000} if e else {}
        for q in (None, 6000.0):
            grid[f"couple 40,000 and 6,000 with 3,000, Q {q}{tag}"] = full([A(40000, **first), A(6000, 3000, **e)], q, "JOINT", agi=43000)
        grid[f"couple, spouse studies, 3,000 all benefits, Q 6,000{tag}"] = full([A(40000, **first), A(3000, 3000, student=True, **({"adjusted_earnings": 0} if e else {}))], 6000.0, "JOINT", agi=43000)
    grid["parent 3,000 with 3,000, earnings entered 0, Q 6,000"] = full([A(3000, 3000, adjusted_earnings=0)], 6000.0)
    grid["parent 6,000 with 3,000, 1,000 reported, earnings entered"] = full([A(6000, 3000, adjusted_earnings=3000, taxable_dependent_care_benefits_reported=1000)])
    grid["parent 6,000 with 3,000, limit entered 2,000"] = full([A(6000, 3000)], 6000.0, min_head_spouse_earned=2000)
    grid["parent 6,000 with 3,000, exclusion entered 1,000, earnings entered"] = full([A(6000, 3000, adjusted_earnings=3000)], 6000.0, dependent_care_assistance_exclusion=1000)
    grid["parent 6,000 with 3,000, nothing calculated entered, Q 6,000"] = H.home("", [A(6000, 3000)], two, 6000, 6000.0, "AR")
    grid["parent 6,000, nothing calculated entered"] = H.home("", [A(6000)], two, 6000, None, "AR")
    grid["parent 6,000 with 3,000, only the filing status entered, Q 6,000"] = H.home("", [A(6000, 3000)], two, 6000, 6000.0, "AR") | {"unit": {"filing_status": "HEAD_OF_HOUSEHOLD"}}
    look = {"AR": ["ar_federal_cdcc", "ar_cdcc_potential", "min_head_spouse_earned", "dependent_care_assistance_exclusion", "taxable_dependent_care_benefits", "cdcc_potential", "cdcc_relevant_expenses"],
            "MN": ["mn_cdcc"], "VA": ["va_child_dependent_care_expense_deduction"], "WI": ["wi_childcare_expense_credit_potential"], "MA": ["ma_dependent_care_credit"], "KY": ["ky_cdcc_potential"]}
    for year in range(2003, 2017):
        for label, h in grid.items():
            for state, names in look.items():
                if state != "AR" and year < 2012: continue
                sim = None
                for name in names:
                    try:
                        sim = sim or simulate([dict(h, state=state)], year)
                        v = round(float(sum(sim.calculate(name, year))), 2)
                    except Exception as e:   # a new simulation after each stop
                        sim, v = None, f"STOP {type(e).__name__} {str(e)[:60]}"
                    result[f"{year} | {label} | {name}"] = v
        print(LABEL, year, f"{time.time() - start:.0f} s", flush=True)
json.dump(result, open(OUT, "w"))
print(LABEL, MODE, "done", f"{time.time() - start:.0f} s", flush=True)
