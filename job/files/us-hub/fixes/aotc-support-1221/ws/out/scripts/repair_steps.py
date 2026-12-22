"""Measure what the change moves (effects), break it one line at a time (breaks),
run the test folders it touches (tests), or run its new and changed test files
(final). repair_run.py runs them all.

Writes out/other_effects.txt, out/breaks.txt, out/tests.txt and out/final_core.txt
as results arrive. A second run skips every step already written. One process
runs one broken version, so each has its own memory and time cap.
"""
import contextlib
import gc
import io
import os
import pathlib
import re
import sys

import policyengine_core
from policyengine_core.tools import test_runner
from policyengine_us import Simulation
from policyengine_us.system import system as base

STAGE = sys.argv[1]
W = pathlib.Path("/w/us-hub/fixes/aotc-support-1221/ws")
SRC = W / "repo/policyengine_us/variables/gov/irs/tax/federal_income/alternative_minimum_tax/kiddie_tax"
GOV = W / "repo/policyengine_us/tests/policy/baseline/gov"
AMT = GOV / "irs/tax/federal_income/alternative_minimum_tax"
FILES = [
    AMT / "kiddie_tax",
    AMT / "exemption/amt_exemption.yaml",
    GOV / "irs/credits/education/american_opportunity_credit/refundable_american_opportunity_credit.yaml",
    GOV / "states/ca/tax/income/alternative_minimum_tax/ca_amt_exemption.yaml",
]
A, E = "amt_kiddie_tax_applies", "estimated_care_and_support_costs"
PICK = "where(reported_support > 0, reported_support, estimated_support) * is_head"
TEST = "meets_support_test = earned_income <= support_test.rate * support"
SUM = 'return living_costs + person("qualified_tuition_expenses", period)'
FALLBACK = "where(guideline > 0, guideline, first_person.CONTIGUOUS_US)"
UPPER = "age_head < where(head_is_student, age_limit.student, age_limit.non_student)"
ORIGINAL = (W / "out/head_tests/amt_kiddie_tax_applies_original.py.txt").read_text()
B15 = "B15 a dependent's reported support switches the filer's estimate off"
BREAKS = [
    ("none (the change as written)", None, None, None),
    ("B0 the original amt_kiddie_tax_applies", A, None, ORIGINAL),
    ("B1 unreported support meets the test again", A, TEST,
     "meets_support_test = (tax_unit.sum(reported_support * is_head) <= 0) | (earned_income <= support_test.rate * support)"),
    ("B2 ignore reported support", A, PICK, "estimated_support * is_head"),
    ("B3 ignore the estimate", A, PICK, "reported_support * is_head"),
    ("B4 earnings equal to half no longer meet the test", A, TEST, TEST.replace("<=", "<")),
    ("B5 add up everyone's support, not the filer's", A, PICK, PICK.replace(" * is_head", "")),
    ("B6 leave out tuition", E, SUM, "return living_costs"),
    ("B7 leave out the guideline", E, SUM, 'return person("qualified_tuition_expenses", period)'),
    ("B8 no fallback where HHS sets no guideline", E, FALLBACK, "guideline"),
    ("B9 contiguous-states guideline everywhere", E, FALLBACK, "first_person.CONTIGUOUS_US"),
    ("B10 larger of guideline and tuition, not the sum", E, SUM,
     'return max_(living_costs, person("qualified_tuition_expenses", period))'),
    ("B11 no under-18 rule", A, "meets_age_test = under_support_test_age | (",
     "meets_age_test = (under_support_test_age & False) | ("),
    ("B12 joint returns are covered", A, "return meets_age_test & ~joint", "return meets_age_test"),
    ("B13 no upper age limit", A, UPPER, "age_head < 99"),
    ("B14 unreported support never meets the test", A, TEST,
     "meets_support_test = (tax_unit.sum(reported_support * is_head) > 0) & (earned_income <= support_test.rate * support)"),
    (B15, A, PICK,
     "where(tax_unit.project(tax_unit.sum(reported_support)) > 0, reported_support, estimated_support) * is_head"),
]
ELIG = {k: True for k in [
    "is_pursuing_credential_for_american_opportunity_credit",
    "attends_eligible_educational_institution_for_american_opportunity_credit",
    "is_enrolled_at_least_half_time_for_american_opportunity_credit",
    "has_american_opportunity_credit_1098_t_or_exception",
    "has_american_opportunity_credit_institution_ein",
]}
os.environ["PYTEST_ADDOPTS"] = "-p no:cacheprovider"


class Log:
    def __init__(self, name):
        self.path = W / "out" / name
        self.done = self.path.read_text() if self.path.exists() else ""

    def __call__(self, *x):
        with open(self.path, "a") as f:
            print(*x, file=f)

    def has(self, step):
        return f"done: {step}\n" in self.done


def variable(name, text):
    space = {}
    exec(compile(text, name + ".py", "exec"), space)
    return space[name]


def broken(name, old, new):
    system = base.clone()
    if name:
        source = (SRC / f"{name}.py").read_text()
        assert old is None or source.count(old) == 1, (name, old, source.count(old))
        system.replace_variable(variable(name, new if old is None else source.replace(old, new)))
    return system


def run_yaml(system, paths):
    text = io.StringIO()
    with contextlib.redirect_stdout(text):
        test_runner.run_tests(system, [str(p) for p in paths], {"verbose": False})
    test_runner._tax_benefit_system_cache.clear()
    lines = text.getvalue().splitlines()
    failed = [m[1] for x in lines if (m := re.match(r"^\s*Test '(.*)':$", x))]
    return lines[-1].strip("= "), failed


def simulate(system, year, state, student, others=None, status="SINGLE"):
    people = {"s": {**ELIG, "is_tax_unit_head": True, **student}, **(others or {})}
    return Simulation(tax_benefit_system=system, situation={
        "people": {n: {k: {year: v} for k, v in p.items()} for n, p in people.items()},
        "tax_units": {"t": {"members": list(people), "filing_status": {year: status}}},
        "households": {"h": {"members": list(people), "state_code": {year: state}}},
    })


def table(say, system):
    say("   earnings | child under 1(g) | refundable | non-refundable | income tax")
    for earnings in [0, 5_000, 9_825, 9_826, 12_000, 15_000, 20_000, 30_000, 36_000, 40_000, 60_000]:
        sim = simulate(system, 2025, "TX", {**FT, "employment_income": earnings})
        row = [earnings] + [float(sim.calculate(v, 2025)[0]) for v in (
            A, "refundable_american_opportunity_credit",
            "non_refundable_american_opportunity_credit", "income_tax")]
        say("  ", " | ".join(map(str, row)))


FT = dict(age=20, is_full_time_college_student=True, qualified_tuition_expenses=4_000)

# 1. What the change moves: the original variable against the new one.
say = Log("other_effects.txt")
CREDIT = "refundable_american_opportunity_credit"
MEASURES = [
    ("California 2025, wages 10,000, long-term gains 60,000, claimed as a dependent by someone else", 2025, "CA",
     {**FT, "employment_income": 10_000, "long_term_capital_gains": 60_000, "claimed_as_dependent_on_another_return": True},
     ["american_opportunity_credit", "ca_amt_exemption", "ca_amt", "state_income_tax"], {}),
    ("Texas 2017, wages 10,000, long-term gains 60,000, claimed as a dependent by someone else", 2017, "TX",
     {**FT, "employment_income": 10_000, "long_term_capital_gains": 60_000, "claimed_as_dependent_on_another_return": True},
     ["amt_exemption", "income_tax"], {}),
    ("Louisiana 2021, wages 36,000", 2021, "LA", {**FT, "employment_income": 36_000},
     ["income_tax_before_refundable_credits", "la_federal_tax_deduction", "state_income_tax", "income_tax"], {}),
    ("Iowa 2022, wages 36,000", 2022, "IA", {**FT, "employment_income": 36_000},
     ["income_tax_before_refundable_credits", "state_income_tax", "income_tax"], {}),
    ("Texas 2025, aged 18, not full-time, wages 32,000, IRA contribution 1,000", 2025, "TX",
     dict(age=18, qualified_tuition_expenses=4_000, employment_income=32_000, traditional_ira_contributions=1_000),
     ["savers_credit", "income_tax"], {}),
    ("Puerto Rico 2025, wages 20,000", 2025, "PR", {**FT, "employment_income": 20_000},
     [CREDIT, "pr_refundable_credits"], {}),
    *[(f"Texas 2025, wages {w:,}, cost of attendance 30,000", 2025, "TX",
       {**FT, "employment_income": w, "cost_of_attending_college": 30_000},
       ["pell_grant_primary_income", "pell_grant_sai", "pell_grant", "refundable_ctc", "income_tax"], {})
      for w in (12_000, 20_000, 24_000, 30_000, 33_000)],
    ("Texas 2025, wages 30,000, one child aged 1", 2025, "TX", {**FT, "employment_income": 30_000},
     ["refundable_ctc", "non_refundable_ctc", "income_tax"],
     dict(others={"c": dict(age=1, is_tax_unit_dependent=True)}, status="HEAD_OF_HOUSEHOLD")),
    ("Texas 2025, wages 7,000, child aged 1 with reported support of 10,000", 2025, "TX", {**FT, "qualified_tuition_expenses": 0, "employment_income": 7_000},
     [E, A], dict(others={"c": dict(age=1, is_tax_unit_dependent=True, care_and_support_costs=10_000)}, status="HEAD_OF_HOUSEHOLD")),
    ("Texas 2025, wages 12,000, tuition entered as 30,000 before a 26,000 scholarship", 2025, "TX",
     {**FT, "qualified_tuition_expenses": 30_000, "employment_income": 12_000}, [E, A, CREDIT], {}),
    ("Texas 2025, wages 12,000, tuition entered as 4,000 after the scholarship", 2025, "TX",
     {**FT, "employment_income": 12_000}, [E, A, CREDIT], {}),
    # Publication 501 Worksheet 2: (14,400 rent + 9,600 food + 3,600 utilities) / 4
    # people = 6,900; own clothing, medical and travel 3,100; tuition 4,000. Line 19
    # is 14,000 and line 20 is 7,000 < 8,000, so section 1(g) does not apply.
    ("Texas 2025, wages 8,000, lives with parents, support not entered", 2025, "TX",
     {**FT, "employment_income": 8_000}, [E, A, CREDIT], {}),
    ("Texas 2025, wages 8,000, lives with parents, worksheet support of 14,000 entered", 2025, "TX",
     {**FT, "employment_income": 8_000, "care_and_support_costs": 14_000}, [E, A, CREDIT], {}),
    # On campus: 13,000 housing and food + 5,400 own costs + 11,600 tuition = 30,000.
    # Half is 15,000 >= 14,000, so section 1(g) applies.
    ("Texas 2025, wages 14,000, on campus, tuition 11,600, support not entered", 2025, "TX",
     {**FT, "qualified_tuition_expenses": 11_600, "employment_income": 14_000}, [E, A, CREDIT], {}),
    ("Texas 2025, wages 14,000, on campus, tuition 11,600, worksheet support of 30,000 entered", 2025, "TX",
     {**FT, "qualified_tuition_expenses": 11_600, "employment_income": 14_000, "care_and_support_costs": 30_000}, [E, A, CREDIT], {}),
]
if STAGE == "effects" and not say.has("effects"):
    say("Original amt_kiddie_tax_applies -> the change. One made-up student each: aged 20, full-time,\n"
        "tuition 4,000, support not reported, unless the line says otherwise.")
    original = broken(A, None, ORIGINAL)
    for label, year, state, student, names, kw in MEASURES:
        say(label)
        sims = [simulate(s, year, state, student, **kw) for s in (original, base)]
        for v in names:
            try:
                a, b = [[round(float(x), 2) for x in sim.calculate(v, year)] for sim in sims]
                say(f"    {v}: {a[0]} -> {b[0]}")
            except Exception as error:
                say(f"    {v}: not computed ({type(error).__name__}: {str(error)[:120]})")
    say("done: effects")
    del original
    gc.collect()

# 2. Break the change one line at a time, in the one system in memory. argv[2] is
# the version's number, or that number and "table" for the earnings table. A
# version reaches the log only once it is complete.
if STAGE == "breaks":
    log = Log("breaks.txt")
    label, name, old, new = BREAKS[int(sys.argv[2])]
    part = sys.argv[3] if len(sys.argv) > 3 else "tests"
    lines = []
    say = lambda *x: lines.append(" ".join(map(str, x)))
    if name:
        source = (SRC / f"{name}.py").read_text()
        assert old is None or source.count(old) == 1, (name, old, source.count(old))
        base.replace_variable(variable(name, new if old is None else source.replace(old, new)))
    say("####", label, "" if part == "tests" else "(table)")
    if part == "table":
        table(say, base)
    else:
        summary, failed = run_yaml(base, FILES)
        say("  ", summary)
        for x in failed:
            say("     fails:", x)
        extra = {
            "none": ("amt_kiddie_tax_applies_original.yaml", "the original amt_kiddie_tax_applies.yaml with the new code:"),
            "B15": ("amt_kiddie_tax_applies_before_new_case.yaml", "amt_kiddie_tax_applies.yaml without the new dependent case:"),
        }.get(label.split()[0])
        if extra:
            summary, failed = run_yaml(base, [W / "out/head_tests" / extra[0]])
            say("  ", extra[1], summary)
            for x in failed:
                say("     fails:", x)
    say("   done:", label if part == "tests" else label + " (table)")
    log("\n".join(lines))

# The child tax credit split, for a student whose tax is over 1,500.
say = Log("other_effects.txt")
if STAGE == "tests" and not say.has("child tax credit"):
    original = broken(A, None, ORIGINAL)
    say("Texas 2025, wages 42,000, one child aged 1")
    sims = [simulate(s, 2025, "TX", {**FT, "employment_income": 42_000},
                     {"c": dict(age=1, is_tax_unit_dependent=True)}, "HEAD_OF_HOUSEHOLD") for s in (original, base)]
    for v in ["non_refundable_american_opportunity_credit", CREDIT, "refundable_ctc", "non_refundable_ctc", "ctc_value", "income_tax"]:
        a, b = [round(float(sim.calculate(v, 2025)[0]), 2) for sim in sims]
        say(f"    {v}: {a} -> {b}")
    say("done: child tax credit")
    del original, sims
    gc.collect()

# 3. The folders the change touches.
say = Log("tests.txt")
for folder in [
    AMT / "kiddie_tax",
    GOV / "irs/credits/education",
    AMT,
    GOV / "states/ca/tax/income/alternative_minimum_tax",
]:
    label = str(folder.relative_to(GOV))
    if STAGE != "tests" or say.has(label):
        continue
    summary, failed = run_yaml(base, [folder])
    say(label, "|", summary)
    for x in failed:
        say("     fails:", x)
    say("done:", label)
    gc.collect()

# 4. The new and changed test files, on the core release first on sys.path.
if STAGE == "final":
    say = Log("final_core.txt")
    core = pathlib.Path(policyengine_core.__file__).parents[1]
    say("core", core.name, (core / "COMMIT").read_text().strip() if (core / "COMMIT").exists() else "")
    for path in FILES:
        summary, failed = run_yaml(base, [path])
        say(str(path.relative_to(GOV)), "|", summary)
        for x in failed:
            say("     fails:", x)
        gc.collect()
    say("done:", core.name)

# 5. The two Python tests that name amt_kiddie_tax_applies, on the same release.
if STAGE == "python":
    import pytest

    say = Log("final_core.txt")
    os.environ["HYPOTHESIS_STORAGE_DIRECTORY"] = os.environ["TMPDIR"]
    for path in [W / "repo/policyengine_us/tests/test_strike_benefits_properties.py",
                 AMT / "test_child_amt_exemption_properties.py"]:
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            rc = pytest.main(["-q", f"--rootdir={W}/repo", str(path)])
        say(path.name, "| rc", int(rc), "|", text.getvalue().splitlines()[-1].strip("= "))
    say("done: python")
