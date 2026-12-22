"""The CalWORKs applicant income tests with the fix, then with the old formula, then 400 made-up families with each."""
import pathlib, subprocess, sys
WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
CORE = sys.path[0]
FILE = REPO / "policyengine_us/variables/gov/states/ca/cdss/tanf/cash/income/ca_tanf_countable_income_applicant.py"
TESTS = "policyengine_us/tests/policy/baseline/gov/states/ca/cdss/tanf"
new = FILE.read_text()
old = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{FILE.relative_to(REPO)}"], check=True, capture_output=True, text=True).stdout
if "entered_directly" in old:
    sys.exit("the old formula is not at HEAD")
path = f"import sys,runpy; sys.path[:0]={[CORE, str(REPO)]!r}; "
for name, text in (("NEW", new), ("OLD", old)):
    FILE.write_text(text)
    for what, code in (("tests", f"sys.argv=['r','{REPO}','{TESTS}']; runpy.run_path('{WS}/run_yaml.py', run_name='__main__')"),
                       ("400 families", f"runpy.run_path('{WS}/out/scripts/rounding.py', run_name='__main__')")):
        r = subprocess.run([sys.executable, "-W", "ignore", "-c", path + code], capture_output=True, text=True)
        lines = [l for l in (r.stdout + r.stderr).splitlines() if l.startswith(("FAILED", "core ", "two sums", "$450", "example", "E   ")) or " passed" in l or " failed" in l]
        print("==", name, what, "rc", r.returncode, *lines[-14:], sep="\n  ", flush=True)
FILE.write_text(new)
