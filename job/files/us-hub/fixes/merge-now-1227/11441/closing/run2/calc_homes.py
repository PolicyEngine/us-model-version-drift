"""calc_homes.py OUT.json FOLDER: the program's monthly amounts for each family, on the tree that sys.path names first."""
import json, sys, traceback

sys.path.insert(0, sys.argv[2])
import homes
from policyengine_us import CountryTaxBenefitSystem, Simulation

system = CountryTaxBenefitSystem()
result = {}
for name, (year, situation) in homes.HOMES.items():
    for person in situation["people"].values():
        for variable in [v for v in person if v not in system.variables]:
            print("not in this version, left out:", name, variable, flush=True)
            del person[variable]
    months = [f"{year}-{m:02d}" for m in range(1, 13)]
    try:
        simulation = Simulation(situation=situation)
        result[name] = {
            v: [repr(float(simulation.calculate(v, month).astype(float).sum())) for month in months]
            for v in ("ssi", "me_ccap_countable_income", "me_ccap_smi", "me_ccap_income_eligible", "me_ccap_eligible", "me_ccap_parent_fee", "me_ccap")
        }
        result[name]["me_child_care_subsidies"] = [repr(float(simulation.calculate("me_child_care_subsidies", year)[0]))]
    except Exception:
        print("FAILED", name, flush=True)
        traceback.print_exc()
json.dump(result, open(sys.argv[1], "w"))
periods, dates = {}, set()
sources = system.parameters.gov.states.me.dhhs.ccap.income.countable_income.sources
for entry in sources.values_list:
    dates.add(entry.instant_str)
    for source in entry.value:
        periods[source] = (system.variables[source].definition_period, system.variables[source].entity.key)
print(len(periods), "sources, list dated", sorted(dates), "| not yearly:", [k for k, v in periods.items() if v[0] != "year"], "| not of a person:", [k for k, v in periods.items() if v[1] != "person"], flush=True)
