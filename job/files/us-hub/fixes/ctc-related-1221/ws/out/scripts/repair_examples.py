# The households quoted in the description and the issue, on main and on the changed code.
import json, pathlib, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
MAIN = "2a192a8815411c5eb3128bda29069cfb8ae738d7"
own, other = {}, {"is_related_to_head_or_spouse": False}
itin = {"ssn_card_type": "OTHER_NON_CITIZEN"}
CASES = [  # label, state, year, wages, child age, child inputs, filer inputs, outputs
    ("IL issue", "IL", 2025, 8_000, 10, other, {}, ["eitc", "il_eitc", "il_ctc"]),
    ("IL issue 2024", "IL", 2024, 8_000, 10, other, {}, ["eitc", "il_eitc", "il_ctc"]),
    ("CO issue 2022", "CO", 2022, 24_000, 2, other, {}, ["co_ctc"]),
    ("CO issue 2023", "CO", 2023, 24_000, 2, other, {}, ["co_ctc"]),
    ("CO 2024", "CO", 2024, 24_000, 2, other, {}, ["co_ctc"]),
    ("NY issue 2025", "NY", 2025, 40_000, 10, other, {}, ["ny_ctc"]),
    ("NY issue 2026", "NY", 2026, 40_000, 10, other, {}, ["ny_ctc"]),
    ("NY body 50k", "NY", 2024, 50_000, 10, other, {}, ["ctc_value", "income_tax", "ny_ctc"]),
    ("NY body 20k", "NY", 2024, 20_000, 10, other, {}, ["ctc_value", "income_tax", "ny_ctc"]),
    ("OR body", "OR", 2026, 20_000, 2, other, {}, ["or_ctc"]),
    ("ID", "ID", 2025, 40_000, 10, other, {}, ["id_ctc", "state_income_tax"]),
    ("NC", "NC", 2024, 35_000, 10, other, {}, ["nc_child_deduction", "state_income_tax"]),
    ("OK", "OK", 2024, 40_000, 10, other, {}, ["ctc_value", "ok_child_care_child_tax_credit", "state_income_tax"]),
    ("US 2020", "TX", 2020, 40_000, 10, other, {}, ["rrc_cares", "rrc_caa", "ctc_value"]),
    ("US 2021", "TX", 2021, 40_000, 10, other, {}, ["rrc_arpa", "ctc_value"]),
    ("AL", "AL", 2024, 40_000, 10, other, {}, ["al_federal_income_tax_deduction", "income_tax", "state_income_tax"]),
    ("MO", "MO", 2024, 40_000, 10, other, {}, ["mo_federal_income_tax_deduction", "income_tax", "state_income_tax"]),
    ("OR deduction", "OR", 2024, 40_000, 10, other, {}, ["or_federal_tax_liability_subtraction", "income_tax", "state_income_tax"]),
    ("OR deduction, no premium credit", "OR", 2024, 40_000, 10, other, {}, ["or_federal_tax_liability_subtraction", "income_tax", "state_income_tax"]),
    ("OR deduction, no premium credit, own child", "OR", 2024, 40_000, 10, own, {}, ["or_federal_tax_liability_subtraction", "income_tax", "state_income_tax"]),
    ("PR", "PR", 2025, 40_000, 10, other, {}, ["pr_refundable_ctc"]),
    ("UT unrelated", "UT", 2026, 40_000, 2, other, {}, ["ut_ctc_potential", "ut_total_dependents"]),
    ("UT child ITIN", "UT", 2026, 40_000, 2, itin, {}, ["ut_ctc_potential", "ut_total_dependents", "ctc_value"]),
    ("UT child and filer ITIN", "UT", 2026, 40_000, 2, itin, itin, ["ut_ctc_potential", "ut_total_dependents", "ctc_value"]),
]


def work(tree):
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
    from policyengine_us import CountryTaxBenefitSystem, Simulation
    system = CountryTaxBenefitSystem()
    out = {}
    for label, state, year, wages, age, child, filer, names in CASES:
        y = lambda d: {k: {year: v} for k, v in d.items()}
        s = {"people": {"f": y({"age": 35, "is_tax_unit_head": True, "employment_income": wages, **filer}), "c": y({"age": age, "is_tax_unit_dependent": True, **child})}}
        for e in ("tax_units", "spm_units", "families"):
            s[e] = {"u": {"members": ["f", "c"]}}
        if "no premium credit" in label:
            s["tax_units"]["u"]["takes_up_aca_if_eligible"] = {year: False}
        s["marital_units"] = {"a": {"members": ["f"]}, "b": {"members": ["c"]}}
        s["households"] = {"h": {"members": ["f", "c"], "state_code": {year: state}}}
        sim = Simulation(situation=s, tax_benefit_system=system)
        out[label] = {n: round(float(sim.calculate(n, year).sum()), 2) if n in system.variables else "no such variable" for n in names}
    print("RESULT" + json.dumps(out))


if sys.argv[1:2] == ["work"]:
    work(sys.argv[2])
    sys.exit()
CORE = next(p for p in sys.path if "runtime/core" in p)
before = WS / "tmp/examples-main"
before.mkdir(parents=True)
subprocess.run(["bash", "-c", f"git -C {REPO} archive {MAIN} policyengine_us pyproject.toml | tar -x -C {before}"], check=True)
code = "import sys,runpy; core,tree,script=sys.argv[1:]; sys.path[:0]=[core,tree]; sys.argv=[script,'work',tree]; runpy.run_path(script, run_name='__main__')"
got = []
for tree in (before, REPO):
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code, CORE, str(tree), __file__], capture_output=True, text=True)
    if "RESULT" not in done.stdout:
        print(done.stdout[-2000:], done.stderr[-4000:])
        sys.exit(1)
    got.append(json.loads(done.stdout.split("RESULT")[1]))
for case in CASES:
    print(case[0], case[1:5], case[5] or "own", case[6], "| " + "; ".join(f"{n}: {got[0][case[0]][n]} -> {got[1][case[0]][n]}" for n in case[7]))
