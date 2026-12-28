"""Work out Virginia's cash aid for a few made-up homes: as entered, with the three new entries at their yearly defaults, and with every blank entry filled the way the web service does."""
import copy, json, sys
from enum import Enum
from policyengine_us import Simulation, CountryTaxBenefitSystem
SYS = CountryTaxBenefitSystem()
PLURAL = {e.key: e.plural for e in SYS.entities}
NEW = ("va_tanf_dependent_care_expenses", "va_tanf_dependent_care_monthly_hours", "va_tanf_dependent_care_payer_id")


def fill(home, year, names=None):
    n = 0
    for v in SYS.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable():
            continue
        if names and v.name not in names:
            continue
        if "_data_year" in v.name:  # the model refuses these beside filled calendar years
            continue
        if v.value_type is Enum:
            d = v.default_value.name
        elif isinstance(v.default_value, (int, float, bool)):
            d = v.default_value
        else:
            continue
        for ent in home.get(PLURAL[v.entity.key], {}).values():
            if v.name not in ent:
                ent[v.name] = {year: d}
                n += 1
    return n


def home(year, people, unit, couples=(), claims=None):
    names = list(people)
    single = [n for n in names if not any(n in c for c in couples)]
    claims = claims or [names]
    return {
        "people": {n: {k: (x if isinstance(x, dict) else {year: x}) for k, x in p.items()} for n, p in people.items()},
        "families": {"f": {"members": names}},
        "marital_units": {**{f"m{i}": {"members": list(c)} for i, c in enumerate(couples)}, **{f"s{n}": {"members": [n]} for n in single}},
        "tax_units": {f"t{i}": {"members": list(c)} for i, c in enumerate(claims)},
        "spm_units": {"u": {"members": names, **{k: {year: x} for k, x in unit.items()}}},
        "households": {"h": {"members": names, "state_code": {year: "VA"}, "county_str": {year: "ARLINGTON_COUNTY_VA"}}},
    }


def w(age, pay, hours, **more):
    return {"age": age, "employment_income_before_lsr": pay, "weekly_hours_worked_before_lsr": hours, **more}


KID = {"age": 5, "is_tax_unit_dependent": True}
CARE = {"childcare_expenses": 2100}
AB = (("a", "b"),)
HOMES = {
    "parent 40 h, $800 a month, child 5, care $175": ({"a": w(30, 9600, 40), "c": KID}, CARE, (), None),
    "parent 12 h, $800 a month, child 5, care $175": ({"a": w(30, 9600, 12), "c": KID}, CARE, (), None),
    "parent, hours not entered, $800 a month, child 5, care $175": ({"a": {"age": 30, "employment_income_before_lsr": 9600}, "c": KID}, CARE, (), None),
    "parent 40 h, $800 a month, child 5, care $175 entered on the child": ({"a": w(30, 9600, 40), "c": {**KID, "pre_subsidy_childcare_expenses": 2100}}, {}, (), None),
    "parent 40 h, child 1, care $200": ({"a": w(30, 9600, 40), "c": {**KID, "age": 1}}, {"childcare_expenses": 2400}, (), None),
    "couple 40 h ($700) and 12 h ($200), child 5, care $175": ({"a": w(30, 8400, 40), "b": w(30, 2400, 12), "c": KID}, CARE, AB, None),
    "couple 40 h ($700) and no work, child 5, care $175": ({"a": w(30, 8400, 40), "b": {"age": 30}, "c": KID}, CARE, AB, None),
    "couple 40 h and 40 h, child 5, care $175": ({"a": w(30, 5400, 40), "b": w(30, 5400, 40), "c": KID}, CARE, AB, None),
    "couple 12 h and 12 h, child 5, care $175": ({"a": w(30, 5400, 12), "b": w(30, 5400, 12), "c": KID}, CARE, AB, None),
    "mother 40 h, her adult daughter 19 with 10 h, child 5, care $175, one return": ({"a": w(40, 8400, 40), "b": w(19, 2400, 10, is_tax_unit_dependent=False), "c": KID}, CARE, (), None),
    "mother 40 h, grandmother 60 with 10 h on her own return, child 5, care $175": ({"a": w(30, 8400, 40), "b": w(60, 2400, 10, is_tax_unit_dependent=False), "c": KID}, CARE, (), [["a", "c"], ["b"]]),
    "mother 40 h, son 16 with 10 h, child 5, care $175": ({"a": w(40, 8400, 40), "b": w(16, 2400, 10, is_tax_unit_dependent=True), "c": KID}, CARE, (), None),
    "parent 40 h, incapacitated spouse with $175 care, child 5 with $175 care": ({"a": w(30, 9600, 40), "b": {"age": 32, "is_incapable_of_self_care": True, "care_expenses": 2100}, "c": KID}, CARE, AB, None),
}
year = "2026"
for label, (people, unit, couples, claims) in HOMES.items():
    row = {}
    for how in ("as entered", "new entries at their defaults", "blanks filled"):
        h = home(year, copy.deepcopy(people), unit, couples, claims)
        if how == "blanks filled":
            count = fill(h, year)
        elif how != "as entered":
            fill(h, year, NEW)
        try:
            s = Simulation(situation=h)
            row[how] = [round(float(s.calculate("va_tanf", year)[0]), 2), round(float(s.calculate("va_tanf_childcare_deduction", f"{year}-01")[0]), 2)]
            if how != "as entered" and NEW[0] in SYS.variables:
                row["cost read"] = round(float(s.calculate(NEW[0], f"{year}-01")[0]), 4)
        except Exception as error:
            row[how] = f"STOPS {type(error).__name__}: {str(error)[-160:]}"
    print("ROW", sys.argv[1], label, json.dumps(row), flush=True)
print("filled entries in the last home:", count)
