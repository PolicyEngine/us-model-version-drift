"""The finished change: the qbid tests, all of tests/code_health, the rental break, and every other test that reads these incomes, in small groups."""
import re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from qbi_common import HEAD, I, T, changed, job, pytest, tree, yaml

Q = "policyengine_us/variables/gov/irs/income/taxable_income/deductions/qualified_business_income_deduction/qualified_business_income.py"
ENTRY = '    "farm_rent_income": "farm_rent_income",\n'
files = [f for f in changed if f.startswith("policyengine_us/")]
word = re.compile(r"\b(passive_partnership_s_corp_income|passive_estate_income|estate_income|farm_rent_income|partnership_s_corp_income|partnership_income|s_corp_income|qualified_business_income\w*)\b")
found = sorted(p.relative_to(HEAD).as_posix() for p in (HEAD / "policyengine_us/tests/policy").rglob("*.yaml") if word.search(p.read_text()))
found = [f for f in found if not f.startswith(T) and f != I]
base, contrib = [f for f in found if "/contrib/" not in f], [f for f in found if "/contrib/" in f]
C = "policyengine_us/tests/core/"
other = [C + f for f in ("test_dependent_eitc_investment_income_invariants.py", "test_dependent_net_investment_income_invariants.py", "test_estate_income_invariants.py",
                         "test_per_capita_uprating.py", "test_uprating_series.py")] + ["policyengine_us/tests/test_system_import.py",
         "policyengine_us/tests/policy/baseline/parameters/test_uprating_extensions.py", "policyengine_us/tests/unit/test_owners_draw_kernel.py",
         "policyengine_us/tests/unit/test_nj_eitc_investment_income_properties.py", "policyengine_us/tests/test_income_concept_parity.py",
         "policyengine_us/tests/microsimulation/data/test_extend_single_year_dataset.py"]
first = [yaml("final_yaml_qbid", HEAD, [T, I]),
         pytest("final_pytest_qbid", HEAD, [C + "test_qbid_dependents_invariants.py", C + "test_qbid_phase_in_invariants.py"]),
         yaml("break_rental_counted_as_passive", tree("rental", [(Q, ENTRY, ENTRY + '    "rental_income": "rental_income",\n')], files), [T]),
         pytest("final_health", HEAD, ["policyengine_us/tests/code_health"]), pytest("final_pytest_other", HEAD, other)]
groups = [yaml(f"other_baseline_{n}", HEAD, base[n::9]) for n in range(9)]
print(len(base), "baseline YAML files and", len(contrib), "contrib YAML files read these incomes", flush=True)
with ThreadPoolExecutor(2) as pool:
    for line in pool.map(lambda a: job(*a), first + groups):
        print(line, flush=True)
for n in range(0, len(contrib), 3):
    print(job(*yaml(f"other_contrib_{n // 3}", HEAD, contrib[n:n + 3])), contrib[n:n + 3], flush=True)
