"""nd_calc.py <core folder> <tree> <out.json> <plain|pairs|defaults|single|named> <here>: the model's yearly amounts for the made-up homes.

plain: homes that enter the same calculated variables share a run. pairs: the same with another household, which gives the other answer about CCAP, before each home.
defaults: every blank answer holds the stored default for the year, as the website sends it. single: each home alone. named: each named home alone, and again between two others.
"""
import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import nd_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
flag = SYSTEM.variables.get(K.FLAG)
OLD = flag is not None and flag.value_type is bool  # the earlier commit: true or false
COLS = ["nd_tanf", "child_care_subsidies", "childcare_expenses", "snap"]
MORE = ["household_benefits", "head_start", "early_head_start", "wic", "household_net_income", "nd_ccap", "snap_dependent_care_deduction"]


def situation(homes):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        y, tag = str(h["year"]), f"h{n}_"
        people = {"parent": {"age": {y: h["age"]}, "employment_income_before_lsr": {y: h["wages"] * 12}}}
        if h["other"]:
            people["parent"]["miscellaneous_income"] = {y: round(h["other"] * 12, 2)}
        if h["caretakers"] == 2:
            people["parent2"] = {"age": {y: 40}, "is_disabled": {y: True}}
        for i, age in enumerate(h["kids"]):
            people[f"kid{i}"] = {"age": {y: age}}
            if h["bill"]:
                people[f"kid{i}"].update({"nd_ccap_provider_type": {y: "CENTER"}, "childcare_hours_per_week": {y: 20}})
        for name, extra in h["more"].items():
            people[name].update(extra)
        names = [tag + p for p in people]
        s["people"].update({tag + p: v for p, v in people.items()})
        unit = {"members": names}
        if h["bill"]:
            unit["spm_unit_pre_subsidy_childcare_expenses"] = {y: h["bill"] * 12}
        if h["care"]:
            unit["nd_tanf_work_child_care_expenses"] = {f"{y}-{m:02}": v for m, v in h["care"].items()}
        if flag is not None:
            answer = {f"{y}-{m:02}": (v == "PAYS") if OLD else v for m, v in h["answer"].items()}
            if len(answer) == 12:  # a yearly entry for a whole year
                answer = {y: next(iter(answer.values()))}
            if mode == "defaults" and not answer:
                answer = {y: "NOT_STATED"}
            if answer:
                unit[K.FLAG] = answer
        unit.update({k: v for k, v in h["unit"].items() if k in SYSTEM.variables})
        s["spm_units"][tag] = unit
        for kind in ("families", "tax_units"):
            s[kind][tag] = {"members": names}
        s["households"][tag] = {"members": names, "state_code": {y: "ND"}}
        adults = [x for x in names if "parent" in x]
        s["marital_units"][tag] = {"members": adults}
        for x in names:
            if x not in adults:
                s["marital_units"][x] = {"members": [x]}
    return s


def run(homes, take, columns=COLS):
    """The yearly amounts of the homes in `take` (positions), or the error that stopped the run."""
    try:
        sim, year = Simulation(situation=situation(homes)), homes[0]["year"]
        got = {}
        for c in columns:
            v = np.asarray(sim.calculate(c, year), dtype=float) if SYSTEM.variables[c].entity.key == "spm_unit" else np.asarray(sim.calculate(c, year, map_to="spm_unit"), dtype=float)
            assert len(v) == len(homes), c
            got[c] = v
        return [{c: round(float(v[i]), 2) for c, v in got.items()} for i in take]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {' '.join(str(error).split())[:200]}"] * len(take)


homes, found, runs = K.all_homes(), {}, 0
if mode == "named":
    for h in (x for x in homes if x["kind"] == "named"):
        found[h["id"]] = run([h], [0], COLS + MORE)[0]
        found[f"{h['id']} between"] = run([K.neighbour(h), h, K.neighbour(h)], [1])[0]
        runs += 2
elif mode == "single":
    for h in homes:
        if h["kind"] != "named" and h["id"] % 18 == 0:
            found[h["id"]] = run([h], [0])[0]
            runs += 1
else:
    groups = collections.defaultdict(list)
    for h in homes:
        if h["kind"] != "named":
            # On the earlier commit an answer is a calculated variable: apart in "plain", so that no home gets another one's.
            groups[h["year"], bool(h["bill"]), bool(h["care"]), OLD and mode == "plain" and tuple(h["answer"])].append(h)
    for k in sorted(groups, key=str):
        batch, take = groups[k], range(len(groups[k]))
        if mode == "pairs":
            # The other household enters the same calculated variables: hours of care only beside a bill.
            batch = [x for h in groups[k] for x in ({**K.neighbour(h), "bill": 130 if h["bill"] else 0}, h)]
            take = range(1, len(batch), 2)
        for h, v in zip(groups[k], run(batch, take), strict=True):
            found[h["id"]] = v
        runs += 1
json.dump(found, open(out, "w"))
print(mode, len(found), "results in", runs, "runs", "| answer is", "missing" if flag is None else flag.value_type.__name__, flush=True)
