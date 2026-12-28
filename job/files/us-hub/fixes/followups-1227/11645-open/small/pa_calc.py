"""pa_calc.py <core folder> <tree> <out.json> <plain|defaults|alone> <scripts folder>: the model's results for the made-up homes.

Homes that enter a calculated variable, or months of the care home, run apart from the others: such an entry changes what the engine stores for everybody else in the run.
"""
import collections, json, sys, time, traceback

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import pa_homes as H  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
PERSON = ["is_medicaid_eligible", "medicaid", "medicaid_category", "medicaid_group", "ssi", "pa_ssp"]
OTHER = ["aca_ptc", "snap", "household_net_income", "part_d_low_income_subsidy", "msp"]
OTHER = [v for v in OTHER if v in SYSTEM.variables]


OWN_IDS = {f"{a}{b}_id" for a in ("", "person_") for b in ("person", "household", "tax_unit", "family", "spm_unit", "marital_unit")}
ERRORS = []
KEYS = {"people": "person", "families": "family", "marital_units": "marital_unit", "tax_units": "tax_unit", "spm_units": "spm_unit", "households": "household"}


def calculated(name):
    return not SYSTEM.variables[name].is_input_variable()


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for h in homes:
        year, tag = str(h["year"]), f"h{h['id']}_"
        names = [f"{tag}{i}" for i in range(len(h["people"]))]
        for name, v in zip(names, H.typed(h)):
            s["people"][name] = {k: x if isinstance(x, dict) else {year: x} for k, x in v.items()}
        for plural in ("families", "spm_units"):
            s[plural][tag] = {"members": names}
        s["households"][tag] = {"members": names, "state_name": {year: "PA"}}
        for u in sorted(set(h["units"])):
            unit = [n for n, x in zip(names, h["units"]) if x == u]
            s["tax_units"][f"{tag}{u}"] = {"members": unit}
            grown = [n for n in unit if h["people"][names.index(n)]["age"] >= 19]
            for n in [grown] + [[x] for x in unit if x not in grown]:
                s["marital_units"][n[0]] = {"members": n}
    return s


def fill(s, year):
    """What the website does: every plain input that a home leaves out is entered with its default for the year."""
    n = 0
    for plural, units in s.items():
        key = KEYS[plural]
        plain = {}
        for name, v in SYSTEM.variables.items():
            if v.entity.key != key or calculated(name) or str(v.definition_period) not in ("year", "month", "eternity"):
                continue
            if name.endswith("_weight") or name in OWN_IDS:
                continue
            default = getattr(v.default_value, "name", v.default_value)
            if hasattr(v.default_value, "name") or isinstance(default, (int, float, bool)):
                plain[name] = {str(year): default}
        n += len(plain)
        for unit, typed in units.items():
            units[unit] = {**plain, **typed}
    return n


def run(homes, found):
    year = homes[0]["year"]
    s = situation(homes)
    filled = fill(s, year) if mode == "defaults" else 0
    sim = Simulation(situation=s)
    for var in PERSON + OTHER:
        try:
            values = sim.calculate(var, year)
        except Exception as e:
            ERRORS.append((var, year, repr(e)[:200]))
            continue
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
ODD = set()
for h in homes:
    names = {k for v in H.typed(h) for k in v}
    kind = ("months", h["move"]) if h["move"] > 1 else ("costs entered", 0) if h["how"] == "costs" else ("year", 0)
    # Wages and Social Security are calculated variables too, but without an entry both are 0 for these homes.
    ODD.update(k for k in names if calculated(k))
    groups[(h["year"], kind, h["id"] if mode == "alone" else 0)].append(h)
found, filled = {}, set()
started = time.time()
for key in sorted(groups):
    try:
        filled.add(run(groups[key], found))
    except Exception:
        ERRORS.append((key, traceback.format_exc()[-700:]))
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", len(groups), "runs; plain inputs filled with their default:", sorted(filled), "| calculated variables that the homes enter:", sorted(ODD), f"| {time.time() - started:.0f} s", flush=True)
for e in ERRORS[:6]:
    print("ERROR", *e, flush=True)
print(len(ERRORS), "errors", flush=True)
