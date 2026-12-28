"""ck_calc.py <core> <tree> <out.json> <plain|alone|fill> <here>: the model's answers for the second reader's homes."""
import collections, json, sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import ck_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
READ = ["is_medicaid_eligible", "medicaid", "medicaid_category"]
GROUPS = {"family": "families", "marital_unit": "marital_units", "tax_unit": "tax_units", "spm_unit": "spm_units", "household": "households", "person": "people"}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def default(v):
    value = v.default_value
    if hasattr(value, "name"):
        return value.name
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value.item() if hasattr(value, "item") else value


# what policyengine.org adds: every plain input that a home leaves out, with its default, for the year
FILL = collections.defaultdict(dict)
if mode == "fill":
    for name, v in SYSTEM.variables.items():
        if not calculated(name) and not name.endswith(("_id", "_weight")):
            FILL[GROUPS[v.entity.key]][name] = default(v)
    print("plain inputs filled:", {k: len(v) for k, v in FILL.items()}, flush=True)


def spread(var, value, year):
    """A year's entry of the care home as its twelve months, so that homes with months and homes with a year can share a run."""
    if not isinstance(value, dict):
        return {str(year): value}
    if var == K.CARE and str(year) in value and mode == "plain":
        return {**{m: v for m, v in value.items() if m != str(year)}, **{f"{year}-{m:02d}": value[str(year)] for m in range(1, 13)}}
    return value


def situation(homes):
    s = {k: {} for k in GROUPS.values()}
    for n, h in enumerate(homes):
        year, tag = h["year"], f"h{n}_"
        for name, p in h["people"].items():
            s["people"][tag + name] = {var: spread(var, value, year) for var, value in p.items()}
        everyone = [tag + p for p in h["people"]]
        for group in ("families", "tax_units", "spm_units"):
            s[group][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {str(year): "PA"}}
        for i, members in enumerate([everyone[:2], *[[p] for p in everyone[2:]]]):
            s["marital_units"][f"{tag}m{i}"] = {"members": members}
        if mode == "fill":
            for plural, names in FILL.items():
                for key, entry in s[plural].items():
                    if key.startswith(tag):
                        for name, value in names.items():
                            entry.setdefault(name, {str(year): value})
    return s


def run(homes):
    year = homes[0]["year"]
    sim = Simulation(situation=situation(homes))
    starts = np.cumsum([0, *[len(h["people"]) for h in homes]])
    columns = {}
    for name in READ:
        v = sim.calculate(name, year)
        columns[name] = [str(x) for x in (v.decode_to_str() if hasattr(v, "decode_to_str") else v)] if name == "medicaid_category" else [round(float(x), 2) for x in np.asarray(v)]
    for name in ("ssi", "pa_ssp"):
        columns[name] = [round(float(x), 2) for x in sum(np.round(np.asarray(sim.calculate(name, f"{year}-{m:02d}")).astype(float), 2) for m in range(1, 13))]
    return [{n: c[starts[i] : starts[i + 1]] for n, c in columns.items()} for i in range(len(homes))]


def tried(homes):
    try:
        return run(homes)
    except Exception as error:  # a stop is a result here
        if len(homes) == 1:
            return [f"STOP {type(error).__name__}: {str(error)[:160]}"]
        return [tried([h])[0] for h in homes]


homes = K.all_homes()
if mode != "plain":
    homes = [h for h in homes if h["kind"] == "hand"]
if mode == "fill":
    homes = [h for h in homes if h["year"] == 2026]
groups = collections.defaultdict(list)
for h in homes:
    names = {n for p in h["people"].values() for n in p if calculated(n)}
    months = tuple(sorted({m for p in h["people"].values() for v in p.values() if isinstance(v, dict) for m in v if len(m) > 4})) if mode == "fill" else ()
    groups[(h["year"], tuple(sorted(names)), months, h["kind"] == "year", h["id"] if mode == "alone" else 0)].append(h)
found = {}
for k in sorted(groups, key=str):
    for h, value in zip(groups[k], tried(groups[k]), strict=True):
        found[h["id"]] = value
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", len(groups), "runs", flush=True)
