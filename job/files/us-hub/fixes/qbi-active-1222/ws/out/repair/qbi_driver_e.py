"""PART=a: the finished QBI tests, the PolicyBench file and Python tests that read these incomes. PART=b: two large reform files, a few cases per process."""
import os, sys
from pathlib import Path
import yaml as pyyaml
sys.path.insert(0, str(Path(__file__).resolve().parent))
from qbi_common import HEAD, I, T, WORK, job, pytest, yaml

C, P = "policyengine_us/tests/core/", "policyengine_us/tests/"
if os.environ.get("PART", "a") == "a":
    jobs = [yaml("final_yaml_qbid", HEAD, [T, I]), yaml("final_policybench_ira", HEAD, [P + "policy/baseline/gov/irs/ira/policybench_ira.yaml"]),
            pytest("final_health_yaml", HEAD, [P + "code_health/test_batched_yaml_collection.py", P + "code_health/test_source_conflicts.py", P + "code_health/test_reference_urls.py"])]
    jobs += [pytest(f"other_{Path(f).stem}", HEAD, [f]) for f in (
        C + "test_section_199a_net_capital_gain_invariants.py", C + "test_itemized_deduction_limitation_properties.py", C + "test_loss_ald_extraction_parity.py",
        C + "test_dependent_losses_agi_invariants.py", C + "test_spouse_above_the_line_deductions_invariants.py", P + "test_household_spm_resource_parity.py",
        P + "unit/test_mt_taxable_income_properties.py")]
else:
    jobs = []
    for stem, file in (("s770", "policy/contrib/congress/s770/s770_active_business_income.yaml"), ("owners_draw", "policy/contrib/ssa/owners_draw.yaml"),
                       ("senior_deduction", "policy/contrib/crfb/senior_deduction_extension.yaml")):
        cases = pyyaml.safe_load((HEAD / P / file).read_text())
        for n in range(0, len(cases), 6):
            part = WORK / f"{stem}_{n}.yaml"
            part.write_text(pyyaml.safe_dump(cases[n:n + 6], sort_keys=False))
            name, code, cwd = yaml(f"other_{stem}_{n}", HEAD, [])
            jobs.append((name, code.replace("[]", repr([str(part)])), cwd))
for item in jobs:
    print(job(*item), flush=True)
