"""Work out Idaho's cash aid for a few made-up homes, once as entered and once with every blank entry filled the way the web service does."""
import copy, json, sys
from enum import Enum
import policyengine_us
from policyengine_us import Simulation, CountryTaxBenefitSystem
SYS = CountryTaxBenefitSystem()
PLURAL = {e.key: e.plural for e in SYS.entities}


def fill(home, year):
    n = 0
    for v in SYS.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable():
            continue
        if "_data_year" in v.name:  # the model refuses these beside filled calendar years, on main too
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


def home(year, people, couples=()):
    names = list(people)
    single = [n for n in names if not any(n in c for c in couples)]
    adults = names
    return {
        "people": {n: {k: {year: x} for k, x in p.items()} for n, p in people.items()},
        "families": {"f": {"members": names}},
        "marital_units": {**{f"m{i}": {"members": list(c)} for i, c in enumerate(couples)}, **{f"s{n}": {"members": [n]} for n in single}},
        "tax_units": {"t": {"members": names}},
        "spm_units": {"u": {"members": names}},
        "households": {"h": {"members": names, "state_code": {year: "ID"}}},
    }


HOMES = {
    "parent 35, child 8, no income": ({"a": {"age": 35}, "c": {"age": 8}}, ()),
    "parent 35, children 4 and 9, $400 a month in wages": ({"a": {"age": 35, "employment_income": 4800}, "b": {"age": 4}, "c": {"age": 9}}, ()),
    "couple 35 and 36, child 8, no income": ({"a": {"age": 35}, "b": {"age": 36}, "c": {"age": 8}}, (("a", "b"),)),
    "grandmother 66, grandchild 8, no income": ({"a": {"age": 66}, "c": {"age": 8}}, ()),
    "parent 39, student 18": ({"a": {"age": 39}, "c": {"age": 18, "is_in_secondary_school": True}}, ()),
    "parent 17, baby": ({"a": {"age": 17}, "c": {"age": 0}}, ()),
    "couple 17 and 17, baby": ({"a": {"age": 17}, "b": {"age": 17}, "c": {"age": 0}}, (("a", "b"),)),
    "parent 35, child 8, $5,100 in the bank": ({"a": {"age": 35, "bank_account_assets": 5100}, "c": {"age": 8}}, ()),
}
for year in ("2025", "2026"):
    for label, (people, couples) in HOMES.items():
        row = {}
        for how in ("as entered", "blanks filled"):
            h = home(year, copy.deepcopy(people), couples)
            if how == "blanks filled":
                count = fill(h, year)
            try:
                s = Simulation(situation=h)
                row[how] = round(float(s.calculate("id_tafi", year)[0]), 2)
                if how == "blanks filled" and "id_tafi_age" in SYS.variables:
                    row["age read"] = round(float(s.calculate("id_tafi_age", f"{year}-08")[0]), 2)
            except Exception as error:
                row[how] = f"STOPS {type(error).__name__}: {str(error)[-160:]}"
        print("ROW", sys.argv[1], year, label, json.dumps(row), flush=True)
print("filled entries in the last home:", count)
