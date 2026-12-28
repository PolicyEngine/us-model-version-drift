"""On a GitHub runner: directed New York homes on the merge base and with the change, and the income-list test after a join with newer main."""
import json, os, pathlib, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
OUT = ["household_net_income", "ny_safety_net_assistance_for_benefits", "tanf", "ssi", "ny_ssp", "snap", "housing_assistance", "ny_real_property_tax_credit", "wic", "free_school_meals"]
Y, M = "year", "month"


def cases():
    m = lambda x, first=1, last=12: {i: (x if first <= i <= last else 0) for i in range(1, 13)}
    # label, year, adults, children, married, separate returns, rent, payment (dict by month or a yearly number), extra unit, extra first adult, extra second adult
    c = []
    add = lambda label, adults, kids, rent, pay, year=2026, married=False, own=False, unit=None, one=None, two=None: c.append(dict(label=label, adults=adults, kids=kids, rent=rent, pay=pay, year=year, married=married, own=own, unit=unit or {}, one=one or {}, two=two or {}))
    add("adult 35, 398 by month", [35], [], 900, m(398))
    add("adult 35, 4776 by year", [35], [], 900, 4776)
    add("parent + 4, 10, 789 by month", [30], [4, 10], 1000, m(789))
    add("parent + 4, 10, from July by month", [30], [4, 10], 1000, m(789, 7))
    add("parent + 4, 10, from July, 4734 by year", [30], [4, 10], 1000, 4734)
    add("adult 70, 398 by month", [70], [], 900, m(398))
    add("adult 70, January to March by month", [70], [], 900, m(398, 1, 3))
    add("adult 70, January to March, 1194 by year", [70], [], 900, 1194)
    add("adult 70, ssi 8946 and payment 1194 by year", [70], [], 900, 1194, one={"ssi": 8946})
    add("adult 45, criteria only, 398 by month", [45], [], 900, m(398), one={"meets_ssi_disability_criteria": True})
    add("adult 45, criteria and is_disabled, 398 by month", [45], [], 900, m(398), one={"meets_ssi_disability_criteria": True, "is_disabled": True})
    add("adult 45, criteria only, SSI not taken up, 398 by month", [45], [], 900, m(398), one={"meets_ssi_disability_criteria": True, "takes_up_ssi_if_eligible": False})
    add("couple 70 and 60, 541 by month", [70, 60], [], 900, m(541), married=True)
    add("couple 70 and 60, 541 by month, SSI not taken up", [70, 60], [], 900, m(541), married=True, one={"takes_up_ssi_if_eligible": False})
    add("couple 70 and 60, 398 by month", [70, 60], [], 900, m(398), married=True)
    add("adult 70 and son 28, 398 by month", [70, 28], [], 900, m(398), own=True)
    add("adult 70 and son 28, 398, SSI not taken up", [70, 28], [], 900, m(398), own=True, one={"takes_up_ssi_if_eligible": False})
    add("couple 70 and 68, 541 by month", [70, 68], [], 900, m(541), married=True)
    add("mother 30, child 4, brother 28, no name, 398", [30, 28], [4], 1000, m(398), own=True)
    add("mother 30, child 4, brother 28 named, 398", [30, 28], [4], 1000, m(398), own=True, two={"census_group_income_sources_received": "ny_safety_net_assistance"})
    add("parent 45, children 18 and 10, 789 by month", [45], [18, 10], 1000, m(789))
    add("parent 45, children 18 and 10, receipt true", [45], [18, 10], 1000, m(789), unit={"ny_safety_net_assistance_received": True})
    add("couple 30 and 28, first child expected, 541", [30, 28], [], 900, m(541), married=True, two={"is_pregnant": True})
    add("adult 35, 398, 2024", [35], [], 900, m(398), year=2024)
    add("adult 70, 398, 2024", [70], [], 900, m(398), year=2024)
    add("adult 35, 398, 2013", [35], [], 900, m(398), year=2013)
    add("parent + 4, 10, 789, 2013", [30], [4, 10], 1000, m(789), year=2013)
    return c


def build(rows, year):
    s = {k: {} for k in ("people", "households", "spm_units", "families", "tax_units", "marital_units")}
    a = lambda v: {str(year): v}
    for n, r in enumerate(rows):
        adults, kids = r["adults"], r["kids"]
        names = [f"p{n}_{j}" for j in range(len(adults) + len(kids))]
        for j, name in enumerate(names):
            person = {"age": a((adults + kids)[j])}
            if j == 0:
                person["pre_subsidy_rent"] = a(r["rent"] * 12)
            for key, value in (r["one"] if j == 0 else r["two"] if j == 1 and len(adults) > 1 else {}).items():
                person[key] = a(value)
            if j >= len(adults):
                person["is_tax_unit_dependent"] = a(True)
            s["people"][name] = person
        for k in ("households", "spm_units", "families"):
            s[k][f"{k}{n}"] = {"members": names}
        if r["own"]:
            s["tax_units"][f"t{n}"] = {"members": [names[0], *names[2:]]}
            s["tax_units"][f"t{n}_b"] = {"members": [names[1]]}
        else:
            s["tax_units"][f"t{n}"] = {"members": names}
        couples = [names[:len(adults)]] if r["married"] else [[x] for x in names[:len(adults)]]
        for j, group in enumerate(couples + [[x] for x in names[len(adults):]]):
            s["marital_units"][f"m{n}_{j}"] = {"members": group}
        s["households"][f"households{n}"].update(state_code=a("NY"), county_fips=a("36061"))
        unit = s["spm_units"][f"spm_units{n}"]
        unit["ny_safety_net_assistance"] = {f"{year}-{i:02}": v for i, v in r["pay"].items()} if isinstance(r["pay"], dict) else a(r["pay"])
        unit["takes_up_housing_assistance_if_eligible"] = a(False)
        for key, value in r["unit"].items():
            unit[key] = {f"{year}-{i:02}": value for i in range(1, 13)}
    return s


def inner(tree, core):
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_us import Simulation
    out = {}
    every = cases()
    for year in sorted({r["year"] for r in every}):
        for r in [r for r in every if r["year"] == year]:
            try:
                sim = Simulation(situation=build([r], year))
                out[r["label"]] = {}
                for v in OUT:
                    try:
                        out[r["label"]][v] = round(float(sim.calculate(v, year, map_to="household")[0]), 2)
                    except Exception as e:
                        out[r["label"]][v] = f"{type(e).__name__}: {str(e)[:90]}"
            except Exception as e:
                out[r["label"]] = {"stopped": f"{type(e).__name__}: {str(e)[:200]}"}
    print("RESULT" + json.dumps(out))


def outer():
    core = next(p for p in sys.path if "/runtime/core-" in p)
    base, newer = (F / "base").read_text().split()[0], (F / "newer").read_text().split()[0]
    got = {}
    trees = [("main", base, None), ("change", base, "change.patch"), ("joined", newer, "rest.patch")]
    for at, commit, patch in trees:
        tree = f"/w/tree-{at}"
        git = lambda *c: subprocess.run(["git", "-C", tree, *c], check=True)
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode:
                break
            time.sleep(20)
        git("checkout", "-q", "FETCH_HEAD")
        if patch:
            git("apply", "--index", str(F / patch))
        if at == "joined":
            pathlib.Path(tree, "policyengine_us/tests/test_household_spm_resource_parity.py").write_text((F / "spm_parity.py").read_text())
        done = subprocess.run([sys.executable, "-I", "-B", sys.argv[0], "inner", tree, core], capture_output=True, text=True)
        line = [l for l in done.stdout.splitlines() if l.startswith("RESULT")]
        if not line:
            print(at, "stopped", done.stderr[-2500:]); sys.exit(1)
        got[at] = json.loads(line[0][6:])
        version = [l for l in pathlib.Path(tree, "pyproject.toml").read_text().splitlines() if l.startswith("version")][0]
        print(at, "ran at", commit, patch, version, core.split("/")[-1], flush=True)
    for r in cases():
        k = r["label"]
        for v in ["stopped", *OUT]:
            row = [got[t][k].get(v) for t in ("main", "change", "joined")]
            if any(x not in (None, 0.0) for x in row):
                print(f"{k} | {v} | main {row[0]} | change {row[1]} | joined {row[2]}")
    tree = "/w/tree-joined"
    env = {**os.environ, "PYTHONPATH": f"{core}:{tree}"}
    for name in ("joined_parity.py", "fixed_parity.py"):
        pathlib.Path(tree, "policyengine_us/tests/test_income_concept_parity.py").write_text((F / name).read_text())
        done = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "policyengine_us/tests/test_income_concept_parity.py", "-k", "ruling or twice or names_defined or exclusions or aliases"], cwd=tree, env=env, capture_output=True, text=True)
        print("PARITY", name, "rc", done.returncode)
        print("\n".join(l[:600] for l in done.stdout.splitlines() if l.startswith(("E ", "FAILED", "=")) or "passed" in l or "failed" in l)[:3500] or done.stderr[-1500:])


if len(sys.argv) > 1 and sys.argv[1] == "inner":
    inner(sys.argv[2], sys.argv[3])
else:
    outer()
