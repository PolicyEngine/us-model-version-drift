"""sim_worker.py CHECKOUT OUT.jsonl PART: the homes of the part "both" through the simulation service's household function, called in this process."""
import json, random, sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from uuid import UUID

root, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare
import numpy as np
from policyengine_simulation_contract.household_execution import HouseholdExecutionRequest, HouseholdWorkerIdentity
from policyengine_simulation_executor import household_calculation as module

assert Path(module.__file__).resolve().is_relative_to(root), module.__file__
installed = {name: version(name) for name in compare.PINS}
assert installed == compare.PINS, installed
print(installed, "numpy", version("numpy"), "python", sys.version.split()[0], file=sys.stderr)
with out.open("w") as stream:
    for number, (case, home, extra, seed) in enumerate(compare.cases(sys.argv[3])):
        print(case, file=sys.stderr, flush=True)
        code = case["country"]; row = {"case": case, "seconds": None}
        random.seed(seed); np.random.seed(seed)
        try:
            request = HouseholdExecutionRequest.model_validate({
                "calculation_id": str(UUID(int=number + 1)), "country": code, "year": case["year"], "household": home,
                "policy": {"parameters": extra.get("policy", {})}, "add_missing_variables": True,
                "bundle": module.installed_household_bundle(code).model_dump(mode="json"), **({"spm": extra["spm"]} if "spm" in extra else {})})
            worker = HouseholdWorkerIdentity(application_name="comparison", function_name=f"calculate_household_{code}")
            start = perf_counter()
            result = module.calculate_household(request, worker=worker, required_country=code)
            row["seconds"] = perf_counter() - start
            # What the service sends back over the wire.
            sent = json.loads(result.model_dump_json(by_alias=True))
            if sent["status"] == "succeeded":
                output = sent["output"]
                row["answer"] = {"household": output["household"], "warnings": output["warnings"], "spm_provenance": output["spm_provenance"]}
            else:
                row["error"] = json.dumps(sent["error"])[:1500]
        except Exception as error:
            row["error"] = f"{type(error).__name__}: {error}"[:1500]
        print(json.dumps(row), file=stream, flush=True)
