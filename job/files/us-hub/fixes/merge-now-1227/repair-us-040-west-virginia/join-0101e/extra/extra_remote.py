"""On a GitHub runner: core's formula check against main, and the phone rule with charts, blank entries and arrays set later."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch"))
have = git("write-tree"); print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"): sys.exit("another tree")
git("-c", "user.name=test", "-c", "user.email=test@example.com", "commit", "-q", "-m", "change")
env = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, TREE])}
code = "import sys; sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', 'HEAD^1']; from policyengine_core.scripts.policyengine_command import main; sys.exit(main())"
r = subprocess.run([sys.executable, "-B", "-c", code], cwd=TREE, env=env, capture_output=True, text=True)
print("FORMULA CHECK rc", r.returncode, "|", (r.stdout + r.stderr)[-1500:], flush=True)

sys.path[:0] = [CORE, TREE]
import numpy as np
from policyengine_us import Simulation
NAME = "snap_has_qualifying_phone_expense"; bad = []
def homes(spm, axes=None, listed=None, years=("2024", "2025", "2026")):
    s = {"people": {n: {"age": {y: 40 for y in years}, "employment_income": {"2026": 16800}, "rent": {"2026": 7200}} for n in spm},
         "spm_units": {n: {"members": [n], **e} for n, e in spm.items() if listed is None or n in listed},
         "households": {n: {"members": [n], "state_code": {y: "WV" for y in years}} for n in spm}}
    for k in ("tax_units", "families", "marital_units"): s[k] = {n: {"members": [n]} for n in spm}
    if axes: s["axes"] = axes
    return Simulation(situation=s)
def see(label, got, want):
    got = np.asarray(got).tolist(); ok = got == want; print("OK " if ok else "BAD", label, got, "" if ok else f"expected {want}", flush=True)
    if not ok: bad.append(label)
stays = {"has_phone_expense": {"2026": True}, "phone_expense_is_prepaid_only": {"2025": True}}
changes = {"has_phone_expense": {"2026": True}, "phone_expense_is_prepaid_only": {"2025": True, "2026": False}}
axis = lambda name, lo, hi, n, i=0, p="2026": [[{"name": name, "period": p, "index": i, "min": lo, "max": hi, "count": n}]]
for spm, want in (({"a": stays, "b": changes}, [False, True]), ({"a": changes, "b": stays}, [True, False])):
    see("two homes", homes(spm).calculate(NAME, 2026), want)
    see("two homes, chart over earnings, 3 points", homes(spm, axis("employment_income", 0, 30000, 3)).calculate(NAME, 2026), want * 3)
see("chart over has_phone_expense beside an entered no", homes({"a": {}, "b": {"has_phone_expense": {"2026": False}}}, axis("has_phone_expense", 0, 1, 2)).calculate(NAME, 2026), [False, False, True, False])
see("chart over has_phone_expense alone", homes({"a": {}}, axis("has_phone_expense", 0, 1, 2)).calculate(NAME, 2026), [False, True])
see("chart over prepaid beside an entered no", homes({"a": {"has_phone_expense": {"2026": True}}, "b": {"has_phone_expense": {"2026": True}, "phone_expense_is_prepaid_only": {"2026": False}}}, axis("phone_expense_is_prepaid_only", 0, 1, 2)).calculate(NAME, 2026), [True, True, False, True])
see("blank entries", homes({"a": {"has_phone_expense": {"2026": None}, "phone_expense": {"2026": 600}, "phone_expense_is_prepaid_only": {"2026": None}}, "b": {"has_phone_expense": {"2026": False}, "phone_expense_is_prepaid_only": {"2026": False}}, "c": {"has_phone_expense": {"2026": True}, "phone_expense_is_prepaid_only": {"2025": True, "2026": None}}}).calculate(NAME, 2026), [True, False, False])
see("the default false entered for everybody", homes({"a": {"phone_expense": {"2026": 600}, "phone_expense_is_prepaid_only": {"2026": False}}, "b": {"phone_expense": {"2026": 0}, "phone_expense_is_prepaid_only": {"2026": False}}}).calculate(NAME, 2026), [True, False])
see("a home in no listed unit", homes({"a": stays, "b": {}}, listed=["a"]).calculate(NAME, 2026), [False, False])
see("years: prepaid in 2024 only, asked for 2024, 2025 and 2026", [bool(homes({"a": {"has_phone_expense": {y: True for y in ("2024", "2025", "2026")}, "phone_expense_is_prepaid_only": {"2024": True}}, "b": {"phone_expense_is_prepaid_only": {"2026": False}}}).calculate(NAME, y)[0]) for y in (2024, 2025, 2026)], [False] * 3)
see("a year before the entry", homes({"a": {"has_phone_expense": {"2024": True}, "phone_expense_is_prepaid_only": {"2025": True}}}).calculate(NAME, 2024), [True])
sim = homes({"a": {}, "b": {}}); sim.set_input("has_phone_expense", 2026, np.array([True, True])); sim.set_input("phone_expense_is_prepaid_only", 2025, np.array([True, False]))
see("arrays, as in a data file", sim.calculate(NAME, 2026), [False, True])
sim = homes({"a": {"has_phone_expense": {"2026": True}}, "b": {"phone_expense": {"2026": 600}}}); sim.set_input("has_phone_expense", 2026, np.array([False, False]))
see("a yes changed to no by an array after the entry", sim.calculate(NAME, 2026), [False, True])
print("EXTRA", "FAILED: " + "; ".join(bad) if bad else "passed"); sys.exit(1 if bad or r.returncode else 0)
