"""On a GitHub runner: Maryland's 529 subtraction for named and drawn homes, before (base) and after (base plus change.patch), and the formula check."""
import json, os, pathlib, random, subprocess, sys

F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
WHERE = os.environ.get("WORKER", "")
OUT = "md_529_deduction"


def person(age, pay=0, gift=0, n=None, **more):
    p = {"age": age, "employment_income": pay, "investment_in_529_plan_indv": gift, **more}
    if n:
        p["count_529_contribution_beneficiaries"] = n
    return p


HEAD, SPOUSE, ROLE = "is_tax_unit_head", "is_tax_unit_spouse", "tax_unit_role_input"
PARENT, RELATED, GRAND = "is_parent_of_filer_or_spouse", "is_related_to_head_or_spouse", "is_grandparent_of_filer_or_spouse"
COLLEGE, STUDENT, DISABLED = "is_full_time_college_student", "is_full_time_student", "is_permanently_and_totally_disabled"
HOH, JOINT, SINGLE = "HEAD_OF_HOUSEHOLD", "JOINT", "SINGLE"


def situation(units, year):
    people, tax, homes = {}, {}, {}
    for k, (status, members) in enumerate(units):
        names = [f"p{k}_{i}" for i in range(len(members))]
        for name, m in zip(names, members):
            people[name] = {v: {year: x} for v, x in m.items()}
        tax[f"t{k}"] = {"members": names, "filing_status": {year: status}}
        homes[f"h{k}"] = {"members": names, "state_code": {year: "MD"}}
    return {"people": people, "tax_units": tax, "households": homes}


couple = lambda role_on, a=2_500, b=0: (JOINT, [person(45, 54_000, a, **{HEAD: True, SPOUSE: False}, **({ROLE: "HEAD"} if role_on == 0 else {})),
                                              person(42, 25_000, b, **{HEAD: False, SPOUSE: True}, **({ROLE: "SPOUSE"} if role_on == 1 else {}))])
lone = lambda **flags: (HOH, [person(45, 54_000, 2_500, **{ROLE: "HEAD"}, **flags), person(12)])
student = lambda pay=39_000, gift=300, **m: person(21, pay, gift, **{COLLEGE: True}, **m)
older = lambda age=48, pay=3_000, gift=5_000, n=2, **m: person(age, pay, gift, n, **m)
sick = lambda pay=21_000, gift=90, **m: person(26, pay, gift, **{DISABLED: True}, **m)
other = (SINGLE, [person(30, **{STUDENT: False})])
flagged = (SINGLE, [person(35, 40_000, 800, **{HEAD: True})])
HOMES = [   # name, returns, by law for each return
    ("couple, both flags, head's role only", [couple(0)], [2_500]),
    ("couple, both flags, head's role only, both give", [couple(0, 2_500, 2_400)], [4_900]),
    ("couple, both flags, spouse's role only", [couple(1, 2_100, 1_500)], [3_600]),
    ("parent and child of 12, both flags, parent's role only", [(HOH, [person(45, 54_000, 2_500, **{HEAD: True, SPOUSE: False, ROLE: "HEAD"}), person(13, **{HEAD: False, SPOUSE: False})])], [2_500]),
    ("parent and child, head flag and role on the parent, no spouse flag", [lone(**{HEAD: True})], [2_500]),
    ("parent and child, parent's role only, no flag", [lone()], [2_500]),
    ("flagged couple beside a parent with a role and no flag", [couple(0), lone()], [2_500, 2_500]),
    ("unrelated adult, student files", [(SINGLE, [older(**{RELATED: False}), student()])], [300]),
    ("mother files for the student, nothing entered", [(HOH, [older(), student()])], [5_000]),
    ("student files for the mother, nothing entered", [(HOH, [older(), student()])], [300]),
    ("parent entered, student files", [(HOH, [older(**{PARENT: True}), student()])], [300]),
    ("grandparent entered, student files", [(HOH, [older(69, **{GRAND: True}), student()])], [300]),
    ("grandparent entered, student files, beside is_full_time_student", [(HOH, [older(69, **{GRAND: True}), student()]), other], [300, 0]),
    ("mother files for the student, beside is_full_time_student", [(HOH, [older(), student()]), other], [5_000, 0]),
    ("disabled child files for the parent entered", [(HOH, [older(50, gift=700, n=None, **{PARENT: True}), sick()])], [90]),
    ("parent files for the disabled child", [(HOH, [older(50, gift=700, n=None), sick()])], [700]),
    ("disabled filer beside a flagged return", [(HOH, [older(50, gift=700, n=None, **{PARENT: True}), sick()]), flagged], [90, 800]),
    ("flagged return before the disabled filer", [flagged, (HOH, [older(50, gift=700, n=None, **{PARENT: True}), sick()])], [800, 90]),
    *[(f"parent entered earns {x}, student files", [(HOH, [older(pay=x, **{PARENT: True}), student()])], [300]) for x in (5_299.99, 5_300, 5_300.01)],
    *[(f"parent entered, student who files earns {x}", [(HOH, [older(**{PARENT: True}), student(x)])], [300]) for x in (5_299.99, 5_300, 5_300.01)],
    ("parent with $20,000 entered, filer of 45 with $3,000", [(HOH, [older(70, 20_000, 2_500, None, **{PARENT: True}), person(45, 3_000, 100)])], [100]),
    ("unrelated student with $8,000 beside is_full_time_student", [(HOH, [older(45, 5_000, 2_500, None), person(20, 8_000, **{COLLEGE: True, RELATED: False})]), other], [2_500, 0]),
    ("unrelated student with $8,000 alone", [(HOH, [older(45, 5_000, 2_500, None), person(20, 8_000, **{COLLEGE: True, RELATED: False})])], [2_500]),
    ("filer of 40 with both parents entered", [(HOH, [older(70, 0, 0, None, **{PARENT: True}), older(68, 0, 0, None, **{PARENT: True}), person(40, 60_000, 2_500)])], [2_500]),
    ("left behind: student of 20 beside is_full_time_student, parent files", [(HOH, [older(45, 5_000, 2_500, None), person(20, 8_000, **{COLLEGE: True})]), other], [2_500, 0]),
    ("left behind: student of 23", [(HOH, [older(45, 5_000, 2_500, None), person(23, 8_000, **{COLLEGE: True})]), other], [2_500, 0]),
    ("left behind: parent with $5,299.99", [(HOH, [older(45, 5_299.99, 2_500, None), person(20, 8_000, **{COLLEGE: True})]), other], [2_500, 0]),
]
LATE = [("left behind: 2016, parent with $4,000", [(HOH, [older(45, 4_000, 2_500, None), person(20, 8_000, **{COLLEGE: True})]), other], [2_500, 0], 2016)]
LIMIT = {2016: 4_050, 2020: 4_300, 2026: 5_300}


def draws(year, seed, flags):
    """Two adults on a return that isn't joint. Who files is drawn first; the entries are true but may be left out."""
    r, units, law, kinds = random.Random(seed), [], [], []
    low = lambda: r.randint(0, LIMIT[year] - 100)
    high = lambda: r.randint(LIMIT[year] + 100, 70_000)
    for _ in range(500):
        kind = r.choice(["child", "disabled child", "young relative", "young unrelated", "parent", "grandparent", "old unrelated"])
        a, b = r.randint(44, 62), r.choice([18, 19, 20, 21, 22, 23, 24, 26, 30, 35, 40])
        college, ill = b < 30 and r.random() < 0.6, r.random() < 0.15
        if kind == "child":
            b = r.randint(18, 23); college = True; ill = False
        ill = ill or kind == "disabled child"
        if kind == "grandparent":
            a += 22
        old_files = kind in ("child", "disabled child", "young relative", "young unrelated")
        x = {"age": a, "employment_income": r.choice([low, high])() if old_files else low()}
        if kind in ("child", "disabled child"):
            pay = r.choice([low, high])()
        else:
            pay = low() if old_files else r.choice([low, high, high])()
        y = {"age": b, "employment_income": pay}
        if college:
            y[COLLEGE] = True
        if ill:
            y[DISABLED] = True
        for p in (x, y):
            p["investment_in_529_plan_indv"] = r.choice([0, r.randint(1, 2_400), 2_500, r.randint(2_501, 6_000)])
            p["count_529_contribution_beneficiaries"] = r.choice([1, 1, 2])
        said = r.random() < 0.5
        if said and kind in ("young unrelated", "old unrelated"):
            (y if old_files else x)[RELATED] = False
        if said and kind in ("parent", "grandparent"):
            x[PARENT if kind == "parent" else GRAND] = True
        filer, rest = (x, y) if old_files else (y, x)
        if flags:
            filer[HEAD], rest[HEAD], x[SPOUSE], y[SPOUSE] = True, False, False, False
            if r.random() < 0.5:
                filer[ROLE] = "HEAD"
            else:
                rest[ROLE] = "DEPENDENT"
        units.append((HOH if "unrelated" not in kind else SINGLE, [x, y]))
        law.append(min(filer["investment_in_529_plan_indv"], 2_500 * filer["count_529_contribution_beneficiaries"]))
        kinds.append(kind + (", entered" if said and "child" not in kind and kind != "young relative" else ""))
    return units, law, kinds


def work():
    from policyengine_us import Simulation

    def value(units, year, name=OUT):
        try:
            return [round(float(x), 2) for x in Simulation(situation=situation(units, year)).calculate(name, year)]
        except Exception as error:
            return "stopped: " + str(error).strip().splitlines()[0][:90]

    out = {"named": [value(u, 2026) for _, u, _ in HOMES] + [value(u, y) for _, u, _, y in LATE]}
    out["more"] = {name: value([couple(0)], 2026, name) for name in ("adjusted_gross_income", "md_agi", "md_taxable_income", "md_income_tax", "eitc", "household_net_income")}
    for year in LIMIT:
        for label, flags, extra in (("plain", False, []), ("beside is_full_time_student", False, [other]), ("beside a head flag", False, [flagged]), ("flags and one role", True, [])):
            units, _, _ = draws(year, 529 + year, flags)
            out[f"{year} {label}"] = value(units + extra, year)
    pathlib.Path(WHERE).write_text(json.dumps(out))


if WHERE:
    sys.path[:0] = [os.environ["CORE_AT"], TREE]
    os.chdir(TREE)
    work()
    sys.exit()

CORE = next(p for p in sys.path if "/runtime/core-" in p)
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base"))
git("checkout", "-q", "FETCH_HEAD")
env = {**os.environ, "CORE_AT": CORE, "PYTHONPATH": os.pathsep.join([CORE, TREE])}
amounts = []
for at in ("base", "head"):
    if at == "head":
        git("apply", "--index", str(F / "change.patch"))
        print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
    file = f"/tmp/{at}.json"
    print(at, "worker ended with", subprocess.run([sys.executable, "-B", __file__], env={**env, "WORKER": file}).returncode, flush=True)
    amounts.append(json.loads(pathlib.Path(file).read_text()))
before, after = amounts
print("##### NAMED HOMES: name | main | now | by law")
for (name, _, law, *_), a, b in zip(HOMES + LATE, before["named"], after["named"]):
    print(f"{name} | {a} | {b} | {law}")
print("##### OTHER RESULTS of the couple with both flags and the head's role only")
for name in before["more"]:
    print(name, "|", before["more"][name], "|", after["more"][name])
print("##### DRAWN HOMES, 500 returns a line")
for year in LIMIT:
    for label, flags, extra in (("plain", False, 0), ("beside is_full_time_student", False, 1), ("beside a head flag", False, 1), ("flags and one role", True, 0)):
        units, law, kinds = draws(year, 529 + year, flags)
        a, b = before[f"{year} {label}"], after[f"{year} {label}"]
        if isinstance(b, str):
            print(year, label, "| main", a if isinstance(a, str) else "answers", "| now", b); continue
        if isinstance(a, str):
            right = sum(abs(x - z) < 0.01 for x, z in zip(b, law))
            print(year, label, "| main", a, "| now answers, by law", right, "of", len(law)); continue
        tally = {}
        for x, y, z, k, u in zip(a, b, law, kinds, units):
            if abs(x - y) >= 0.01:
                d = abs(y - z) - abs(x - z)
                t = tally.setdefault(k, [0, 0, 0]); t[0 if d < 0 else 1 if d > 0 else 2] += 1
                if d > 0:
                    print("FURTHER", year, label, k, x, y, z, json.dumps(u))
        wrong = lambda v: sum(abs(x - z) >= 0.01 for x, z in zip(v, law))
        print(year, label, "| moved (nearer, further, same)", tally, "| not by law on main", wrong(a), "now", wrong(b), "of", len(law))
git("-c", "user.name=test", "-c", "user.email=test", "commit", "-q", "-m", "change")
print("##### FORMULA CHECK", flush=True)
code = f"import sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', '{word('base')}']\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
done = subprocess.run([sys.executable, "-B", "-c", code], cwd=TREE, env=env, capture_output=True, text=True)
print((done.stdout + done.stderr)[-3000:]); print("formula check ended with", done.returncode)
print("SUMMARY: compared")
