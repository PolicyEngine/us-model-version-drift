"""calc_one.py OUT.json: the yearly Oklahoma TANF grant of every made-up home on the tree that sys.path names first."""
import json, sys

sys.path.insert(0, sys.argv[2])
import homes_draw
from policyengine_us import CountryTaxBenefitSystem, Simulation

system = CountryTaxBenefitSystem()
known = set(system.variables)
homes, result = homes_draw.all_homes(), {}
for year in (2026, 2022):
    for entries in (True, False):
        for units in (True, False):
            group = [h for h in homes if h["marital_units"] == units]
            for start in range(0, len(group), 150):
                part = group[start : start + 150]
                s = homes_draw.situation(part, year, entries)
                for person in s["people"].values():
                    for name in [v for v in person if v not in known]:
                        del person[name]
                sim = Simulation(situation=s)
                total = sum(sim.calculate("ok_tanf", f"{year}-{m:02d}") for m in (1, 7)) * 6
                for home, value in zip(part, total):
                    result[f"{year}|{int(entries)}|{home['id']}"] = round(float(value), 2)
json.dump(result, open(sys.argv[1], "w"))
print(len(result), "grants", flush=True)
