"""Own cases for the Maine TANF change: hand-worked values, months around each date, missing inputs, readers, and main for comparison."""
import json, os, pathlib, re, subprocess, sys

WS = pathlib.Path("/w/us-hub/fixes/pr-1221/11104/ws")
REPO = WS / "repo"
MAIN = "20a2bd7f49e1b1bd34532465a792040caa2ce311"
CHILD = r'''
import sys, json, numpy as np
sys.path.insert(0, sys.argv[1])
import policyengine_us
assert policyengine_us.__file__.startswith(sys.argv[1]), policyengine_us.__file__
from policyengine_us import Simulation
YEARS = ["2014", "2015", "2020", "2021", "2022", "2023", "2024", "2025", "2026", "2027"]
def yr(v, ys): return {k: v for k in ys}
def house(people, year, state="ME", marital=None, spm=None):
    ys = [str(year)]
    ms = [f"{year}-{m:02d}" for m in range(1, 13)]
    out = {}
    for name, p in people.items():
        q = {}
        for k, v in p.items():
            q[k] = yr(v, ms) if k in ("receives_ssi", "ssi", "is_pregnant") else yr(v, ys)
        out[name] = q
    names = list(people)
    pairs = marital or [[n] for n in names]
    s = {"people": out, **{g: {"u": {"members": names}} for g in ("tax_units", "spm_units", "families")},
         "marital_units": {"m%d" % i: {"members": p} for i, p in enumerate(pairs)},
         "households": {"u": {"members": names, "state_code": yr(state, ys)}}}
    for k, v in (spm or {}).items():
        s["spm_units"]["u"][k] = yr(v, ys)
    return Simulation(situation=s)
A = {"age": 30}
H = {"is_tax_unit_head_or_spouse": True}
C8 = {"age": 8, "is_tax_unit_dependent": True}
S = {"age": 30, "receives_ssi": True, **H}
cases = {}
def case(name, people, year, months, want, **k):
    cases[name] = (people, year, months, want, k)
# name, people, year, months, {variable: [by month]}
V = "me_tanf"
case("two parents, one on SSI with $300 SS, other earns $1,000; two children", {
    "a": {**S, "social_security": 3600}, "b": {**A, **H, "employment_income_before_lsr": 12000}, "c": C8, "d": {**C8, "age": 1}}, 2026, [10],
    {"me_tanf_assistance_unit_size": [3], "me_tanf_child_only": [0], "me_tanf_countable_income": [446], V: [632]}, marital=[["a", "b"], ["c"], ["d"]])
case("SSI caretaker $400 SS, child has $100 SS", {"a": {**S, "social_security": 4800}, "c": {**C8, "social_security": 1200}}, 2026, [9, 10],
    {"me_tanf_countable_income": [100, 100], V: [196, 203]})
case("child support on the child", {"a": S, "c": {**C8, "child_support_received": 3600}}, 2026, [10], {"me_tanf_countable_income": [250], V: [53]})
case("child support on both, $30 and $15", {"a": {**S, "child_support_received": 360}, "c": {**C8, "child_support_received": 180}}, 2026, [10], {"me_tanf_countable_income": [0], V: [267]})
case("SSI caretaker and nine children", {"a": S, **{"c%d" % i: C8 for i in range(9)}}, 2026, [9, 10],
    {"me_tanf_assistance_unit_size": [9, 9], "me_tanf_standard_of_need": [2446, 2506], V: [2131, 2191]})
for y, m, son, mx in ((2014, 1, 294, 230), (2015, 1, 294, 230), (2020, 9, 354, 290), (2020, 10, 212, 176), (2021, 9, 212, 176), (2021, 10, 214, 178), (2022, 9, 214, 178),
                      (2022, 10, 224, 188), (2023, 9, 224, 188), (2023, 10, 241, 205), (2024, 9, 241, 205), (2024, 10, 290, 254), (2025, 9, 290, 254), (2025, 10, 296, 260), (2026, 9, 296, 260), (2026, 10, 303, 267), (2027, 6, 303, 267)):
    case(f"SSI caretaker and child {y}-{m:02d}", {"a": S, "c": C8}, y, [m], {"me_tanf_standard_of_need": [son], "me_tanf_maximum_benefit": [mx], V: [mx]})
for y, m, son, mx in ((2025, 9, 769, 669), (2025, 10, 786, 686), (2026, 9, 786, 686), (2026, 10, 805, 705), (2027, 6, 805, 705)):
    case(f"parent and child {y}-{m:02d}", {"a": {**A, **H}, "c": C8}, y, [m], {"me_tanf_standard_of_need": [son], "me_tanf_maximum_benefit": [mx], V: [mx]})
case("minor parent 17 with baby", {"a": {"age": 17, **H}, "c": {**C8, "age": 1}}, 2026, [10], {"me_tanf_child_only": [0], V: [705]})
case("minor parent 17 with baby and grandmother on SSI", {"g": {"age": 60, "receives_ssi": True, **H}, "a": {"age": 17}, "c": {**C8, "age": 1}}, 2026, [10], {"me_tanf_child_only": [1], V: [509]})
case("grandmother on SSI with $500 SS, parent, child", {"g": {"age": 70, "receives_ssi": True, "social_security": 6000}, "a": {**A, **H}, "c": C8}, 2026, [10], {"me_tanf_assistance_unit_size": [2], V: [705]})
case("senior 18, secondary, full-time flag left out", {"a": S, "c": {"age": 18, "is_in_secondary_school": True}}, 2026, [10], {"me_tanf_child_only": [1], V: [267]})
case("senior 18, secondary and full time", {"a": S, "c": {"age": 18, "is_in_secondary_school": True, "is_full_time_student": True}}, 2026, [10], {"me_tanf_child_only": [1], V: [267]})
case("student 20 full time plus child 8", {"a": S, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True}, "c": C8}, 2026, [10], {"me_tanf_child_only": [1], V: [509]})
case("student 20 full time alone with caretaker on SSI", {"a": S, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True}}, 2026, [10], {"me_tanf_child_only": [1], V: [0]})
case("child support paid to a student aged 18 on SSI, parent and child 8 in unit", {"a": {**A, **H}, "b": {"age": 18, "receives_ssi": True, "is_in_secondary_school": True, "is_full_time_student": True, "child_support_received": 3600}, "c": C8}, 2026, [10], {"me_tanf_countable_income": [0], V: [705]})
case("disabled caretaker, model computes SSI", {"a": {"age": 40, "is_ssi_disabled": True, **H}, "c": C8}, 2026, [10], {"me_tanf_assistance_unit_size": [1], V: [267]})
case("disabled caretaker who does not take up SSI", {"a": {"age": 40, "is_ssi_disabled": True, "takes_up_ssi_if_eligible": False, **H}, "c": C8}, 2026, [10], {"me_tanf_assistance_unit_size": [2], V: [705]})
case("married couple both on SSI and two children", {"a": {**S, "is_ssi_disabled": True}, "b": {**S, "is_ssi_disabled": True}, "c": C8, "d": C8}, 2026, [10], {"me_tanf_assistance_unit_size": [2], "me_tanf_child_only": [1], V: [509]}, marital=[["a", "b"], ["c"], ["d"]])
case("disabled child, parent earns $900", {"a": {**A, **H, "employment_income_before_lsr": 10800}, "b": {**C8, "is_ssi_disabled": True}, "c": C8}, 2026, [10], {"me_tanf_assistance_unit_size": [2], "me_tanf_countable_income": [396], V: [409]})
case("all on SSI", {"a": S, "c": {**C8, "receives_ssi": True}}, 2026, [10], {"me_tanf_assistance_unit_size": [0], V: [0]})
case("Texas", {"a": S, "c": C8}, 2026, [10], {"me_tanf_assistance_unit_size": [0], "me_tanf_is_assistance_unit_member": [0], V: [0]}, state="TX")
case("SSI caretaker earns $500, no other income", {"a": {**S, "employment_income_before_lsr": 6000}, "c": C8}, 2026, [10], {"me_tanf_countable_income": [0], V: [267]})
case("one of two parents on SSI, other earns $1,000, child care $200", {
    "a": S, "b": {**A, **H, "employment_income_before_lsr": 12000}, "c": C8, "d": {**C8, "age": 1}}, 2026, [10], {"me_tanf_countable_income": [246], V: [832]}, spm={"childcare_expenses": 2400})
only = sys.argv[3] == "main"
res = {}
for name, (people, year, months, want, k) in cases.items():
    row = {}
    try:
        sim = house(people, year, **k)
    except Exception as e:
        res[name] = {"error": str(e)[:200]}; continue
    for v, exp in want.items():
        if v not in sim.tax_benefit_system.variables:
            continue
        got = []
        for m in months:
            a = np.asarray(sim.calculate(v, f"{year}-{m:02d}")).astype(float)
            got.append(round(float(a.sum()), 2))
        row[v] = [got, exp]
    for v in ("snap", "household_net_income", "ssi", "tanf"):
        try:
            p = f"{year}-{months[-1]:02d}" if sim.tax_benefit_system.variables[v].definition_period == "month" else str(year)
            row["+" + v] = round(float(np.asarray(sim.calculate(v, p)).sum()), 2)
        except Exception as e:
            row["+" + v] = "ERROR " + str(e)[:150]
    res[name] = row
# the household in the description
sim = house({"a": {**S, "is_ssi_disabled": True, "social_security": 4800}, "c": C8}, 2026)
res["DESCRIPTION EXAMPLE"] = {v: [round(float(np.asarray(sim.calculate(v, f"2026-{m:02d}")).sum()), 2) for m in (1, 9, 10)] for v in ("ssi", "me_tanf", "snap")}
json.dump(res, open(sys.argv[2], "w"))
'''


def run(tree, name):
    head = "import sys; sys.path[:0]=%r\n" % [p for p in sys.path if "core-" in p]
    target = WS / "tmp" / f"own-{name}.json"
    done = subprocess.run([sys.executable, "-B", "-c", head + CHILD, str(tree), str(target), name], capture_output=True, text=True)
    if done.returncode:
        print(name, "FAILED", done.stderr[-3000:])
        return None
    return json.loads(target.read_text())


new = run(REPO, "new")
bad = 0
for name, row in (new or {}).items():
    if name.startswith("DESC"):
        print("NEW ", name, row)
        continue
    wrong = {v: x for v, x in row.items() if isinstance(x, list) and [float(a) for a in x[0]] != [float(b) for b in x[1]]}
    bad += bool(wrong) or "error" in row
    print("DIFF" if wrong or "error" in row else "ok  ", name, "| got,expected:", wrong or {v: x[0] for v, x in row.items() if isinstance(x, list)}, {k: v for k, v in row.items() if k[0] == "+"}, row.get("error", ""))
print("cases", len(new or {}) - 1, "differ from my hand value:", bad)
path = WS / "tmp/main-tree"
subprocess.run(["git", "-C", str(REPO), "worktree", "add", "-f", "--detach", str(path), MAIN], check=True, capture_output=True)
old = run(path, "main")
for name, row in (old or {}).items():
    print("MAIN", name, row if name.startswith("DESC") else {v: (x[0] if isinstance(x, list) else x) for v, x in row.items()})

# Undo more pieces, one at a time, and count failing cases in the changed files.
T = "policyengine_us/tests/policy/baseline/gov/states/me/dhhs/tanf"
V = "policyengine_us/variables/gov/states/me/dhhs/tanf"
P = "policyengine_us/parameters/gov/states/me/dhhs/tanf"
YAML = r'''
import sys
sys.path.insert(0, sys.argv[1])
import policyengine_us
assert policyengine_us.__file__.startswith(sys.argv[1])
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[2:], {"verbose": False}))
'''


def tests(name):
    head = "import sys; sys.path[:0]=%r\n" % [p for p in sys.path if "core-" in p]
    done = subprocess.run([sys.executable, "-B", "-c", head + YAML, str(REPO), str(REPO / T)], capture_output=True, text=True)
    text = done.stdout + done.stderr
    print(f"-- {name}: rc {done.returncode}", re.findall(r"^=.*(?:passed|failed).*$", text, re.M)[-1:], [t for t, _ in re.findall(r"Test '(.*?)':\n\s*(.*)", text)][:6], flush=True)


tests("as proposed, whole Maine TANF folder")
MUTANTS = [
    ("October 2025 size 3 need stays at 1,030", f"{P}/standard_of_need/amount.yaml", "  2025-10-01: 1_052\n", ""),
    ("October 2026 extra-person grant stays at 234", f"{P}/maximum_benefit/additional_person.yaml", "  2026-10-01: 241\n", ""),
    ("child-only October 2023 size 1 grant wrong", f"{P}/maximum_benefit/child_only_amount.yaml", "  2023-10-01: 205\n", "  2023-10-01: 250\n"),
    ("child-only October 2021 size 1 need wrong", f"{P}/standard_of_need/child_only_amount.yaml", "  2021-10-01: 214\n", "  2021-10-01: 241\n"),
    ("child-only October 2024 size 1 grant wrong", f"{P}/maximum_benefit/child_only_amount.yaml", "  2024-10-01: 254\n", "  2024-10-01: 245\n"),
    ("need formula ignores child-only", f"{V}/me_tanf_standard_of_need.py", "                p.standard_of_need.child_only_amount[capped_size],", "                base_amount,"),
    ("grant formula ignores child-only", f"{V}/me_tanf_maximum_benefit.py", "                p.maximum_benefit.child_only_amount[capped_size],", "                base_amount,"),
    ("non-student limit 19", f"{P}/dependent_child_age_limit/non_student.yaml", "1997-06-12: 18", "1997-06-12: 19"),
    ("$50 taken from all support in the household", f"{V}/income/unearned/me_tanf_countable_unearned_income.py", "spm_unit.sum(counted_child_support), p.child", "spm_unit.sum(child_support), p.child"),
    ("size counts everyone", f"{V}/me_tanf_assistance_unit_size.py", "return size - spm_unit.sum(~member)", "return size"),
]
for name, file, was, now in MUTANTS:
    file = REPO / file
    text = file.read_text()
    assert text.count(was) == 1, (name, text.count(was))
    file.write_text(text.replace(was, now))
    try:
        tests("undo: " + name)
    finally:
        file.write_text(text)
