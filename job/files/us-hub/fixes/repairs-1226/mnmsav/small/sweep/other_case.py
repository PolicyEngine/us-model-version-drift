"""other_case.py <tree> <output> : the cases of mn_mfip_housing_assistance_grant.yaml without a caregiver, every Minnesota cash aid and supplement variable."""
import json, pathlib, sys

sys.path[:0] = [sys.argv[1]]
import numpy as np
import yaml
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem

ROOT = pathlib.Path(sys.argv[1])
system = CountryTaxBenefitSystem()
out = {}
path = next(p for p in ROOT.rglob("mn_mfip_housing_assistance_grant.yaml"))
for number, test in enumerate(yaml.safe_load(path.read_text())):
    if number not in (4, 5) and "aregiver" not in test["name"]:
        continue
    builder = SimulationBuilder(); period = str(test["period"]); builder.set_default_period(period)
    try:
        sim = builder.build_from_dict(system, test["input"])
    except Exception as error:
        print("not built", test["name"], repr(error)[:300]); continue
    month = period if len(period) > 4 else period + "-01"
    names = [v for v in system.variables if v.startswith(("mn_mfip", "mn_msa")) or v in ("ssi", "is_demographic_tanf_eligible", "is_person_demographic_tanf_eligible")]
    for v in sorted(names):
        try:
            when = month if system.variables[v].definition_period == "month" else month[:4]
            value = sim.calculate(v, when)
            value = [str(x) for x in value] if value.dtype.kind in "OSUV" or hasattr(value, "decode_to_str") and not np.issubdtype(value.dtype, np.number) else [round(float(x), 2) for x in value]
        except Exception as error:
            value = repr(error)[:120]
        out[f"case {number + 1} {test['name'][:70]} | {v}"] = value
    print(number + 1, test["name"], "| expected", test["output"], "| people", list(test["input"].get("people", {})))
pathlib.Path(sys.argv[2]).write_text(json.dumps(out))
