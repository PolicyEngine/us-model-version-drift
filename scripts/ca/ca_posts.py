"""ca_posts.py sorted|reversed OUT.json: made-up California households on one released model, with parameter files read in name order or in reverse."""
import json, os, sys, types
order, out = sys.argv[1:]
real = os.listdir
os.listdir = lambda p=".": (sorted(real(p))[::-1] if order == "reversed" else sorted(real(p)))
try:
    import policyengine_us_data  # noqa: F401
except ImportError:
    stand_in = types.ModuleType("policyengine_us_data"); stand_in.__path__ = []
    stand_in.__getattr__ = lambda name: type(name, (), {})
    sys.modules["policyengine_us_data"] = stand_in
    for sub in ("datasets", "storage", "utils"):
        m = types.ModuleType("policyengine_us_data." + sub); m.__getattr__ = stand_in.__getattr__; m.__path__ = []; sys.modules[m.__name__] = m
    import pandas as pd
    # One made-up ZIP code row stands in for the data package's table: the county only sets items these three taxes don't read.
    stand_in.ZIP_CODE_DATASET = pd.DataFrame({"zip_code": [90012], "state": ["CA"], "county": ["Los Angeles County"], "population": [1.0]})
from importlib.metadata import version
import numpy as np
from policyengine_us import CountryTaxBenefitSystem, Simulation
V = CountryTaxBenefitSystem().variables
def works(name):
    try:
        s = Simulation(situation={"people": {"p": {"employment_income": {"2024": 200000}}}, "tax_units": {"t": {"members": ["p"]}}, "households": {"h": {"members": ["p"], name: {"2024": "CA"}}}})
        return s.calculate("ca_income_tax", 2024)[0] > 5000
    except Exception as error:
        print(name, type(error).__name__, str(error)[:120]); return False
STATE = next(n for n in ("state_name", "state_code") if works(n))
MORTGAGE = next(n for n in ("home_mortgage_interest", "mortgage_interest") if n in V)
CASES = {
    "couple, two children, $200,000 wages, $15,000 mortgage interest": (True, 2, 40, {"employment_income": 200000, MORTGAGE: 15000}),
    "same with $20,000 given": (True, 2, 40, {"employment_income": 200000, MORTGAGE: 15000, "charitable_cash_donations": 20000}),
    "couple, two children, $200,000 wages, $15,000 mortgage interest, $15,000 property tax": (True, 2, 40, {"employment_income": 200000, MORTGAGE: 15000, "real_estate_taxes": 15000}),
    "same, with $20,000 given": (True, 2, 40, {"employment_income": 200000, MORTGAGE: 15000, "real_estate_taxes": 15000, "charitable_cash_donations": 20000}),
    "single, 55, $100,000 wages, $800,000 gains, $25,000 dividends, $24,000 rent": (False, 0, 55, {"employment_income": 100000, "long_term_capital_gains": 800000, "qualified_dividend_income": 20000, "non_qualified_dividend_income": 5000, "rental_income": 24000}),
    "couple, two children, $1,000,000 wages, $20,000 mortgage interest, $30,000 property tax, $10,000 noncash gifts": (True, 2, 40, {"employment_income": 1000000, MORTGAGE: 20000, "real_estate_taxes": 30000, "charitable_non_cash_donations": 10000}),
    "single, $200,000 wages, $20,000 mortgage interest": (False, 0, 40, {"employment_income": 200000, MORTGAGE: 20000}),
    "same as the single one, with $20,000 given": (False, 0, 40, {"employment_income": 200000, MORTGAGE: 20000, "charitable_cash_donations": 20000}),
    "single, $522,500 wages": (False, 0, 40, {"employment_income": 522500}),
    "single, $522,600 wages": (False, 0, 40, {"employment_income": 522600}),
    "single, $604,900 wages": (False, 0, 40, {"employment_income": 604900}),
    "single, $605,000 wages": (False, 0, 40, {"employment_income": 605000}),
}
res = {}
for year in ("2024", "2025", "2026"):
    for label, (married, children, age, amounts) in CASES.items():
        people = {"adult": {"age": {year: age}}}
        if married: people["spouse"] = {"age": {year: age}}
        for i in range(children): people[f"child_{i}"] = {"age": {year: 8 + 2 * i}}
        everyone = list(people)
        s = {"people": people, "families": {"f": {"members": everyone}}, "tax_units": {"t": {"members": everyone}}, "spm_units": {"s": {"members": everyone}},
             "households": {"h": {"members": everyone, STATE: {year: "CA"}}}, "marital_units": {"m": {"members": [p for p in everyone if p[:5] != "child"]}, **{f"m{i}": {"members": [f"child_{i}"]} for i in range(children)}}}
        for name, amount in amounts.items():
            entity = V[name].entity.key
            unit = s["people"]["adult"] if entity == "person" else s[{"tax_unit": "tax_units", "household": "households", "spm_unit": "spm_units"}[entity]][{"tax_unit": "t", "household": "h", "spm_unit": "s"}[entity]]
            unit[name] = {year: amount}
        sim = Simulation(situation=s)
        res[f"{year}|{label}"] = {v: round(float(np.asarray(sim.calculate(v, int(year))).sum()), 2) for v in ("ca_income_tax", "income_tax", "household_net_income")}
        print(order, year, label, res[f"{year}|{label}"], flush=True)
json.dump(dict(order=order, us=version("policyengine-us"), core=version("policyengine-core"), values=res), open(out, "w"), indent=1)
