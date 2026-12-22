"""Each new test on main and under one-line breaks of my own. A break changes the source text as Python loads it, in a
process of its own; no file changes. With CK_BREAK set this file is that process."""
import json, os, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
TREES = {"base": f"{W}/deeming-speed-1221-base/ws/repo", "new": f"{W}/repo"}
TEST = f"{W}/repo/policyengine_us/tests/core/test_ssi_deeming_calculation_counts.py"
CAPPED = ["/usr/bin/python3", "-I", "/w/uk-hub/tools/run_capped.py", "--rss-gb", "4", "--timeout", "300", "--"]
V = "policyengine_us/variables/"
SSI = V + "gov/ssa/ssi/eligibility/"
PERSON = V + "household/demographic/person/"
MEDICAID = V + "gov/hhs/medicaid/income/deemed/from_ineligible_parent/medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly.py"
FRESH = '__import__("policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion", fromlist=["x"])'
KEEP = 'globals().setdefault("kept", {{}}).setdefault((str(period), person.count, {0!r}), {1})'
PARENT_1 = "_parent_indices(person, period, person.household)[0]"
SPOUSE = "_ssi_established_spouse_indices(person, period, first, second)"
MARRIED = "_ssi_established_marriage(person, period, co_resident=True)"
FROM_PARENT = '(person.simulation.parent_branch.calculate("{0}", period) if getattr(person.simulation, "parent_branch", None) is not None else {1})'
# name: (file, text, replacement)
BREAKS = {
    "parent row kept outside Core": (PERSON + "co_resident_parent_1_index.py", "return " + PARENT_1, "return " + KEEP.format("p1", PARENT_1)),
    "spouse row kept outside Core": (SSI + "resources/deemed/ssi_co_resident_spouse_index.py", "return " + SPOUSE, "return " + KEEP.format("s", SPOUSE)),
    "a branch copies its parent's spouse row": (SSI + "resources/deemed/ssi_co_resident_spouse_index.py", "return " + SPOUSE, "return " + FROM_PARENT.format("ssi_co_resident_spouse_index", SPOUSE)),
    "a branch copies its parent's parent row": (PERSON + "co_resident_parent_1_index.py", "return " + PARENT_1, "return " + FROM_PARENT.format("co_resident_parent_1_index", PARENT_1)),
    "marriage kept outside Core": (SSI + "status/is_ssi_married_and_co_resident.py", "return " + MARRIED, "return " + KEEP.format("m", MARRIED)),
    "spouse rows found by each caller": (SSI + "resources/deemed/_ssi_spouses.py", 'return person("ssi_co_resident_spouse_index", period.this_year)',
        'return _ssi_established_spouse_indices(person, period.this_year, person("co_resident_parent_1_index", period.this_year), person("co_resident_parent_2_index", period.this_year))'),
    "a parent's student earnings found each time": (SSI + "income/deemed/from_ineligible_parent/_ssi_parental_deemed_income.py", 'return person("ssi_student_earned_income", month)',
        "return ssi_student_earnings(person, month, parameters, _earned_for(month))"),
    "Medicaid finds student earnings each time": (MEDICAID, 'lambda month: parent_total(person("ssi_student_earned_income", month)),',
        f"lambda month: parent_total({FRESH}.ssi_student_earnings(person, month, parameters, ssi_earned_in_month(person, month))),"),
    "one spouse helper reads the month": (SSI + "resources/deemed/_ssi_spouses.py", 'return person("ssi_co_resident_spouse_index", period.this_year)', 'return person("ssi_co_resident_spouse_index", period)'),
}
if os.environ.get("CK_BREAK"):
    import importlib.machinery as machinery
    path, old, new = BREAKS.get(os.environ["CK_BREAK"], (None, None, None))
    applied = []
    if path:
        original = machinery.SourceFileLoader.get_code

        def get_code(self, fullname):
            if self.path.endswith(path):
                source = open(self.path).read()
                assert source.count(old) == 1, (path, source.count(old))
                applied.append(self.path)
                return compile(source.replace(old, new), self.path, "exec", dont_inherit=True)
            return original(self, fullname)

        machinery.SourceFileLoader.get_code = get_code
    import pytest
    import policyengine_us
    print("CHECKOUT", policyengine_us.__file__, "applied", len(applied), flush=True)
    import shutil, tempfile
    folder = tempfile.mkdtemp()  # Apart from both checkouts, so the test imports the model already loaded.
    copy = shutil.copy(TEST, folder + "/test_counts_copy.py")
    code = pytest.main(["-q", "-p", "no:cacheprovider", "--rootdir", folder, "--durations=0", "--tb=line", copy])
    print("APPLIED", len(applied), "CODE", int(code), flush=True)
    sys.exit(0)

steps = [("base", "none, on main")] + [("new", "none")] + [("new", name) for name in BREAKS]
for label, name in steps:
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{TREES[label]!r}]; runpy.run_path({S + '/ck_breaks.py'!r}, run_name='__main__')" if (S := f"{W}/out/check/scripts") else ""
    start = time.time()
    run = subprocess.run([*(CAPPED if name in BREAKS else []), sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, CK_BREAK=name, CK_TREE=TREES[label]), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = [l for l in run.stdout.splitlines() if l.startswith(("FAILED", "ERROR", "CHECKOUT", "APPLIED")) or " passed" in l or " failed" in l or l.startswith("E ") or "Error" in l]
    print(f"== {label} | {name} | rc {run.returncode}, {time.time() - start:.0f}s", flush=True)
    print("\n".join(l[:330] for l in lines[:30]), flush=True)
    if "APPLIED" not in run.stdout:
        print(run.stdout[-3000:], flush=True)
print("BREAKS DONE", flush=True)
