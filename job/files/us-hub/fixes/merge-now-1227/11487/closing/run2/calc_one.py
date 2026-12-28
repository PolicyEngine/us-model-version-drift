"""calc_one.py OUT.json FOLDER: the yearly Connecticut supplement of the claimants at home, on the tree that sys.path names first."""
import json, sys

sys.path.insert(0, sys.argv[2])
import homes_draw
from policyengine_us import CountryTaxBenefitSystem, Simulation

known = set(CountryTaxBenefitSystem().variables)
homes, result = homes_draw.all_homes(), {}
# In one batch, a monthly mortgage entered for one home fills the other homes with the default for the year.
# Homes with and without that entry are calculated apart, so a blank entry stays blank.
entered = [h for h in homes if any("reported" in p for p in h["people"].values())]
blank = [h for h in homes if h not in entered]
for defaults in (False, True):
    for part in [group[i : i + 400] for group in (blank, entered) for i in range(0, len(group), 400)]:
        s = homes_draw.situation(part, defaults)
        for person in s["people"].values():
            for name in [v for v in person if v not in known]:
                del person[name]
        names = list(s["people"])
        sim = Simulation(situation=s)
        total = sum(sim.calculate("ct_ssp_person", f"2026-{m:02d}").astype(float) for m in range(1, 13))
        amounts = dict(zip(names, total))
        for home in part:
            roles = [r for r in ("a", "b") if r in home["people"] and home["people"][r].get("claims") and not home["people"][r].get("care")]
            result[f"{int(defaults)}|{home['id']}"] = round(sum(amounts[f"h{home['id']}_{r}"] for r in roles), 2)
json.dump(result, open(sys.argv[1], "w"))
print(len(result), "amounts", flush=True)
