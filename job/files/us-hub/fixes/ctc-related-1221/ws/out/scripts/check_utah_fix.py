# On a copy: count a Utah child when either the old child test or any section 24 amount says so. Then Montana's old deduction for a low federal tax.
import json, pathlib, re, shutil, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
MAIN = "2a192a8815411c5eb3128bda29069cfb8ae738d7"
ON = "2021-01-01.2100-12-31"
P = "gov.irs.credits.ctc."
REFORMS = {
    "none": {},
    "afa": {"gov.contrib.congress.afa.in_effect": {"2025-01-01.2100-12-31": True}},
    "no federal amounts": {P + "amount.base[0].amount": {ON: 0}, P + "amount.adult_dependent": {ON: 0}},
}
ITIN = {"ssn_card_type": "OTHER_NON_CITIZEN", "has_tin": True}
NONE = {"ssn_card_type": "NONE", "has_tin": False}
KINDS = {"related": {}, "unrelated": {"is_related_to_head_or_spouse": False}, "related ITIN": ITIN, "related no TIN": NONE}
CASES = [(r, "UT", y, 40_000, 2, k, f, 0) for r in REFORMS for y in (2024, 2025, 2026) for k in KINDS for f in ("citizen", "ITIN filer", "no TIN filer")]
CASES += [("none", "MT", y, w, 10, "unrelated", "citizen", gift) for y in (2020, 2022, 2023) for w in (30_000, 40_000) for gift in (0, 9_000)]
FILERS = {"citizen": {}, "ITIN filer": ITIN, "no TIN filer": NONE}


def work(tree):
    from policyengine_core.reforms import Reform
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    from policyengine_us import Simulation
    out = {}
    for reform, year in sorted({(c[0], c[2]) for c in CASES}):
        cases = [c for c in CASES if (c[0], c[2]) == (reform, year)]
        s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
        y = lambda d: {k: {year: v} for k, v in d.items()}
        base = {"is_related_to_head_or_spouse": True, "ssn_card_type": "CITIZEN", "has_tin": True, "employment_income": 0, "is_tax_unit_head": False, "is_tax_unit_dependent": False, "charitable_cash_donations": 0}
        for n, (_, state, _, wages, age, kind, filer, gift) in enumerate(cases):
            s["people"][f"f{n}"] = y({**base, "age": 35, "is_tax_unit_head": True, "employment_income": wages, "charitable_cash_donations": gift, **FILERS[filer]})
            s["people"][f"c{n}"] = y({**base, "age": age, "is_tax_unit_dependent": True, **KINDS[kind]})
            both = [f"f{n}", f"c{n}"]
            for entity in ("tax_units", "spm_units", "families"):
                s[entity][f"e{n}"] = {"members": both}
            for m in both:
                s["marital_units"][m] = {"members": [m]}
            s["households"][f"h{n}"] = {"members": both, "state_code": {year: state}}
        sim = Simulation(situation=s, reform=Reform.from_dict(REFORMS[reform], country_id="us")) if REFORMS[reform] else Simulation(situation=s)
        for name in ("ut_ctc_potential", "ctc", "income_tax", "state_income_tax"):
            for case, value in zip(cases, sim.calculate(name, year)):
                out.setdefault(json.dumps(case), {})[name] = round(float(value), 2)
    print("RESULT" + json.dumps(out))


if sys.argv[1:2] == ["work"]:
    work(sys.argv[2])
    sys.exit()
CORE = next(p for p in sys.path if "runtime/core" in p)
main = WS / "tmp/fix-main"
main.mkdir(parents=True)
subprocess.run(["bash", "-c", f"git -C {REPO} archive {MAIN} policyengine_us pyproject.toml | tar -x -C {main}"], check=True)
fixed = WS / "tmp/fix-either"
fixed.mkdir(parents=True)
shutil.copytree(REPO / "policyengine_us", fixed / "policyengine_us")
shutil.copy(REPO / "pyproject.toml", fixed)
for path in ("policyengine_us/variables/gov/states/ut/tax/income/credits/child_tax_credit/ut_ctc_potential.py", "policyengine_us/reforms/states/ut/ctc/ut_ctc_reform.py"):
    text = (fixed / path).read_text()
    old = 'child = person("ut_qualifying_dependent", period)'
    assert text.count(old) == 1
    (fixed / path).write_text(text.replace(old, 'child = person("ut_qualifying_dependent", period) | (person("ctc_qualifying_child_ignoring_filer_identification", period) & person.tax_unit("filer_meets_ctc_identification_requirements", period))'))
code = "import sys,runpy; core,tree,script=sys.argv[1:]; sys.path[:0]=[core,tree]; sys.argv=[script,'work',tree]; runpy.run_path(script, run_name='__main__')"
trees = {"main": main, "after": REPO, "either test": fixed}
jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", "-c", code, CORE, str(t), __file__], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for n, t in trees.items()}
got = {}
for name, job in jobs.items():
    text, err = job.communicate()
    if "RESULT" not in text:
        print(name, text[-2000:], err[-4000:])
        sys.exit(1)
    got[name] = json.loads(text.split("RESULT")[1])
print("order:", " | ".join(got))
for case in CASES:
    k = json.dumps(case)
    names = ("ut_ctc_potential",) if case[1] == "UT" else ("income_tax", "state_income_tax")
    print(case, "; ".join(f"{n} " + " | ".join(f"{got[t][k][n]:g}" for t in got) for n in names))
T = "policyengine_us/tests/policy/"
RUN = ("import os,sys; sys.path[:0]=[sys.argv[1],sys.argv[2]]; import policyengine_us; assert policyengine_us.__file__.startswith(sys.argv[2]); "
       "from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
       "sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(sys.argv[2], p) for p in sys.argv[3:]], {'verbose': False}))")
done = subprocess.run([sys.executable, "-I", "-B", "-c", RUN, CORE, str(fixed), T + "baseline/gov/states/ut/tax", T + "contrib/states/ut/ctc/ut_ctc_reform.yaml"], capture_output=True, text=True)
print("Utah tests on the copy: rc", done.returncode, re.findall(r"=+ .*(?:passed|failed).*", done.stdout + done.stderr)[-1:])
