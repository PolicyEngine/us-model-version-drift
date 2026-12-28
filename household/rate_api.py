"""rate_api.py CHECKOUT OUT.jsonl PART: each home through the API's household service, in full and as a plain request, one after the other."""
import json, sys
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path
from time import perf_counter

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


def run(code, home, policy, full):
    start = perf_counter()
    answer = asdict(calculator.calculate_household(code, home, policy, options=service.HouseholdCalculationOptions(add_missing=full)))
    return {"answer": answer, "seconds": perf_counter() - start}


with out.open("w") as stream:
    for name, code, home, policy, asks in rate_homes.cases(part):
        print(name, file=sys.stderr, flush=True)
        plain = rate_homes.asking(home, asks); row = {"home": name}
        model = country.COUNTRIES[code]
        built = model.prepare_calculation(plain, policy).simulation
        held = built.get_input_variables(include_computed_variables=False)
        row["list"] = {"listed": list(built.input_variables), "held but not listed": [x for x in held if x not in built.input_variables],
                       "branches after construction": list(built.branches)}
        if hasattr(country, "_list_moved_inputs"):
            start = perf_counter(); country._list_moved_inputs(built); row["list"]["seconds"] = perf_counter() - start
        row["plain"], row["full"] = run(code, plain, policy, False), run(code, home, policy, True)
        (out.parent / f"inputs-{code}.json").write_text(json.dumps([x for x, v in model.metadata["variables"].items() if v["isInputVariable"]]))
        print(json.dumps(row, default=compare.json_default), file=stream, flush=True)
