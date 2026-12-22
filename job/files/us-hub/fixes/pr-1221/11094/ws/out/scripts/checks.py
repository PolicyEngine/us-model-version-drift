"""Run the affected test files and the repository checks, then change one Ohio value at a time and see that the new cases fail."""
import os
import pathlib
import re
import shutil
import subprocess
import sys

CORE, REPO = sys.path[0], sys.path[1]
print("core", CORE, "repo", REPO, flush=True)
import policyengine_us

REPO = str(pathlib.Path(policyengine_us.__file__).resolve().parents[1])
HERE = [p for p in sys.path if "core-" in p][:1]
BASE = "policyengine_us/tests/policy/baseline"
CASES = f"{BASE}/gov/hhs/medicaid/eligibility/categories/medicaid_child_limit_with_other_coverage.yaml"
RUN = (
    "import sys; from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
    "import policyengine_us; print(policyengine_us.__file__); sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {'verbose': False}))"
)


def yaml(root, *paths):
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([*HERE, str(root)]))
    done = subprocess.run([sys.executable, "-c", RUN, *[f"{REPO}/{p}" for p in paths]], capture_output=True, text=True, env=env, cwd="/tmp")
    return done.returncode, done.stdout + done.stderr


def last(text):
    lines = [l for l in text.splitlines() if re.search(r"\d+ (passed|failed|error)|Error|Killed", l)]
    return lines[-1] if lines else text[-300:]


for path in [
    f"{BASE}/gov/hhs/medicaid/eligibility",
    f"{BASE}/gov/hhs/medicaid/income",
    f"{BASE}/gov/hhs/medicaid/costs",
    f"{BASE}/gov/hhs/chip",
    f"{BASE}/gov/aca/eligibility",
    f"{BASE}/gov/usda/wic",
    f"{BASE}/gov/states/oh",
    f"{BASE}/gov/irs/ira/policybench_ira.yaml",
    f"{BASE}/household/marginal_tax_rate.yaml",
]:
    if not os.path.exists(f"{REPO}/{path}"):
        print("NOT THERE", path, flush=True)
        continue
    code, text = yaml(REPO, path)
    print("YAML", path, "exit", code, last(text), flush=True)
    if code:
        print(text[-3000:], flush=True)

env = dict(os.environ, PYTHONPATH=os.pathsep.join([*HERE, REPO]))
for args in (
    ["policyengine_us/tests/code_health"],
    ["policyengine_us/tests/core/test_age_in_month.py"],
    ["policyengine_us/tests/test_programs_registry.py"],
):
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *args], capture_output=True, text=True, env=env, cwd=REPO)
    print("PYTEST", *args, "exit", done.returncode, last(done.stdout + done.stderr), flush=True)
    if done.returncode:
        print((done.stdout + done.stderr)[-5000:], flush=True)

print(subprocess.run([sys.executable, "-m", "ruff", "format", "--check", "policyengine_us/variables/gov/hhs/medicaid"], capture_output=True, text=True, cwd=REPO), flush=True)

work = pathlib.Path("/tmp/changed")
work.mkdir(exist_ok=True)
shutil.copytree(f"{REPO}/policyengine_us", work / "policyengine_us", dirs_exist_ok=True, ignore=shutil.ignore_patterns("tests", "__pycache__"))
P = "policyengine_us/parameters/gov/hhs/medicaid/eligibility"
C = f"{P}/categories"
LIST = f"{P}/optional_targeted_low_income_child/disqualifying_coverage.yaml"


def ohio(old, new):
    def change(text):
        block = re.search(r"^OH:\n(?:  .*\n)+", text, re.M)
        assert block.group().count(old) == 1, block.group()
        return text[: block.start()] + block.group().replace(old, new) + text[block.end():]
    return change


def listed(old, new):
    def change(text):
        assert text.count(old) == 1
        return text.replace(old, new)
    return change


CHANGES = [("nothing changed", [])]
for age in ("infant", "young_child", "older_child"):
    f = f"{C}/{age}/income_limit_with_other_coverage.yaml"
    CHANGES += [
        (f"{age}: no Ohio limit, as before", [(f, ohio("  2014-01-01: 1.61\n", ""))]),
        (f"{age}: 1.60", [(f, ohio("1.61", "1.60"))]),
        (f"{age}: 1.62", [(f, ohio("1.61", "1.62"))]),
        (f"{age}: uninsured 2.10", [(f"{C}/{age}/income_limit.yaml", ohio("2018-01-01: 2.11", "2018-01-01: 2.10"))]),
        (f"{age}: uninsured 2.12", [(f"{C}/{age}/income_limit.yaml", ohio("2018-01-01: 2.11", "2018-01-01: 2.12"))]),
    ]
CHANGES.append(("older_child: starts in 2017", [(f"{C}/older_child/income_limit_with_other_coverage.yaml", ohio("2014-01-01", "2017-01-01"))]))
for source in ("medicare_enrolled", "has_tricare_health_coverage_at_interview", "has_champva_health_coverage_at_interview", "has_indian_health_service_coverage_at_interview"):
    CHANGES.append((f"list adds {source}", [(LIST, listed("    - has_esi\n", f"    - has_esi\n    - {source}\n"))]))
for source in ("has_esi", "has_marketplace_health_coverage_at_interview", "has_non_marketplace_direct_purchase_health_coverage_at_interview"):
    CHANGES.append((f"list drops {source}", [(LIST, listed(f"    - {source}\n", ""))]))
for name, edits in CHANGES:
    saved = {}
    for f, change in edits:
        saved[f] = (work / f).read_text()
        (work / f).write_text(change(saved[f]))
    code, text = yaml(work, CASES)
    failed = sorted({m.strip() for m in re.findall(r"^FAILED .*?::(.*?)(?: - |$)", text, re.M)})
    print("CHANGE", name, "->", "exit", code, last(text), "|", *failed[:4], "| ran", "/tmp/changed" in text, flush=True)
    for f, text in saved.items():
        (work / f).write_text(text)
