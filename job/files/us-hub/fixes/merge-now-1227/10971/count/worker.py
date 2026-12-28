"""Calculates the made-up homes in one checkout. Homes that enter different calculated variables run in different simulations."""
import json, sys

import numpy as np
from homes import draw
from policyengine_us import Simulation

YEARS = (2016, 2025, 2026)
homes = draw()
groups = {}
for number, h in enumerate(homes):
    groups.setdefault((h["care"] > 0, h["enrolled"]), []).append(number)
out = {}
for (care, enrolled), numbers in groups.items():
    for year in YEARS:
        people, units, tax, mar, fam, hh = {}, {}, {}, {}, {}, {}
        for i in numbers:
            h, names = homes[i], []
            for a in range(h["adults"]):
                name = f"a{i}_{a}"
                people[name] = {"age": {year: 32 - a}, "is_tax_unit_head": {year: a == 0}, "is_tax_unit_spouse": {year: a == 1}, "is_tax_unit_dependent": {year: False},
                                "employment_income_before_lsr": {year: h["wages"][a] / 100}, "veterans_benefits": {year: h["other"] / 100 if a == 0 else 0}}
                names.append(name)
            for c, age in enumerate(h["kids"]):
                name = f"c{i}_{c}"
                people[name] = {"age": {year: age}, "is_tax_unit_head": {year: False}, "is_tax_unit_spouse": {year: False}, "is_tax_unit_dependent": {year: True}}
                names.append(name)
            units[f"s{i}"] = {"members": names}
            if care:
                units[f"s{i}"]["childcare_expenses"] = {year: h["care"] / 100}
            if enrolled:
                units[f"s{i}"]["is_tanf_enrolled"] = {f"{year}-{m:02d}": True for m in range(1, 13)}
            tax[f"t{i}"] = {"members": names}
            fam[f"f{i}"] = {"members": names}
            hh[f"h{i}"] = {"members": names, "state_code": {year: "TX"}}
            mar[f"m{i}"] = {"members": names[: h["adults"]]}
            for name in names[h["adults"]:]:
                mar[f"m{name}"] = {"members": [name]}
        sim = Simulation(situation={"people": people, "spm_units": units, "tax_units": tax, "marital_units": mar, "families": fam, "households": hh})
        months = np.array([sim.calculate("tx_tanf", f"{year}-{m:02d}") for m in range(1, 13)], dtype=float)
        passed = np.array([sim.calculate("tx_tanf_recognizable_needs_test", f"{year}-{m:02d}") for m in range(1, 13)])
        whole, snap = sim.calculate("tanf", year), sim.calculate("snap", year)
        for j, i in enumerate(numbers):
            out[f"{i}:{year}"] = [round(float(months[:, j].sum()), 2), int(passed[:, j].sum()), round(float(whole[j]), 2), round(float(snap[j]), 2), round(float(months[0, j]), 2)]
        print("done", care, enrolled, year, len(numbers), flush=True)
json.dump(out, open(sys.argv[1], "w"))
