"""All of tests/code_health on the change and on main, and every other test that reads the incomes this change touches."""
import re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from qbi_common import HEAD, I, T, job, pytest, tree, yaml

main = tree("main")
word = re.compile(r"\b(passive_partnership_s_corp_income|passive_estate_income|estate_income|farm_rent_income|partnership_s_corp_income|partnership_income|s_corp_income|qualified_business_income\w*)\b")
found = sorted(p.relative_to(HEAD).as_posix() for p in (HEAD / "policyengine_us/tests/policy").rglob("*.yaml") if word.search(p.read_text()))
found = [f for f in found if not f.startswith(T) and f != I]
base, contrib = [f for f in found if "/contrib/" not in f], [f for f in found if "/contrib/" in f]
print(len(base), "baseline YAML files and", len(contrib), "contrib YAML files read these incomes", flush=True)
C = "policyengine_us/tests/core/"
other = [C + f for f in ("test_dependent_eitc_investment_income_invariants.py", "test_dependent_net_investment_income_invariants.py", "test_estate_income_invariants.py",
                         "test_per_capita_uprating.py", "test_uprating_series.py")] + ["policyengine_us/tests/test_system_import.py",
         "policyengine_us/tests/policy/baseline/parameters/test_uprating_extensions.py", "policyengine_us/tests/unit/test_owners_draw_kernel.py",
         "policyengine_us/tests/unit/test_nj_eitc_investment_income_properties.py", "policyengine_us/tests/test_income_concept_parity.py",
         "policyengine_us/tests/microsimulation/data/test_extend_single_year_dataset.py"]
half = len(base) // 2
jobs = [pytest("health_change", HEAD, ["policyengine_us/tests/code_health"]), pytest("health_main", main, ["policyengine_us/tests/code_health"]),
        yaml("yaml_other_1_change", HEAD, base[:half]), yaml("yaml_other_2_change", HEAD, base[half:]),
        yaml("yaml_contrib_change", HEAD, contrib), pytest("pytest_other_change", HEAD, other)]
with ThreadPoolExecutor(2) as pool:
    for line in pool.map(lambda a: job(*a), jobs):
        print(line, flush=True)
