"""One version of the model: worker.py <tree or package folder> <core folder> <label> <mode> <out.json>. Modes: count, years."""
import json, sys, time

sys.dont_write_bytecode = True
TREE, CORE, LABEL, MODE, OUT, HERE = sys.argv[1:7]
sys.path[:0] = [CORE, TREE, HERE]
import homes as H  # noqa: E402
import policyengine_us  # noqa: E402

Simulation = policyengine_us.Simulation
start = time.time()


def place(situation, name, h, year):
    """One home into the situation."""
    people, members = situation["people"], []
    couple = []
    for i, a in enumerate(h["adults"]):
        key = f"{name}_adult{i}"
        p = {"age": 35 - i, "employment_income": a["wages"]}
        if a["benefits"]: p["dependent_care_employer_benefits"] = a["benefits"]
        if a["farm"]: p["farm_operations_income"] = a["farm"]
        if a["partner"]: p.update(partnership_income=a["partner"], partnership_self_employment_net_earnings=a["partner"])
        if a["student"]: p["is_full_time_student"] = True
        p.update(a["entered"])
        p.update(h.get("extra_person", {}) if i == 0 else {})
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
    else:
        unit["tax_unit_childcare_expenses"] = {year: h["care"]}
    if h["q"] is not None: unit["dependent_care_assistance_qualified_expenses"] = {year: h["q"]}
    unit.update({k: {year: v} for k, v in h.get("extra_unit", {}).items()})
    situation["tax_units"][name] = unit
    situation["families"][name] = {"members": members}
    situation["spm_units"][name] = {"members": members}
    situation["marital_units"][name + "_m"] = {"members": couple}
    for key in members[len(couple):]:
        situation["marital_units"][key + "_m"] = {"members": [key]}
    situation["households"][name] = {"members": members, "state_code": {year: h["state"]}}


def empty(): return {k: {} for k in ("people", "tax_units", "families", "spm_units", "marital_units", "households")}


def simulate(rows, year, before=False):
    s = empty()
    for i, h in enumerate(rows):
        if before: place(s, f"n{i}", H.neighbour(i), year)
        place(s, f"h{i}", h, year)
    return Simulation(situation=s)


def values(sim, names, year, before=False):
    out = {}
    for name in names:
        try:
            v = [round(float(x), 2) for x in sim.calculate(name, year)]
            out[name] = v[1::2] if before else v
        except Exception as e:  # a variable that this version doesn't have, or a stop
            out[name] = f"STOP {type(e).__name__}: {str(e)[:150]}"
    return out


FED = ["cdcc", "cdcc_potential", "dependent_care_assistance_exclusion", "min_head_spouse_earned", "adjusted_gross_income", "tax_unit_childcare_expenses", "income_tax"]
STATE = FED[:-1] + ["ar_federal_cdcc", "mn_cdcc", "va_child_dependent_care_expense_deduction", "wi_childcare_expense_credit_potential", "id_household_and_dependent_care_expense_deduction",
                    "or_cdcc_relevant_expenses", "co_low_income_cdcc", "ny_cdcc_max", "ky_cdcc_potential", "ma_dependent_care_credit", "state_income_tax"]
result = {}
if MODE == "count":
    for year in H.YEARS:
        groups = {"named": H.named(year), "drawn": H.drawn(year), "adjusted": H.entered_earnings(year), "reported": H.reported(year), "state": H.by_state(year)}
        bills = [dict(h, by_child=True) for h in H.drawn(year)[:240]]
        groups["bills"] = bills
        for g, rows in groups.items():
            names = STATE if g == "state" else FED
            result[f"{year} {g}"] = values(simulate(rows, year), names, year)
            if g in ("named", "drawn", "adjusted", "reported"):
                result[f"{year} {g} beside"] = values(simulate(rows, year, True), names[:-1], year, True)
            print(LABEL, year, g, len(rows), f"{time.time() - start:.0f} s", flush=True)
        if year == 2026:   # some homes alone, and the blank ones with the website's zeros
            rows = H.named(year)[:11] + H.drawn(year)[800:830] + H.drawn(year)[:15]
            alone, zeros = [], []
            for h in rows:
                alone.append(values(simulate([h], year), ["cdcc"], year)["cdcc"][0])
                z = dict(h, q=0.0 if h["q"] is None else h["q"], extra_person={"farm_operations_income": h["adults"][0]["farm"], "partnership_self_employment_net_earnings": h["adults"][0]["partner"], "is_full_time_student": h["adults"][0]["student"], "dependent_care_employer_benefits": h["adults"][0]["benefits"], "self_employment_income": 0.0})
                zeros.append(values(simulate([z], year), ["cdcc"], year)["cdcc"][0])
            result["2026 alone"], result["2026 zeros"] = alone, zeros
            result["2026 together"] = values(simulate(rows, year), ["cdcc"], year)["cdcc"]
            print(LABEL, "alone and with zeros", f"{time.time() - start:.0f} s", flush=True)
else:
    A = H.adult
    two = [4, 8]
    base = {
        "wages only": H.home("", [A(20000)], two, 6000),
        "earnings entered 2,500": H.home("", [A(0, adjusted_earnings=2500)], two, 6000),
        "entered 2,500, farm 300": H.home("", [A(0, farm=300, adjusted_earnings=2500)], two, 6000),
        "entered 2,500, farm -2,000": H.home("", [A(0, farm=-2000, adjusted_earnings=2500)], two, 6000),
        "entered 0, farm 300": H.home("", [A(0, farm=300, adjusted_earnings=0)], two, 6000),
        "entered 0, farm -300": H.home("", [A(0, farm=-300, adjusted_earnings=0)], two, 6000),
        "entered 0, partnership 300": H.home("", [A(0, partner=300, adjusted_earnings=0)], two, 6000),
        "entered 2,500, benefits 1,000": H.home("", [A(3500, 1000, adjusted_earnings=2500)], two, 6000),
        "entered 2,500, benefits 1,000, expenses entered": H.home("", [A(3500, 1000, adjusted_earnings=2500)], two, 6000, 6000),
        "entered 0, benefits 1,000, expenses entered": H.home("", [A(1000, 1000, adjusted_earnings=0)], two, 6000, 6000),
        "farm 4,000 beside wages": H.home("", [A(10000, farm=4000)], two, 6000),
        "farm loss beside wages": H.home("", [A(10000, farm=-4000)], two, 6000),
        "benefits, expenses blank": H.home("", [A(6000, 3000)], two, 6000),
        "benefits, expenses entered": H.home("", [A(6000, 3000)], two, 6000, 6000),
        "couple": H.home("", [A(40000), A(12000)], two, 6000),
        "couple, entered 20,000 and 0, farm 300": H.home("", [A(0, adjusted_earnings=20000), A(0, farm=300, adjusted_earnings=0)], two, 6000),
        "couple, spouse studies": H.home("", [A(40000), A(0, student=True)], two, 6000),
        "limit entered": H.home("", [A(6000, 3000)], two, 6000) | {"extra_unit": {"min_head_spouse_earned": 2000}},
        "head's earnings entered": H.home("", [A(6000, 3000)], two, 6000) | {"extra_unit": {"head_earned": 2000}},
        "exclusion entered": H.home("", [A(6000, 3000)], two, 6000) | {"extra_unit": {"dependent_care_assistance_exclusion": 1000}},
    }
    fed = ["head_earned", "spouse_earned", "min_head_spouse_earned", "dependent_care_assistance_exclusion", "cdcc_relevant_expenses", "cdcc_potential", "cdcc"]
    by_state = {"AR": "ar_federal_cdcc", "MN": "mn_cdcc", "VA": "va_child_dependent_care_expense_deduction", "WI": "wi_childcare_expense_credit_potential", "MA": "ma_dependent_care_credit", "KY": "ky_cdcc_potential",
                }
    def many(h, names, year, second=None):
        s = empty(); place(s, "h", h, year)
        if second: place(s, "z", second, year)
        sim, out = None, {}
        for name in names:
            try:
                sim = sim or Simulation(situation=s)
                out[name] = round(float(sim.calculate(name, year)[0]), 2)
            except Exception as e:  # a new simulation after each stop
                sim, out[name] = None, f"STOP {type(e).__name__}"
        return out
    for year in (2012, 2013, 2014, 2015, 2016):
        for label, h in base.items():
            for agi in (False, True):
                x = h | {"extra_unit": {**h.get("extra_unit", {}), "adjusted_gross_income": 9000}} if agi else h
                for state, names in {"TX": fed, **{k: [v] for k, v in by_state.items()}}.items():
                    for name, v in many(dict(x, state=state), names, year).items():
                        result[f"{year} | {label}{', AGI entered' if agi else ''} | {name}"] = v
        beside = H.home("", [A(5000, farm=300)], two, 6000)
        for name, v in many(beside, fed, year, base["earnings entered 2,500"]).items():
            result[f"{year} | farm 300 beside another home's entered earnings | {name}"] = v
        print(LABEL, year, f"{time.time() - start:.0f} s", flush=True)
if MODE == "count":
    result["extra"] = [values(simulate(rows, year), [name], year)[name] for _, year, name, rows in H.extra()]
    look = ["adjusted_gross_income", "tax_unit_itemizes", "standard_deduction", "itemized_taxable_income_deductions", "taxable_income", "income_tax_before_credits", "excess_advance_ptc_repayment", "cdcc_credit_limit", "cdcc", "income_tax", "state_income_tax"]
    for i in (301, 621):   # two parents in Colorado whose new credit is above the hand amount
        h = H.by_state(2025)[i]
        result[f"look {i}"] = [values(simulate([dict(h, state=s)], 2025), look, 2025) for s in ("CO", "FL")]
json.dump(result, open(OUT, "w"))
print(LABEL, MODE, "done", f"{time.time() - start:.0f} s", flush=True)
