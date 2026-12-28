"""rate_api.py CHECKOUT OUT.jsonl PART: each home through the API's household service, in full and as a plain request, then the first home's plain request once more."""
import json, sys
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

import numpy as np

root, out, part = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(root))
import compare, rate_homes
installed = {name: version(name) for name in compare.PINS}
assert installed == compare.PINS, installed
from policyengine_api import country
from policyengine_api.services import household_calculation_service as service

for module in (country, service):
    assert Path(module.__file__).resolve().is_relative_to(root), module.__file__
calculator = service.HouseholdCalculationService(country_provider=lambda: country.COUNTRIES, cache=object())
built = []
for model in country.COUNTRIES.values():
    def keep(*args, _prepare=model.prepare_calculation, **kwargs):
        prepared = _prepare(*args, **kwargs); built.append(prepared); return prepared
    model.prepare_calculation = keep


def run(code, home, policy, full):
    start = perf_counter()
    answer = asdict(calculator.calculate_household(code, home, policy, options=service.HouseholdCalculationOptions(add_missing=full)))
    return {"answer": answer, "seconds": perf_counter() - start}


def unlisted(simulation):
    """Plain inputs that hold something other than their default after everything is calculated, and aren't on the list."""
    found = {}
    for name, variable in simulation.tax_benefit_system.variables.items():
        if not variable.is_input_variable() or name in simulation.input_variables:
            continue
        holder = simulation.get_holder(name); default = np.asarray(holder.default_array())
        for period in holder.get_known_periods():
            array = holder.get_array(period)
            if array is not None and not np.array_equal(np.asarray(array), default):
                found.setdefault(name, []).append(str(period))
    return found


with out.open("w") as stream:
    first = None
    for name, code, home, policy, asks in rate_homes.cases(part):
        print(name, file=sys.stderr, flush=True)
        plain = rate_homes.asking(home, asks); row = {"home": name}
        row["plain"] = run(code, plain, policy, False); simulation = built[-1].simulation
        row["list"] = {"listed": list(simulation.input_variables), "held but not listed": [x for x in simulation.get_input_variables(include_computed_variables=False) if x not in simulation.input_variables],
                       "branches after construction": f"{list(simulation.branches)} after the whole calculation", "unlisted, not the default (plain)": unlisted(simulation)}
        row["full"] = run(code, home, policy, True); simulation = built[-1].simulation
        row["list"]["unlisted, not the default (full)"] = unlisted(simulation)
        if first is None:
            first = (code, plain, policy, row["plain"]["answer"])
        else:
            again = run(*first[:3], False)["answer"]
            row["list"]["first home once more"] = len(list(compare.differences(first[3], again)))
        (out.parent / f"inputs-{code}.json").write_text(json.dumps([x for x, v in country.COUNTRIES[code].metadata["variables"].items() if v["isInputVariable"]]))
        print(json.dumps({key: value for key, value in row["list"].items() if key != "listed"}), file=sys.stderr, flush=True)
        print(json.dumps(row, default=compare.json_default), file=stream, flush=True)
