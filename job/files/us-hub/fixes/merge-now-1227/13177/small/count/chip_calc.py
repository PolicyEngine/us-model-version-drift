"""chip_calc.py <core folder> <tree> <out.json> <plain|pairs|single|defaults> <here>: the model's separate CHIP for the made-up homes.

plain: homes of one year with the same kinds of entries share a run. pairs: the same with another household before each home. single: each home alone (homes with a name and every 24th other).
defaults: homes with a name, with the website's defaults for blank entries. Homes that enter different calculated variables never share a run."""
import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import chip_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {"has_esi": False, "takes_up_chip_if_eligible": True, "is_pregnant": False, "medicaid_transitional_coverage_months": 0, "has_health_coverage_other_than_chip": False, "is_disabled": False,
        "takes_up_medicaid_if_eligible": True, "employment_income": 0, "self_employment_income": 0, "immigration_status": "CITIZEN"}
PERSON = ["chip", "chip_gross", "chip_federal_cost", "chip_state_cost", "is_chip_eligible", "medicaid"]
GROUP = ["household_net_income", "household_net_income_including_health_benefits", "healthcare_benefit_value", "snap", "chip_premium", "aca_ptc"]


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = {n for p in [*h["people"].values(), h["place"]] for n in p if n not in ("state_code",) and calculated(n)}
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        for name, p in h["people"].items():
            values = {var: {year: value} for var, value in p.items()}
            if mode == "defaults":
                for var, value in FILL.items():
                    values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["spm_units"][tag] = {"members": everyone}
        for unit, members in h["units"].items():
            s["tax_units"][tag + unit] = {"members": [tag + p for p in members]}
        s["households"][tag] = {"members": everyone, **{var: {year: value} for var, value in h["place"].items()}}
        adults = [tag + p for p in h["people"] if p.startswith("adult")]
        s["marital_units"][tag] = {"members": adults}
        for p in everyone:
            if p not in adults:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(homes, take):
    """For each home in `take`: the amounts for the whole home."""
    year = homes[0]["year"]
    try:
        sim = Simulation(situation=situation(homes))
        values = {v: np.asarray(sim.calculate(v, year, map_to="household"), dtype=np.float64) for v in PERSON + GROUP}
    except Exception as error:  # a stop is a result here
        return [{"stop": f"{type(error).__name__}: {str(error)[:200]}"}] * len(take)
    assert all(len(v) == len(homes) for v in values.values())
    return [{k: round(float(v[i]), 3) for k, v in values.items()} for i in take]


homes, found, count = K.all_homes(), {}, 0
unknown = [h for h in homes if any(n not in SYSTEM.variables for p in [*h["people"].values(), h["place"]] for n in p)]  # an older commit may not know an entry: those homes are left out there
for h in unknown:
    found[h["id"]] = {"left out": 1}
homes = [h for h in homes if h["id"] not in found]
print(tree, mode, "homes left out because an entry doesn't exist there:", len(unknown), flush=True)
if mode in ("single", "defaults"):
    homes = [h for h in homes if h["kind"] == "named" or mode == "single" and h["id"] % 24 == 0]
if mode == "single":
    for h in homes:
        found[h["id"]] = run([h], [0])[0]
        count += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for k in sorted(groups):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            others = K.neighbours(k[0])
            if k[1]:  # the others enter the same calculated variables
                others = [{**o, "place": {**o["place"], "county": {"TX": "DALLAS_COUNTY_TX", "MD": "BALTIMORE_COUNTY_MD", "OH": "FRANKLIN_COUNTY_OH", "KY": "FAYETTE_COUNTY_KY", "NY": "ERIE_COUNTY_NY"}[o["state"]]}} for o in others]
            batch = [x for i, h in enumerate(groups[k]) for x in (others[i % 5], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
