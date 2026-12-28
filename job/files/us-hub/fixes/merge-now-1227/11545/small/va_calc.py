"""va_calc.py <core folder> <tree> <out.json> <mode> <part> <of> <here>: the model's answers for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs: another home before each home, and that one enters is_parent. defaults: everybody has the defaults of the plain inputs entered,
as on the website. single: 700 homes and more, each alone in a run of its own. Homes that enter different calculated variables never share a run.
"""

import collections
import json
import sys

core, tree, out, mode, part, of, here = sys.argv[1:8]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import va_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {K.HOURS: 0, K.SS: 0, K.CARE: 0, K.COUNT: 0, K.INCAPABLE: False, K.STUDENT: False, "parent_1_id": 0, "parent_2_id": 0, "is_disabled": False, "is_related_to_head_or_spouse": True,
        K.PAYER: 0, K.BILL: -1, K.MONTH_HOURS: -1, "child_support_received": 0, "va_tanf_authorized_placement": False}


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


NEW = [n for n in (K.PAYER, K.BILL, K.MONTH_HOURS) if n in SYSTEM.variables]  # main doesn't have them


def key(h):
    return h["year"], tuple(sorted({n for p in h["people"].values() for n in p if n in SYSTEM.variables and calculated(n)}))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        names = list(h["people"])
        for name, p in h["people"].items():
            values = {var: value if isinstance(value, dict) else {year: value} for var, value in p.items() if var in SYSTEM.variables}
            if mode == "defaults":
                for var, value in FILL.items():
                    if var in SYSTEM.variables and not calculated(var):
                        values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in names]
        s["families"][tag] = {"members": everyone}
        s["spm_units"][tag] = {"members": everyone, "childcare_expenses": {year: h["care"]}}
        s["households"][tag] = {"members": everyone, "state_code": {year: "VA"}, "county_str": {year: K.COUNTY[h["group"]]}}
        for ret in sorted(set(h["returns"])):
            s["tax_units"][f"{tag}r{ret}"] = {"members": [tag + p for p, r in zip(names, h["returns"]) if r == ret]}
        for i, (p, pair) in enumerate(zip(names, h["pairs"])):
            s["marital_units"].setdefault(f"{tag}m{pair or 'x' + str(i)}", {"members": []})["members"].append(tag + p)
    return s


def run(homes, take):
    try:
        year = homes[0]["year"]
        sim = Simulation(situation=situation(homes))
        months = [f"{year}-{m:02d}" for m in range(1, 13)]
        care = [np.asarray(sim.calculate("va_tanf_childcare_deduction", m), dtype=float) for m in months]
        grant = [np.asarray(sim.calculate("va_tanf", m), dtype=float) for m in months]
        columns = {"care": np.sum(care, 0), "january": care[0], "tanf": np.sum(grant, 0)}
        if mode == "plain":
            columns["snap"] = np.asarray(sim.calculate("snap", year), dtype=float)
        assert all(len(c) == len(homes) for c in columns.values())
        return [{n: round(float(c[i]), 2) for n, c in columns.items()} for i in take]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:200]}"] * len(take)


homes = K.all_homes()
found, count = {}, 0
if mode == "single":
    first = [h for h in homes if h["ordinary"]]
    rest = [h for h in homes if not h["ordinary"]]
    homes = (first[:480] + rest[:240])[int(part) :: int(of)]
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
            batch = [x for i, h in enumerate(groups[k]) for x in (K.neighbours(h["year"])[i % 3], h)]
            take = range(1, len(batch), 2)
        for h, value in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = value
        count += 1
        print(k, len(groups[k]), flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", "new inputs:", len(NEW), flush=True)
