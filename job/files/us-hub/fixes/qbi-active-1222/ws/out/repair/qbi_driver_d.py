"""The other tests that read the incomes this change touches, one process at a time. PART picks yaml, contrib or pytest."""
import os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from qbi_common import HEAD, I, T, job, pytest, yaml

part = os.environ.get("PART", "yaml")
word = re.compile(r"\b(passive_partnership_s_corp_income|passive_estate_income|estate_income|farm_rent_income|partnership_s_corp_income|partnership_income|s_corp_income|qualified_business_income\w*)\b")
found = sorted(p.relative_to(HEAD).as_posix() for p in (HEAD / "policyengine_us/tests/policy").rglob("*.yaml") if word.search(p.read_text()))
found = [f for f in found if not f.startswith(T) and f != I]
if part == "yaml":
    base = [f for f in found if "/contrib/" not in f]
    jobs = [yaml(f"other_baseline_{n}", HEAD, base[n::9]) for n in range(4, 9)]
elif part == "contrib":
    passive = [f for f in found if "/contrib/" in f and re.search(r"passive_|farm_rent_income|qualified_business_income", (HEAD / f).read_text())]
    print(passive, flush=True)
    jobs = [yaml(f"other_contrib_{n}", HEAD, [f]) for n, f in enumerate(passive)]
else:
    C = "policyengine_us/tests/core/"
    files = [C + f for f in ("test_per_capita_uprating.py", "test_uprating_series.py", "test_dependent_net_investment_income_invariants.py",
                             "test_dependent_eitc_investment_income_invariants.py")] + [
        "policyengine_us/tests/policy/baseline/parameters/test_uprating_extensions.py", "policyengine_us/tests/unit/test_nj_eitc_investment_income_properties.py",
        "policyengine_us/tests/microsimulation/data/test_extend_single_year_dataset.py"]
    jobs = [pytest(f"other_{Path(f).stem}", HEAD, [f]) for f in files]
for item in jobs:
    print(job(*item), flush=True)
