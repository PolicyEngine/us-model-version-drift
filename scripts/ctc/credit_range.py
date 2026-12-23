"""credit_range.py sorted|reversed CONFIG.json OUT.json: a range of earnings for each family type, with parameter files read in name order or in reverse."""
import json, os, sys
order, config, out = sys.argv[1:]
real = os.listdir
os.listdir = lambda p=".": (sorted(real(p))[::-1] if order == "reversed" else sorted(real(p)))
c = json.load(open(config))
import numpy as np
from policyengine_core.reforms import Reform
from policyengine_us import Simulation
from importlib.metadata import version

def situation(married, ages, state, year, income, lo, hi, n):
    s = {"people": {"adult": {"age": {year: 40}}}, "families": {"family": {"members": ["adult"]}}, "marital_units": {"marital_unit": {"members": ["adult"]}},
         "tax_units": {"tax_unit": {"members": ["adult"], **{k: {year: v} for k, v in c["tax_unit"].items()}}},
         "households": {"household": {"members": ["adult"], c["state_input"]: {year: state}}}}
    units = [s[u][next(iter(s[u]))]["members"] for u in ("families", "tax_units", "households")]
    for i, a in enumerate(ages):
        s["people"][f"child_{i}"] = {"age": {year: a}}; [m.append(f"child_{i}") for m in units]
    if married:
        s["people"]["spouse"] = {"age": {year: 40}}; [m.append("spouse") for m in units]; s["marital_units"]["marital_unit"]["members"].append("spouse")
    s["axes"] = [[{"name": income, "count": n, "min": lo, "max": hi, "period": year}]]
    return s

VANCE = {"gov.irs.credits.ctc.amount.base[0].amount": {"2024-01-01.2100-12-31": 5000}, "gov.irs.credits.ctc.phase_out.amount": {"2024-01-01.2100-12-31": 0}}
HARRIS = {"gov.contrib.congress.delauro.american_family_act.baby_bonus": {"2024-01-01.2100-12-31": 2400}, "gov.irs.credits.ctc.amount.arpa[0].amount": {"2023-01-01.2028-12-31": 3600},
          "gov.irs.credits.ctc.amount.arpa[1].amount": {"2023-01-01.2028-12-31": 3000}, "gov.irs.credits.ctc.phase_out.arpa.in_effect": {"2023-01-01.2028-12-31": True}, "gov.irs.credits.ctc.refundable.fully_refundable": {"2023-01-01.2028-12-31": True}}
reforms = {"": None}
if c.get("plans"): reforms |= {"vance": Reform.from_dict(VANCE, country_id="us"), "harris": Reform.from_dict(HARRIS, country_id="us")}
res = {}
for state in c["states"]:
    for year in c["years"]:
        for name, (married, ages) in c["families"].items():
            for lo, hi, n in c["ranges"]:
                for plan, reform in reforms.items():
                    sim = Simulation(situation=situation(married, ages, state, year, c["income"], lo, hi, n), **({"reform": reform} if reform else {}))
                    for v in c["variables"]:
                        x = np.asarray(sim.calculate(v, year), dtype=float); x = x.reshape(n, -1).sum(1)
                        res["|".join([state, year, name, f"{lo}-{hi}", plan, v])] = [round(float(y), 2) for y in x]
        print(order, state, year, len(res), flush=True)
json.dump(dict(order=order, us=version("policyengine-us"), core=version("policyengine-core"), config=c, values=res), open(out, "w"))
