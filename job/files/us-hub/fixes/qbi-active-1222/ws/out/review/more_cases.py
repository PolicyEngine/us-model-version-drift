"""A second set of hand-worked cases: incomes the model can already tell are passive, and single-precision checks.

Each filer is 40 and single, in Texas, in 2026, with 50,000 of wages unless stated. "law" is the deduction the rule gives, worked out by hand."""
import json, sys
from pathlib import Path
import numpy as np
import policyengine_us
from policyengine_us import Simulation
from policyengine_us.system import system

root, target = sys.argv[1], Path(sys.argv[2])
assert policyengine_us.__file__.startswith(root + "/"), policyengine_us.__file__
E, PE, EF = "estate_income", "passive_estate_income", "estate_income_would_be_qualified"
CASES = {
    "estate 1,000, all passive, qualified": ({E: 1000, PE: 1000, EF: True}, 200),
    "estate 1,000, none passive, qualified": ({E: 1000, EF: True}, 400),
    "estate -500 with passive loss 1,500 (active 1,000), qualified": ({E: -500, PE: -1500, EF: True}, 400),
    "estate 1,000, all passive, not qualified": ({E: 1000, PE: 1000}, 0),
    "rental 600 and estate 600 passive": ({"rental_income": 600, E: 600, PE: 600, EF: True}, 240),
    "farm rent 1,000 (by definition no material participation)": ({"farm_rent_income": 1000}, 200),
    "rental 1,000 (a rental is a passive activity under 469(c)(2))": ({"rental_income": 1000}, 200),
    "farm operations 1,100": ({"farm_operations_income": 1100}, 400),
}
rows = {}
for name, (values, law) in CASES.items():
    person = {"age": 40, "employment_income": 50_000, **values}
    sim = Simulation(situation={"people": {"p": {k: {2026: v} for k, v in person.items()}}, "tax_units": {"t": {"members": ["p"]}},
                                "households": {"h": {"members": ["p"], "state_code": {2026: "TX"}}}})
    get = lambda v: float(np.asarray(sim.calculate(v, 2026))[0])
    rows[name] = {"law": law, "deduction": get("qualified_business_income_deduction"), "qbi": get("qualified_business_income"),
                  "eitc_relevant_investment_income": get("eitc_relevant_investment_income"), "net_investment_income": get("net_investment_income")}
# Every answer to "active total" for active rent of 990.00 to 1,000.00 by the cent beside a passive amount, one unit each.
sweep = {}
cents = [round(990 + i / 100, 2) for i in range(1001)]
for passive in (0, 1_000, 50_000, 200_000, 300_000, 1_000_000, 5_000_000):
    n = len(cents)
    sit = {"people": {f"p{i}": {"age": {2026: 40}, "rental_income": {2026: c}, "s_corp_income": {2026: passive}, "passive_partnership_s_corp_income": {2026: passive},
                                "employment_income": {2026: 400_000}} for i, c in enumerate(cents)},
           "tax_units": {f"t{i}": {"members": [f"p{i}"]} for i in range(n)}, "households": {f"h{i}": {"members": [f"p{i}"], "state_code": {2026: "TX"}} for i in range(n)}}
    sim = Simulation(situation=sit)
    d = np.asarray(sim.calculate("qualified_business_income_deduction", 2026))
    got = [c for c, x in zip(cents, d) if x >= 400]
    sweep[str(passive)] = {"smallest active amount that gets the minimum": min(got) if got else None, "how many of 990.00 to 999.99": sum(c < 1000 for c in got), "1,000.00 gets it": bool(d[-1] >= 400)}
target.write_text(json.dumps({"cases": rows, "sweep": sweep}, indent=1))
print(json.dumps({"cases": rows, "sweep": sweep}, indent=1))
