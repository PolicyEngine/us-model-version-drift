"""de_calc.py <core folder> <tree> <out.json> <homes|rest> <here>: the model's Delaware TANF grant for the made-up homes.

homes: each home alone and behind each of five other families. Homes with the same entered variables share a run, with the same months for wages and the month of the cycle, and apart if a month before 2011 is entered, so no home meets an entry that its own run wouldn't hold.
rest: a sample with one home for each run, the website's default for reported receipt, the homes with a name, and one month of assistance entered for each month from 2005 to 2012.
"""

import collections
import json
import sys

core, tree, out, mode, here = sys.argv[1:6]
sys.path[:0] = [core, tree, here]
import numpy as np  # noqa: E402

import de_homes as K  # noqa: E402
from policyengine_us import CountryTaxBenefitSystem, Simulation  # noqa: E402

SYSTEM = CountryTaxBenefitSystem()
YEARS = [str(y) for y in range(2009, 2027)]
KNOWN = set(SYSTEM.variables)  # main has no entry for a suspended or a denied month


def key(h):
    names = {n for u in (h["unit"], *h["people"].values()) for n in u if n != "age"}
    months = {(n, m) for p in h["people"].values() for n in (K.RECORD, K.WAGES) for m in p.get(n, ())}
    return h["year"], h["kind"].startswith("a month before"), tuple(sorted(names)), tuple(sorted(months))


def situation(families):
    s = {k: {} for k in ("people", "families", "tax_units", "spm_units", "households")}
    for n, (people, unit) in enumerate(families):
        members = []
        for name, p in people.items():
            members.append(f"f{n}_{name}")
            s["people"][members[-1]] = {**{k: v for k, v in p.items() if k in KNOWN}, "age": {y: p["age"] for y in YEARS}}
        for plural in ("families", "tax_units"):
            s[plural][f"f{n}"] = {"members": members}
        s["spm_units"][f"f{n}"] = {"members": members, **{k: v for k, v in unit.items() if k in KNOWN}}
        s["households"][f"f{n}"] = {"members": members, "state_code": {y: "DE" for y in YEARS}}
    return s


def run(families, year, skip=0, branch=False):
    try:
        sim = Simulation(situation=situation(families))
        if branch:
            sim = sim.get_branch("copy")
        values = np.asarray(sim.calculate("de_tanf", year))[skip:]
    except Exception as error:  # a stop is a result here
        return [f"STOP {type(error).__name__}: {str(error)[:120]}"] * (len(families) - skip)
    return [round(float(v), 2) for v in values]


found, count = {}, 0
homes = K.all_homes()
if mode == "homes":
    groups = collections.defaultdict(list)
    for h in homes:
        groups[key(h)].append(h)
    for name, near in K.NEIGHBOURS.items():
        for k in sorted(groups):
            rows = groups[k]
            values = run([near] * bool(near) + [(h["people"], h["unit"]) for h in rows], k[0], bool(near))
            for h, v in zip(rows, values, strict=True):
                found[f"{h['id']}|{name}"] = v
            count += 1
else:
    kinds = collections.defaultdict(list)
    for h in homes:
        kinds[h["kind"]].append(h)
    for rows in kinds.values():
        for h in rows[::20]:
            found[f"{h['id']}|single"] = run([(h["people"], h["unit"])], h["year"])[0]
            if "receives_tanf" not in h["unit"]:
                found[f"{h['id']}|default"] = run([(h["people"], {**h["unit"], "receives_tanf": {str(h["year"]): False}})], h["year"])[0]
            count += 1
    for i, (_, families, _) in enumerate(K.named()):
        found[f"named {i}"] = run(families, 2026)
        found[f"branch {i}"] = run(families, 2026, branch=True)
    for y in range(2005, 2013):
        for m in range(1, 13):
            people, unit = K.pair(K.P(6000), receives_tanf={K.KEY(y, m): True, "2026": True})
            people = {**people, "parent": {**people["parent"], "employment_income_before_lsr": {str(y): 6000, "2026": 6000}}}
            found[f"entry {K.KEY(y, m)}"] = run([(people, unit)], 2026)[0]
    for text, wages, months in (("since January 2010", 6000, {"2010": True, "2011": True}), ("since January 2009", 6000, {"2009": True, "2010": True, "2011": True}), ("October to December 2010", 6000, K.Y(2010, 10, 12))):
        people, unit = K.pair({"age": 30, "employment_income_before_lsr": {y: wages for y in ("2009", "2010", "2011")}}, receives_tanf=months)
        for y in (2010, 2011):
            row = []
            for m in range(1, 13):
                try:
                    sim = Simulation(situation=situation([(people, unit)]))
                    row.append(round(float(sim.calculate("de_tanf_countable_earned_income_person", K.KEY(y, m))[0]), 2))
                except Exception as error:
                    row.append("STOP " + str(error)[-90:] if "STOP" not in str(row) else "STOP")
            found[f"countable {y}, assistance {text}"] = row
json.dump(found, open(out, "w"))
print(mode, len(homes), "homes,", count, "runs", flush=True)
