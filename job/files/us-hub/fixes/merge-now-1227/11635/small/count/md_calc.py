"""md_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single> <here>: the model's cash aid for the year for the made-up homes.

plain: one simulation a year; every calculated variable that any home enters is entered for everybody, because the engine empties it for homes that leave it out. pairs: the same, with another household
before each home. defaults: every plain entry stored too, as the website does. single: every named home and one drawn home in twenty alone, with only its own entries."""
import json, sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import md_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
year_sum = lambda cents: round(cents * 12 / 100, 2)  # noqa: E731
PEOPLE = {
    "immigration_status": lambda p: "UNDOCUMENTED" if p["undocumented"] else "CITIZEN",
    "ssi": lambda p: 3600 if p["ssi"] else 0,
    "employment_income_before_lsr": lambda p: p["wage"] * 52 / 100,
    "self_employment_income_before_lsr": lambda p: p["business"] * 52 / 100,
    "taxable_pension_income": lambda p: year_sum(p["pension"]),
    "child_support_received": lambda p: year_sum(p["received"]),
    "child_support_expense": lambda p: year_sum(p["paid"]),
    "is_pregnant": lambda p: p["pregnant"],
    "is_in_secondary_school": lambda p: p["student"],
    "is_incapable_of_self_care": lambda p: p["incapable"],
    "care_expenses": lambda p: year_sum(p["adult_care"]),
    "monthly_hours_worked": lambda p: p["hours"],
}
UNIT = {"is_tanf_enrolled": lambda h: h["enrolled"], "childcare_expenses": lambda h: year_sum(h["care"])}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


FORMULA = {name for name in [*PEOPLE, *UNIT] if calculated(name)}


def entries(source, x, year):
    values = {name: rule(x) for name, rule in source.items()}
    keep = lambda name, value: value not in (0, False, "CITIZEN") or mode == "defaults" or (mode != "single" and name in FORMULA)  # noqa: E731
    return {name: {year: value} for name, value in values.items() if keep(name, value)}


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        for name, p in h["people"].items():
            s["people"][tag + name] = {"age": {year: p["age"]}, **entries(PEOPLE, p, year)}
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["tax_units"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "MD"}}
        s["spm_units"][tag] = {"members": everyone, **entries(UNIT, h, year)}
        adults = [tag + p for p in h["people"] if p.startswith("adult")]
        s["marital_units"][tag] = {"members": adults}
        for p in everyone:
            if p not in adults:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take):
    year = homes[0]["year"]
    try:
        sim = Simulation(situation=situation(homes))
        values = sum(np.asarray(sim.calculate("md_tca", f"{year}-{m:02d}"), dtype=np.float64) for m in range(1, 13))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:200]}"] * len(take)
    assert len(values) == len(homes)
    return [round(float(values[i]), 2) for i in take]


def neighbours(year):
    U = {"undocumented": True}
    P = K.person
    return [
        K.home("n", year, {"adult0": P(35, **U, received=77300, paid=5000), "child0": P(5, ssi=True), "child1": P(8)}, True),
        K.home("n", year, {"adult0": P(35, wage=20000, hours=120, pregnant=True, paid=10050), "child0": P(5, **U)}, False, 15000),
        K.home("n", year, {"adult0": P(35, pension=10000), "child0": P(5, **U)}, True),
    ]


homes, found = K.all_homes(), {}
if mode == "single":
    named = [h for h in homes if h["kind"] == "named"]
    for h in named + [h for h in homes if h["kind"] != "named"][::20]:
        found[h["id"]] = run([h], [0])[0]
else:
    for year in (2025, 2026):
        batch = [h for h in homes if h["year"] == year]
        full, take = batch, range(len(batch))
        if mode == "pairs":
            full = [x for i, h in enumerate(batch) for x in (neighbours(year)[i % 3], h)]
            take = range(1, len(full), 2)
        for h, value in zip(batch, run(full, take), strict=True):
            found[h["id"]] = value
json.dump(found, open(out, "w"))
print(mode, len(found), "homes; calculated entries given to everybody:", sorted(FORMULA) if mode != "single" else "none", flush=True)
