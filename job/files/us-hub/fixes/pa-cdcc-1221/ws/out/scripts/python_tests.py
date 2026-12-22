"""Run the Python tests that read these variables, one file per process."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import PYTEST, TESTS, WS, fresh

(WS / "out/readers").mkdir(parents=True, exist_ok=True)
for name in ("test_aggregate_list_integrity.py", "test_household_spm_resource_parity.py", "core/test_claimable_filer_nj_pa_invariants.py"):
    code, log = fresh(PYTEST, TESTS / name)
    (WS / f"out/readers/{pathlib.Path(name).stem}.log").write_text(log[-400_000:])
    print(f"== {name}: rc {code}", *[line[:260] for line in log.splitlines()[-6:]], sep="\n", flush=True)
