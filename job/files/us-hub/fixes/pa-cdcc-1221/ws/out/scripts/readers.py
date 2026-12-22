"""Run every YAML test outside gov/states/pa that names Pennsylvania, the state-tax folder, and the Python tests that read these variables."""
import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import PYTEST, TESTS, WS, YAML, fresh

NAMES = re.compile(r"""(state_code(_str)?|state_name|state): *"?PA"?( |$|,|\})|state_fips: 42|"PA"|'PA'|pa_""", re.M)
here = TESTS / "policy/baseline/gov/states/pa"
shared = TESTS / "policy/baseline/gov/states/tax"
READS = re.compile(r"\b(pa_cdcc|pa_refundable_tax_credits|taxsim_state_cdcc|state_cdcc|state_refundable_credits|household_refundable_state_tax_credits|household_state_income_tax)\b")
files = [p for p in sorted(TESTS.rglob("*.yaml")) if here not in p.parents and (shared in p.parents or NAMES.search(p.read_text()) or READS.search(p.read_text()))]
(WS / "out/readers").mkdir(parents=True, exist_ok=True)
(WS / "out/readers/files.txt").write_text("\n".join(str(p.relative_to(TESTS)) for p in files) + "\n")
print(len(files), "YAML files")
first = 60  # the first 60 files ran in one process before; the rest run a few at a time to stay under the memory cap
todo = files[first:]
for start in range(0, len(todo), 6):
    code, log = fresh(YAML, *todo[start:start + 6])
    (WS / f"out/readers/rest{start // 6}.log").write_text(log[-400_000:])
    print(f"== YAML files {first + start + 1} to {first + min(start + 6, len(todo))}: rc {code}")
    print("\n".join(line[:260] for line in log.splitlines() if line.startswith(("FAILED", "ERROR")) or " passed" in line or " failed" in line), flush=True)
for name in ("test_aggregate_list_integrity.py", "core/test_claimable_filer_nj_pa_invariants.py", "test_household_spm_resource_parity.py"):
    code, log = fresh(PYTEST, TESTS / name)
    (WS / f"out/readers/{pathlib.Path(name).stem}.log").write_text(log[-400_000:])
    print(f"== {name}: rc {code}")
    print("\n".join(line[:260] for line in log.splitlines()[-12:]), flush=True)
