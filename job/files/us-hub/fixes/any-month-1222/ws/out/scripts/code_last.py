"""Last checks: one California person, Illinois public housing, a Head Start repair, a shorter helper, the repaired ACP test, then the clocks."""
import re, shutil, subprocess, sys, time

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from code_lib import BASE, HERE, OUT, REPO, TMP, changed, child, main_tree

FIXED = TMP / "fixed-tree"
HEAD = "policyengine_us/variables/gov/hhs/head_start/is_head_start_categorically_eligible.py"
ACP = "policyengine_us/tests/policy/baseline/gov/fcc/test_vectorization.py"


def report(name, code):
    print(f"===== {name} exit {code}\n" + (OUT / f"{name}.log").read_text(errors="replace")[-6000:], flush=True)


if len(sys.argv) < 2:
    main_tree()
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copytree(REPO, FIXED, ignore=shutil.ignore_patterns(".git"), symlinks=True)
    text = (FIXED / HEAD).read_text()
    old = "(add(person.spm_unit, period, list(HEAD_START_REPORTED_ASSISTANCE)) > 0)"
    assert old in text
    (FIXED / HEAD).write_text(text.replace(old, "any_month(person.spm_unit, period, HEAD_START_REPORTED_ASSISTANCE)"))
    text = (FIXED / ACP).read_text()
    old = '    monkeypatch.setattr(acp_module, "add", fake_add)\n'
    assert old in text
    (FIXED / ACP).write_text(text.replace(old, '    monkeypatch.setattr(\n        acp_module, "any_month", lambda *arguments: fake_add(*arguments) > 0\n    )\n'))
    runner = TMP / "yaml_last.py"
    runner.write_text("import sys\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\n"
                      "sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {'verbose': False}))\n")
    pyrun = TMP / "py_last.py"
    pyrun.write_text("import sys, pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', *sys.argv[1:]]))\n")
    tests = "policyengine_us/tests/policy/baseline/gov/hhs/head_start"
    python = [p for p in subprocess.run(["git", "-C", str(REPO), "grep", "-lE", "head_start_qualifying_months|is_head_start_categorically_eligible", "--", "policyengine_us/tests/*.py"], capture_output=True, text=True).stdout.split()]
    print("Head Start Python tests:", python, flush=True)
    jobs = [("california-main", BASE, HERE / "code_california.py", ["main"]), ("california-new", REPO, HERE / "code_california.py", ["new"]),
            ("cases-main", BASE, HERE / "code_last.py", ["cases"]), ("cases-new", REPO, HERE / "code_last.py", ["cases"]), ("cases-fixed", FIXED, HERE / "code_last.py", ["cases"]),
            ("headstart-yaml-fixed", FIXED, runner, [FIXED / tests]), ("acp-test-fixed", FIXED, pyrun, [f"--rootdir={FIXED}", FIXED / ACP]),
            ("headstart-py-fixed", FIXED, pyrun, [f"--rootdir={FIXED}", *[FIXED / p for p in python]])]
    running, waiting = [], list(jobs)
    while running or waiting:
        while waiting and len(running) < 3:
            name, tree, script, args = waiting.pop(0)
            running.append((name, child(tree, script, *args, log=OUT / f"{name}.log")))
        for item in [r for r in running if r[1].poll() is not None]:
            running.remove(item)
            report(item[0], item[1].returncode)
        time.sleep(1)
    rules = ",".join(p.rsplit("/", 1)[1][:-3] for p in changed())
    for order, copies in (("deemed", 40), ("rules", 14), ("net", 14), ("rules", 40)):
        for turn in (1, 2) if order == "deemed" else (1,):
            for label, tree in (("main", BASE), ("new", REPO)):
                name = f"clock-{order}-{copies}-{label}-{turn}"
                code = child(tree, HERE / "code_clock.py", order, label, rules, copies, log=OUT / f"{name}.log").wait()
                report(name, code)
    sys.exit()

import numpy as np
import policyengine_us
from code_lib import households, set_flags
from policyengine_us import Simulation
from policyengine_us.model_api import MONTH, add
from policyengine_us.system import system

print("tree", policyengine_us.__file__.split("/policyengine_us/")[0].rsplit("/", 1)[1])


def months(on, year=2026):
    return {f"{year}-{m:02d}": m in on for m in range(1, 13)}


print("# family with a child of 4 and $150,000 of wages; the child reports SSI")
for title, on in (("no month", []), ("every month", range(1, 13)), ("December", [12]), ("January to November", range(1, 12)), ("June", [6])):
    for flag in ("receives_ssi", "receives_snap", "receives_tanf"):
        if flag != "receives_ssi" and title != "June":
            continue
        kid, unit = {"age": {"2026": 4}}, {"members": ["p", "k"]}
        (kid if flag == "receives_ssi" else unit)[flag] = months(on)
        sim = Simulation(situation=dict(people={"p": {"age": {"2026": 35}, "employment_income": {"2026": 150000}}, "k": kid}, spm_units={"s": unit},
                                        households={"h": {"members": ["p", "k"], "state_code": {"2026": "OH"}}}))
        print("  ", flag, title, "qualifies", bool(sim.calculate("is_head_start_categorically_eligible", 2026)[1]), "months", int(sim.calculate("head_start_qualifying_months", 2026)[1]),
              "Head Start", round(float(sim.calculate("head_start", 2026)[1]), 2), "household benefits", round(float(sim.calculate("household_benefits", 2026)[0]), 2))

print("# Illinois: two SPM units share a home; public housing is recorded for the home, SSI for one person of the second unit in June")
for title, housing, ssi in (("neither", False, []), ("public housing", True, []), ("SSI in June", False, [6]), ("SSI in December", False, [12])):
    sim = Simulation(situation=dict(people={k: {"age": {"2026": 40}, "employment_income": {"2026": 90000}, "receives_ssi": months(ssi if k == "c" else [])} for k in "abc"},
                                    spm_units={"s": {"members": ["a", "b"]}, "t": {"members": ["c"]}},
                                    households={"h": {"members": ["a", "b", "c"], "state_code": {"2026": "IL"}, "is_in_public_housing": {"2026": housing}}}))
    print("  ", title, sim.calculate("il_ihwap_categorically_eligible", 2026).tolist())

try:
    from policyengine_us.tools.general import any_month
except ImportError:
    sys.exit()


def shorter(entity, period, variables):
    """The same answer in one pass."""
    names = [variables] if isinstance(variables, str) else variables
    look = entity.entity.get_variable
    flags = [n for n in names if look(n).definition_period == MONTH and look(n).value_type is bool]
    met = add(entity, period, [n for n in names if n not in flags]) > 0
    for month in period.get_subperiods(MONTH):
        met = met | (add(entity, month, flags) > 0)
    return met


from policyengine_core.periods import period as P

sim = Simulation(situation=households(400, 5, 2026, system))
set_flags(sim, 2026, "vary", 5)
year = P("2026")
for entity, path in (("spm_unit", "gov.fcc.acp.categorical_eligibility"), ("spm_unit", "gov.fcc.lifeline.categorical_eligibility"), ("spm_unit", "gov.fcc.lifeline.tribal_categorical_eligibility"),
                     ("tax_unit", "gov.ed.pell_grant.efc.simplified.benefits"), ("household", "gov.states.ca.cpuc.care.eligibility.categorical"), ("household", "gov.states.ca.cpuc.care.eligibility.tribal_categorical"),
                     ("spm_unit", "gov.states.dc.dhs.power.disqualifying_benefits"), ("spm_unit", "gov.states.il.dceo.ihwap.eligibility.categorical_eligibility"), ("person", "gov.usda.disabled_programs"),
                     ("person", None), ("spm_unit", None)):
    node = system.parameters
    for part in (path or "").split("."):
        node = getattr(node, part) if part else node
    names = node("2026-01-01") if path else "receives_ssi"
    population = sim.populations[entity]
    print("shorter helper", entity, path or names, "same answers", bool((any_month(population, year, names) == shorter(population, year, names)).all()), "true", int(any_month(population, year, names).sum()))
