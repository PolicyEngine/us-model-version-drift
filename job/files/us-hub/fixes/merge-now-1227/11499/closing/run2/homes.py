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


FOSTER = {"id_tafi_child_only_recipient": True, "id_tafi_receives_foster_care_payment": True}
HOMES = {
    "parent 35, child 8": ({"a": {"age": 35}, "c": {"age": 8}}, ()),
    "parent 35, children 4 and 9, $400 a month in wages": ({"a": {"age": 35, "employment_income": 4800}, "b": {"age": 4}, "c": {"age": 9}}, ()),
    "parent 17, baby": ({"a": {"age": 17}, "c": {"age": 0}}, ()),
    "couple 17 and 17, baby": ({"a": {"age": 17}, "b": {"age": 17}, "c": {"age": 0}}, (("a", "b"),)),
    "sibling 10, baby": ({"a": {"age": 10}, "c": {"age": 0}}, ()),
    "sister 17, brother 3": ({"a": {"age": 17}, "c": {"age": 3}}, ()),
    "aunt 45 with $6,100, foster child 9 alone": ({"a": {"age": 45, "bank_account_assets": 6100}, "c": {"age": 9, **FOSTER}}, ()),
    "aunt 45, own child 8, foster child 9 alone": ({"a": {"age": 45}, "b": {"age": 8}, "c": {"age": 9, **FOSTER}}, ()),
    "mother 30, child 8, grandmother 66 with $53 AABD": ({"a": {"age": 30}, "c": {"age": 8}, "g": {"age": 66, "id_aabd": 636}}, ()),
}
for year in ("2021", "2025", "2026"):
    for label, (people, couples) in HOMES.items():
        row = {}
        for how in ("as entered", "blanks filled"):
            h = home(year, {n: {k: x for k, x in p.items() if k in SYS.variables} for n, p in people.items()}, couples)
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
