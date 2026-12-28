"""iso_calc.py <core folder> <tree> <out.json> <isolation|families> <here>: Maine cash aid of the homes in iso_homes.py, for 2026."""
import collections
import itertools
import json
import multiprocessing
import random
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import iso_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
FILL = {"is_in_secondary_school": False, "is_pregnant": False, "current_pregnancy_month": 0, "own_children_in_household": 0, "parent_1_id": 0, "parent_2_id": 0,
        "is_related_to_head_or_spouse": True, "is_parent_of_filer_or_spouse": False, "me_tanf_expected_delivery_date": "0001-01-01"}
FILL_SPM = {"me_tanf_countable_real_estate_equity": -1, "me_tanf_benefit_receipt_date": "0001-01-01"}


def situation(homes, fill=False):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        t = f"h{n}_"
        spread = lambda p: {k: v if isinstance(v, dict) else {"2026": v} for k, v in p.items() if k in SYSTEM.variables}  # noqa: E731
        for name, p in h["people"].items():
            values = spread(p)
            if fill:
                for k, v in FILL.items():
                    if k in SYSTEM.variables:
                        values.setdefault(k, {"2026": v})
            s["people"][t + name] = values
        everyone = [t + p for p in h["people"]]
        s["families"][t] = {"members": everyone}
        for i, members in enumerate(h["returns"]):
            s["tax_units"][f"{t}{i}"] = {"members": [t + p for p in members]}
        s["spm_units"][t] = {"members": everyone, **spread(h["spm"])}
        if fill:
            for k, v in FILL_SPM.items():
                if k in SYSTEM.variables:
                    s["spm_units"][t].setdefault(k, {"2026": v})
        s["households"][t] = {"members": everyone, "state_code": {"2026": "ME"}}
        pair = [t + p for p in h.get("adults", [])]
        if len(pair) > 1:
            s["marital_units"][t] = {"members": pair}
        for p in everyone:
            if len(pair) < 2 or p not in pair:
                s["marital_units"][p] = {"members": [p]}
    return s


def run(job):
    homes, fill = job
    try:
        values = np.asarray(Simulation(situation=situation(homes, fill)).calculate("me_tanf", 2026))
        return [round(float(v), 2) for v in values]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:160]}"] * len(homes)


def calculated(h):
    """The calculated variables that somebody in the home enters. Homes that enter different ones never share a run (policyengine-core#810)."""
    names = {k for p in h["people"].values() for k in p if k in SYSTEM.variables}
    return tuple(sorted(k for k in names if SYSTEM.variables[k].formulas or getattr(SYSTEM.variables[k], "adds", None)))


def main():
    with multiprocessing.get_context("fork").Pool(4) as pool:
        if mode == "families":
            homes = K.families(1200, 11581)
            groups = collections.defaultdict(list)
            for h in homes:
                groups[calculated(h)].append(h)
            jobs = [group[i : i + 40] for group in groups.values() for i in range(0, len(group), 40)]
            found = {}
            for job, values in zip(jobs, pool.map(run, [(j, False) for j in jobs]), strict=True):
                found.update({str(h["id"]): v for h, v in zip(job, values, strict=True)})
            json.dump(found, open(out, "w"))
            print(mode, len(homes), "homes in", len(jobs), "runs", flush=True)
            return
        names = list(K.ALONE)
        alone = {n: v[0] for n, v in zip(names, pool.map(run, [([K.ALONE[n]], False) for n in names]), strict=True)}
        filled = {n: v[0] for n, v in zip(names, pool.map(run, [([K.ALONE[n]], True) for n in names]), strict=True)}
        r = random.Random(3)
        same = {n: calculated(K.ALONE[n]) for n in names}
        fits = lambda c: len({same[n] for n in c}) == 1 or not any("person_id" in same[n] for n in c)  # noqa: E731
        combos = [c for c in itertools.product(names, repeat=2)]
        combos += [c for a, b in (("month 7 for the year", "month 3 for April"), ("month 0 for the year", "month 3 for April"), ("a month for each month", "month 7 for March")) for n in names for c in ((n, a, b), (a, n, b), (b, a, n))]
        combos += [tuple(r.choices(names, k=3)) for _ in range(400)] + [tuple(r.sample(names, 6)) for _ in range(100)] + [tuple(names), tuple(reversed(names))]
        combos = [c for c in combos if fits(c)]
        moved, tried = collections.defaultdict(list), collections.Counter()
        for c, values in zip(combos, pool.map(run, [([K.ALONE[n] for n in c], False) for c in combos], chunksize=8), strict=True):
            for i, (n, v) in enumerate(zip(c, values, strict=True)):
                tried[n] += 1
                if v != alone[n]:
                    moved[n].append([v, i, c])
        json.dump({"alone": alone, "filled": filled, "moved": moved, "tried": tried, "runs": len(combos)}, open(out, "w"))
        print(mode, len(combos), "runs with two to", len(names), "homes", flush=True)


if __name__ == "__main__":
    main()
