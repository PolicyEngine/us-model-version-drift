"""rate_sim.py CHECKOUT OUT.jsonl PART: the same homes through the simulation service's household function: a list of variables, then every variable."""
import json, sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from uuid import UUID

root, out, part = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare, rate_homes
from policyengine_simulation_contract.household_execution import HouseholdExecutionRequest, HouseholdWorkerIdentity
from policyengine_simulation_executor import household_calculation as module

assert Path(module.__file__).resolve().is_relative_to(root), module.__file__
installed = {name: version(name) for name in compare.PINS}
assert installed == compare.PINS, installed


def run(code, home, policy, extra):
    request = HouseholdExecutionRequest.model_validate({
        "calculation_id": str(UUID(int=1)), "country": code, "year": rate_homes.YEAR, "household": home, "policy": {"parameters": policy},
        "bundle": module.installed_household_bundle(code).model_dump(mode="json"), **extra})
    worker = HouseholdWorkerIdentity(application_name="comparison", function_name=f"calculate_household_{code}")
    start = perf_counter(); result = module.calculate_household(request, worker=worker, required_country=code); seconds = perf_counter() - start
    sent = json.loads(result.model_dump_json(by_alias=True))
    if sent["status"] != "succeeded":
        return {"error": json.dumps(sent["error"])[:1500], "seconds": seconds}
    return {"answer": {key: sent["output"][key] for key in ("household", "warnings", "spm_provenance")}, "seconds": seconds}


with out.open("w") as stream:
    for name, code, home, policy, asks in rate_homes.cases(part):
        print(name, file=sys.stderr, flush=True)
        # A listed variable is asked for everybody, so entered names stay out of the list.
        entered = {key for group in home.values() if isinstance(group, dict) for one in group.values() for key in one}
        listed = [one for names in asks.values() for one in names if one not in entered]
        row = {"home": name, "plain": run(code, home, policy, {"variables": listed}), "full": run(code, home, policy, {"add_missing_variables": True})}
        print(json.dumps(row), file=stream, flush=True)
