"""Rules with more than one changed line: each line put back alone. Then three list rules the change leaves on December."""
import pathlib, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
V = "policyengine_us/variables/gov/"
Y = "policyengine_us/tests/policy/baseline/gov/"
ACP, LIFE = V + "fcc/acp/is_acp_eligible.py", V + "fcc/lifeline/is_lifeline_eligible.py"
HI, NY = "states/hi/dhs/liheap/hi_liheap_eligible", "states/ny/otda/heap/eligibility/ny_heap_"
CARE = V + "states/ca/cpuc/care/eligibility/ca_care_categorically_eligible.py"
LINES = [
    (ACP, "categorically_eligible = any_month(\n            spm_unit, period, fcc.acp.categorical_eligibility\n        )", "categorically_eligible = add(spm_unit, period, fcc.acp.categorical_eligibility) > 0", "fcc/acp/is_acp_eligible"),
    (ACP, "any_month(\n            spm_unit, period, fcc.lifeline.categorical_eligibility\n        )", "add(spm_unit, period, fcc.lifeline.categorical_eligibility) > 0", "fcc/acp/is_acp_eligible"),
    (ACP, "any_month(\n            spm_unit, period, fcc.lifeline.tribal_categorical_eligibility\n        )", "add(spm_unit, period, fcc.lifeline.tribal_categorical_eligibility) > 0", "fcc/acp/is_acp_eligible"),
    (LIFE, "any_month(\n            spm_unit, period, p.categorical_eligibility\n        )", "add(spm_unit, period, p.categorical_eligibility) > 0", "fcc/lifeline/is_lifeline_eligible"),
    (LIFE, "any_month(\n            spm_unit, period, p.tribal_categorical_eligibility\n        )", "add(spm_unit, period, p.tribal_categorical_eligibility) > 0", "fcc/lifeline/is_lifeline_eligible"),
    (V + HI + ".py", 'person("ssi", june)', 'person("ssi", period)', HI),
    (V + HI + ".py", 'person("receives_ssi", june)', 'person("receives_ssi", period)', HI),
    (V + NY + "categorically_eligible.py", 'person("ssi", period.first_month)', 'person("ssi", period)', NY + "categorically_eligible"),
    (V + NY + "categorically_eligible.py", '"receives_ssi", period.first_month', '"receives_ssi", period', NY + "categorically_eligible"),
    (V + NY + "is_excluded_person.py", 'person("ssi", period.first_month)', 'person("ssi", period)', NY + "household_size"),
    (V + NY + "is_excluded_person.py", '"receives_ssi", period.first_month', '"receives_ssi", period', NY + "household_size"),
]
if len(sys.argv) < 2:
    from chk_lib import BASE, HERE, OUT, REPO, TMP, child, run_all, with_change, worktree

    worktree(BASE)
    tree = with_change(TMP / "chk-lines")
    for number, (path, old, new, test) in enumerate(LINES, 1):
        file = tree / path
        text = file.read_text()
        assert text.count(old) == 1, (path, old, text.count(old))
        file.write_text(text.replace(old, new))
        log = OUT / f"line-{number}.log"
        code = child(tree, HERE / "chk_tests.py", "yaml", tree / (Y + test + ".yaml"), log=log).wait()
        file.write_text(text)
        print(number, path.rsplit("/", 1)[1], "|", new[:80], "| exit", code, [s for s in log.read_text().splitlines() if " passed" in s or " failed" in s][-1:], flush=True)
    run_all([("left-main", BASE, HERE / "chk_lines.py", ["main"]), ("left-new", REPO, HERE / "chk_lines.py", ["new"])], 2)
    for x in ("main", "new"):
        print((OUT / f"left-{x}.log").read_text()[-5000:])
    sys.exit()
import numpy as np
from chk_lib import households, set_flags
from policyengine_us import Simulation

print("##", sys.argv[1])
ON = {"no month": [], "every month": range(1, 13), "January to November": range(1, 12), "December": [12]}
table = lambda on: {f"2026-{m:02d}": m in on for m in range(1, 13)}
for state, flag, group, outputs in (("TX", "receives_snap", "unit", ["tx_dart_reduced_fare_program_eligible", "tx_dart_benefit_person"]), ("TX", "receives_wic", "person", ["tx_dart_reduced_fare_program_eligible"]),
                                   ("MA", "receives_snap", "unit", ["ma_mbta_enrolled_in_applicable_programs", "ma_mbta_income_eligible_reduced_fare_eligible"]), ("OH", "receives_snap", "unit", ["meets_school_meal_categorical_eligibility", "is_lifeline_eligible"])):
    for title, on in ON.items():
        person, unit = {"age": {"2026": 40}, "employment_income": {"2026": 90_000}}, {"members": ["a"]}
        (person if group == "person" else unit)[flag] = table(on)
        sim = Simulation(situation=dict(people={"a": person}, spm_units={"s": unit}, households={"h": {"members": ["a"], "state_code": {"2026": state}}}))
        print(state, flag, title, {n: float(sim.calculate(n, 2026)[0]) for n in outputs if n in sim.tax_benefit_system.variables}, flush=True)
# The one Hawaii unit whose answer differs from main with June filled in.
for mode in ("vary", "june"):
    sim = Simulation(situation=households(330, 40971, 2026))
    set_flags(sim, 2026, mode, 40971)
    names = ["hi_liheap_eligible", "snap", "tanf", "general_assistance", "ssi", "hi_liheap_countable_income", "receives_housing_assistance", "hi_liheap_disabled_member"]
    unit = sim.populations["spm_unit"]
    out = {}
    for n in names:
        if n in sim.tax_benefit_system.variables:
            value = np.asarray(sim.calculate(n, 2026)).astype(float)
            out[n] = round(float(value[106] if sim.tax_benefit_system.variables[n].entity.key == "spm_unit" else value[unit.members_entity_id == 106].sum()), 1)
    out["SSI in June"] = float(np.asarray(sim.calculate("ssi", "2026-06"))[unit.members_entity_id == 106].sum())
    print(mode, out, flush=True)
