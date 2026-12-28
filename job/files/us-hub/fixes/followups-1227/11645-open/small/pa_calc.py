"""pa_calc.py <core folder> <tree> <out.json> <plain|defaults|alone> <scripts folder>: the model's results for the made-up homes.

Homes that enter a calculated variable, or months of the care home, run apart from the others: such an entry changes what the engine stores for everybody else in the run.
"""
import collections, json, sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import pa_homes as H  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
PERSON = ["is_medicaid_eligible", "medicaid", "medicaid_category", "medicaid_group", "ssi", "pa_ssp"]
OTHER = ["aca_ptc", "snap", "household_net_income", "part_d_low_income_subsidy", "msp"]
OTHER = [v for v in OTHER if v in SYSTEM.variables]


SKIPPED = {}


def calculated(name):
    return not SYSTEM.variables[name].is_input_variable()


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for h in homes:
        year, tag = str(h["year"]), f"h{h['id']}_"
        names = [f"{tag}{i}" for i in range(len(h["people"]))]
        for name, v in zip(names, H.typed(h)):
            s["people"][name] = {k: x if isinstance(x, dict) else {year: x} for k, x in v.items()}
        state = "state_name" if mode == "defaults" else "state_code"
        for plural in ("families", "spm_units"):
            s[plural][tag] = {"members": names}
        s["households"][tag] = {"members": names, state: {year: "PA"}}
        for u in sorted(set(h["units"])):
            unit = [n for n, x in zip(names, h["units"]) if x == u]
            s["tax_units"][f"{tag}{u}"] = {"members": unit}
            grown = [n for n in unit if h["people"][names.index(n)]["age"] >= 19]
            for n in [grown] + [[x] for x in unit if x not in grown]:
                s["marital_units"][n[0]] = {"members": n}
    return s


def fill(sim, s, year):
    """What the website does: every plain input that a home leaves out holds its default for the year."""
    typed = {k for plural in s.values() for x in plural.values() for k in x}
    n = 0
    for name, v in SYSTEM.variables.items():
        if name in typed or calculated(name) or name.endswith("_id") or name.endswith("_weight") or str(v.definition_period).lower() not in ("year", "month", "eternity"):
            continue
        if len(sim.get_holder(name).get_known_periods()):
            continue   # filled from an entry when the simulation was built, as the wages are
        size = sim.populations[v.entity.key].count
        default = v.default_value
        default = default.name if hasattr(default, "name") else default
        try:
            sim.set_input(name, year, np.full(size, default))
            n += 1
        except Exception as e:
            SKIPPED[name] = repr(e)[:80]
    return n


def run(homes, found):
    year = homes[0]["year"]
    s = situation(homes)
    sim = Simulation(situation=s)
    filled = fill(sim, s, year) if mode == "defaults" else 0
    for var in PERSON + OTHER:
        values = sim.calculate(var, year)
        values = values.decode_to_str() if hasattr(values, "decode_to_str") else np.asarray(values)
        plural = SYSTEM.variables[var].entity.plural
        ids = list(s[plural])
        assert len(ids) == len(values), (var, len(ids), len(values))
        for i, x in zip(ids, values):
            key = i if plural == "people" else i.split("_")[0]
            x = str(x) if isinstance(x, (str, np.str_)) else float(x)
            if plural == "people":
                found[f"{key}|{var}"] = x
            else:
                found[f"{key}|{var}"] = found.get(f"{key}|{var}", 0) + x
    return filled


homes = H.all_homes()
if mode == "alone":
    rest = [h for h in homes if h["set"] != "named"]
    homes = [h for h in homes if h["set"] == "named"] + rest[::60]
groups = collections.defaultdict(list)
for h in homes:
    names = {k for v in H.typed(h) for k in v}
    kind = ("months", h["move"]) if h["move"] > 1 else ("costs entered", 0) if h["how"] == "costs" else ("year", 0)
    odd = {k for k in names if calculated(k)} - {"age", "employment_income", "medicaid_medically_needy_medical_expenses"}
    assert not odd, odd   # everybody enters an age, and without an entry the wages are 0 as well
    groups[(h["year"], kind, h["id"] if mode == "alone" else 0)].append(h)
found, filled = {}, set()
for key in sorted(groups):
    filled.add(run(groups[key], found))
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", len(groups), "runs; plain inputs filled with their default:", sorted(filled), "not filled:", SKIPPED, flush=True)
