"""Run the last 12 of the YAML tests outside gov/states/pa that names Pennsylvania, the state-tax folder; one file per process, since the reform files are large."""
import re, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from common import TESTS, WS, YAML, fresh

NAMES = re.compile(r"""(state_code(_str)?|state_name|state): *"?PA"?( |$|,|\})|state_fips: 42|"PA"|'PA'|pa_""", re.M)
here = TESTS / "policy/baseline/gov/states/pa"
shared = TESTS / "policy/baseline/gov/states/tax"
READS = re.compile(r"\b(pa_cdcc|pa_refundable_tax_credits|taxsim_state_cdcc|state_cdcc|state_refundable_credits|household_refundable_state_tax_credits|household_state_income_tax)\b")
files = [p for p in sorted(TESTS.rglob("*.yaml")) if here not in p.parents and (shared in p.parents or NAMES.search(p.read_text()) or READS.search(p.read_text()))]
(WS / "out/readers").mkdir(parents=True, exist_ok=True)
(WS / "out/readers/files.txt").write_text("\n".join(str(p.relative_to(TESTS)) for p in files) + "\n")
print(len(files), "YAML files")
for number, path in enumerate(files[96:], 97):
    code, log = fresh(YAML, path)
    (WS / f"out/readers/file{number}.log").write_text(log[-400_000:])
    last = [line.strip("= ") for line in log.splitlines() if " passed" in line or " failed" in line]
    print(f"{number} rc {code} {path.relative_to(TESTS)}: {last}", flush=True)
