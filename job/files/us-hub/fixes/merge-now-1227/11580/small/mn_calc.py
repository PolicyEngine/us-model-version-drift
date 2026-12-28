"""mn_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single|duo|months> <here>: the model's yearly Maine cash aid for the made-up homes.

plain: homes with the same kinds of entries share a run. pairs: the same with another household before each home. defaults: every plain input that a home leaves out gets its default,
as on the website. single: each home alone in a run. duo: one other household before it, each of four kinds. months: countable income in single months around the starts of the rules.
Homes that enter different calculated variables never share a run in plain, because one entry of a calculated variable empties it for every other home.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import mn_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {K.COMP: 0, K.GIFT: 0, K.MONTHLY: 0, K.LUMP: 0, K.HELD: 0, K.SCHOOL: False, K.PART: False, "is_full_time_college_student": False, K.HOURS: 0, "own_children_in_household": 0,
        "parent_1_id": 0, "parent_2_id": 0, "is_pregnant": False, "bank_account_assets": 0}


def known(name):
    return name in SYSTEM.variables


def calculated(name):
    v = SYSTEM.variables[name]
    return bool(v.formulas or getattr(v, "adds", None) or getattr(v, "subtracts", None))


def key(h):
    names = set()
    for p in h["people"].values():
        for name, value in p.items():
            if known(name) and (calculated(name) or isinstance(value, dict)):
                names.add(name + (" " + "/".join(sorted({k if len(k) == 4 else k[5:] if len(value) < 12 else "month" for k in value})) if isinstance(value, dict) else ""))
    return (h["year"], tuple(sorted(names)))


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        year, tag = str(h["year"]), f"h{n}_"
        for name, p in h["people"].items():
            values = {var: value if isinstance(value, dict) else {year: value} for var, value in p.items() if known(var)}
            if mode == "defaults":
                for var, value in FILL.items():
                    if known(var):
                        assert not calculated(var), var
                        values.setdefault(var, {year: value})
            s["people"][tag + name] = values
        everyone = [tag + p for p in h["people"]]
        s["families"][tag] = {"members": everyone}
        s["households"][tag] = {"members": everyone, "state_code": {year: "ME"}}
        for i, members in enumerate(h["returns"]):
            s["tax_units"][f"{tag}t{i}"] = {"members": [tag + p for p in members]}
        for i, members in enumerate(h["units"]):
            s["spm_units"][f"{tag}s{i}"] = {"members": [tag + p for p in members]}
        paired = {p for c in h["couples"] for p in c}
        for i, members in enumerate([*h["couples"], *[[p] for p in h["people"] if p not in paired]]):
            s["marital_units"][f"{tag}m{i}"] = {"members": [tag + p for p in members]}
    return s


def run(homes, take):
    """The yearly amount of each home in `take` (positions), or the error that stopped the run."""
    try:
        values = np.asarray(Simulation(situation=situation(homes)).calculate("me_tanf", homes[0]["year"]))
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(take)
    assert len(values) == len(homes)
    return [round(float(values[i]), 2) for i in take]


homes = K.all_homes()
found, count = {}, 0
if mode == "months":
    for words, people, months, year in K.month_homes():
        h = dict(year=year, people=people, returns=[list(people)], units=[list(people)], couples=[])
        sim = Simulation(situation=situation([h]))
        found[f"{words}: {', '.join(months)}"] = [round(float(sim.calculate("me_tanf_countable_income", m)[0]), 2) for m in months]
        count += 1
elif mode in ("single", "duo"):
    homes = [h for h in homes if h["kind"] != "random"] + [h for h in homes if h["kind"] == "random"][::25]
    for h in homes:
        if mode == "single":
            found[h["id"]] = run([h], [0])[0]
        else:
            others = K.neighbours(h["year"])
            use = others if h["kind"] != "random" else [others[h["id"] // 25 % 4]]
            found[h["id"]] = {o["kind"]: run([o, h], [1])[0] for o in use}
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
        if mode == "plain":
            print(len(groups[k]), k, flush=True)
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes in", count, "runs", flush=True)
