"""On a GitHub runner: the final commit. New Mexico's whole test folder on two core versions, the changed test files on main, on the commit before the repair and without the condition on the older spouse,
and a few households by hand, also on an option that isn't part of the commit."""
import json, os, pathlib, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); sys.path.insert(0, str(C))
from homes import WORKER, household, member

CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/last"); W.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]; say = lambda *a: print(*a, flush=True)
FILERS = "policyengine_us/variables/gov/states/nm/tax/income/_filers.py"; FOLDER = "policyengine_us/tests/policy/baseline/gov/states/nm"
FILES = ("deductions/nm_net_capital_gains_deduction.yaml", "deductions/nm_medical_care_expense_deduction.yaml", "credits/nm_ctc_qualifying_children.yaml", "deductions/certain_dependents/nm_deduction_for_certain_dependents.yaml")
one = 'if x["status"]: t["filing_status"] = {y: x["status"]}'; assert WORKER.count(one) == 1
WORKER = WORKER.replace(one, 'st = x["status"][g] if isinstance(x["status"], list) else x["status"]\n            if st: t["filing_status"] = {y: st}')


def tree(name, sha, patch=None, want=None):
    t = W / name; git = lambda *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", str(t)], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(C / patch)); have = git("write-tree"); assert have == word(want), "another tree"; say(name, "tree:", have)
    return t


def python(t, core, code, *args):
    start = f"import os, sys\nsys.path[:0] = [{str(core)!r}, {str(t)!r}]\nos.chdir({str(t)!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *map(str, args)], capture_output=True, text=True)


def cases(t, core, *paths):
    done = python(t, core, f"""
import policyengine_core
from importlib.metadata import version
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
print("CORE", policyengine_core.__file__)
sys.exit(run_tests(CountryTaxBenefitSystem(), {[str(p) for p in paths]!r}, {{'verbose': False}}))""")
    text = done.stdout + done.stderr
    return done.returncode, next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-1500:]), text


main = word("c_main.txt")
trees = {"main": tree("main", main), "before": tree("before", main, "old.patch", "old_tree.txt"), "new": tree("new", main, "new.patch", "new_tree.txt"), "option": tree("option", main, "new.patch", "new_tree.txt")}
source = (trees["new"] / FILERS).read_text()
LIMIT = '        | (person("dependent_gross_income", period) < irs.income.exemption.amount)\n'; assert source.count(LIMIT) == 1
(trees["option"] / FILERS).write_text(source.replace(LIMIT, '        | (\n            person("dependent_gross_income", period)\n            < irs.income.exemption.amount * where(married, 2, 1)\n        )\n'))
other = W / "core-3.50.1"; subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", str(other), "policyengine-core==3.50.1"], check=True)
bad = 0
for label, name, core in (("final commit, core 3.49.41", "new", CORE), ("final commit, core 3.50.1", "new", other), ("option, core 3.49.41", "option", CORE)):
    code, last, text = cases(trees[name], core, trees[name] / FOLDER); say(f"\nNEW MEXICO'S FOLDER, {label}: rc {code}: {last}"); bad |= code if name == "new" else 0
    say("  ", next((l for l in text.splitlines() if l.startswith("CORE ")), "")); [say("  ", l.strip()[:220]) for l in text.splitlines() if l.strip().startswith("Test '")]

import yaml
load = lambda t, f: {c["name"]: c for c in yaml.safe_load((t / FOLDER / "tax/income" / f).read_text())}
for f in FILES:
    old, mid, now = (load(trees[t], f) for t in ("main", "before", "new")); assert not set(old) - set(now) and not set(mid) - set(now) and all(now[n] == c for n, c in old.items()), f
    path = W / f.split("/")[-1]; path.write_text((trees["new"] / FOLDER / "tax/income" / f).read_text()); say(f"\nFILE {path.name}: cases on main {len(old)}, before {len(mid)}, new {len(now)}; none gone; changed since main 0, since the commit before {[n for n, c in mid.items() if now[n] != c]}")
    for name in ("main", "before") if f == FILES[0] else ("main",):
        _, last, text = cases(trees[name], CORE, path); wrong = [n for n in now if f"Test '{n}'" in text]; say(f"  on {name}: {last} | failed: new since main {sum(n not in old for n in wrong)}, older {sum(n in old for n in wrong)}"); [say("     ", n) for n in wrong if name == "before"]

J = lambda people, couples, agi, year=2024: household("", year, people, couples, None, "JOINT", [agi])
apart = lambda gains, status, year=2024: household("", year, [member(16, 72000), member(17, 0, gains), member(20, 30000)], [[1, 2]], None, [status, "SEPARATE"], [72000, 30000], [[0, 1], [2]])
calls = {
    "filer 16 whose older spouse died, sibling 17 with 12,000 of gains, the sibling's spouse 40 (law 6,000 / 1,978.20)": J([member(16, 75000, 15000), member(40), member(17, 0, 12000)], [[1, 2]], 90000),
    "head of household of 16, sibling 17 with 9,000 of gains, whose spouse of 20 files separately (law 0 / 2,046.90)": apart(9000, "HEAD_OF_HOUSEHOLD"),
    "the same with 10,099 of gains": apart(10099, "HEAD_OF_HOUSEHOLD"), "the same with 10,100": apart(10100, "HEAD_OF_HOUSEHOLD"),
    "the filer is single, 9,000 of gains (law 0 / 2,533.10)": apart(9000, "SINGLE"), "the filer is single, 10,099 of gains (law 0 / 2,533.10)": apart(10099, "SINGLE"),
}
(W / "jobs.json").write_text(json.dumps([[x] for x in calls.values()])); got = {}
for name, t in trees.items():
    done = python(t, CORE, WORKER, W / "jobs.json", W / f"{name}.json"); assert done.returncode == 0, (name, done.stderr[-2500:]); got[name] = json.loads((W / f"{name}.json").read_text())
say("\nBY HAND: deduction / state tax after credits: main ; before ; new ; option")
for n, label in enumerate(calls): say(f"{label}: " + "  ;  ".join(" | ".join(f"{d:,.2f} / {x:,.2f}" for d, x in zip(*got[name][n])) for name in trees))

OLDER = "        & oldest\n"; assert source.count(OLDER) == 1
(trees["new"] / FILERS).write_text(source.replace(OLDER, "")); path = W / "gains.yaml"; path.write_text((trees["new"] / FOLDER / "tax/income" / FILES[0]).read_text())
_, last, text = cases(trees["new"], CORE, path); say(f"\nCASES either spouse's income: {last}"); [say("   failed:", n) for n in load(trees["new"], FILES[0]) if f"Test '{n}'" in text]
(trees["new"] / FILERS).write_text(source); say("LAST DONE"); sys.exit(1 if bad else 0)
