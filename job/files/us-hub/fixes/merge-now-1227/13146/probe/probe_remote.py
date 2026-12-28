"""On a GitHub runner: New York households that report Safety Net Assistance, on main and on main with the change. Prints counts and directed cases."""
import json, os, pathlib, random, subprocess, sys, time

F = pathlib.Path(os.environ["PROBEDIR"])
YEAR = 2026
OUT = ["ny_ssp", "housing_assistance", "household_net_income", "household_benefits", "spm_unit_benefits", "tanf", "ssi", "snap", "household_state_benefits"]
# 18 NYCRR 352.1-352.3: basic, home energy, supplemental home energy; shelter with children (New York City) and without children.
BASIC = {1: 158, 2: 252, 3: 336, 4: 433, 5: 534, 6: 617}
HEA = {1: 14.10, 2: 22.50, 3: 30, 4: 38.70, 5: 47.70, 6: 55.20}
SHEA = {1: 11, 2: 17, 3: 23, 4: 30, 5: 37, 6: 42}
WITH = {1: 277, 2: 283, 3: 400, 4: 450, 5: 501, 6: 524}
WITHOUT = {1: 215, 2: 250}


def grant(size, children, rent, wage):
    need = BASIC[size] + HEA[size] + SHEA[size] + min(rent, (WITH if children else WITHOUT)[size])
    counted = max(wage - 150, 0) * 0.35
    return max(int(int(need) - counted), 0)


def draw():
    r = random.Random(131460)
    kinds = ["one adult, no child", "two adults, no child", "one parent", "two parents", "one adult aged 65 or older", "one disabled adult"]
    for i in range(1200):
        kind = kinds[i % 6]
        adults = [r.randint(21, 60) for _ in range(2 if kind.startswith("two") else 1)]
        if "65" in kind:
            adults = [r.randint(65, 84)]
        kids = [r.randint(0, 16) for _ in range(r.randint(1, 4 if len(adults) == 1 else 3))] if "parent" in kind else []
        rent = r.randrange(200, 1601, 50)
        wage = r.choice([0, 0, 0, 0, 100, 200, 300, 400, 500])
        if "65" in kind or "disabled" in kind:
            wage = 0
        pay = grant(len(adults) + len(kids), bool(kids), rent, wage)
        if pay >= 10:
            yield kind, adults, kids, rent, wage, pay, "disabled" in kind


def directed():
    yield "D1 one adult 35, rent 900", [35], [], 900, 0, 398, False
    yield "D2 couple 40 and 38, rent 900", [40, 38], [], 900, 0, 541, False
    yield "D3 parent 30, children 4 and 10, rent 1000", [30], [4, 10], 1000, 0, 789, False
    yield "D4 parent 30, child 4, rent 1000", [30], [4], 1000, 0, 574, False
    yield "D5 couple 35 and 33, children 5 and 9, rent 1200", [35, 33], [5, 9], 1200, 0, 951, False
    yield "D6 parent 30, children 4 and 10, rent 1000, wages 1000 a month", [30], [4, 10], 1000, 1000, 491, False
    yield "D7 disabled adult 45, rent 900", [45], [], 900, 0, 398, True
    yield "D8 adult 70, rent 900", [70], [], 900, 0, 398, False
    yield "D9 parent 30, child 4, brother 34 with the payment, rent 1000", [30, 34], [4], 1000, 0, 398, "both"
    yield "D10 adult 70, no status that SSI accepts, rent 900", [70], [], 900, 0, 398, "status"


def build(cases, settled):
    s = {k: {} for k in ("people", "households", "spm_units", "families", "tax_units", "marital_units")}
    a = lambda v: {str(YEAR): v}
    for n, (kind, adults, kids, rent, wage, pay, disabled) in enumerate(cases):
        names = [f"p{n}_{j}" for j in range(len(adults) + len(kids))]
        for j, name in enumerate(names):
            person = {"age": a((adults + kids)[j])}
            if j == 0:
                person.update(employment_income=a(wage * 12), pre_subsidy_rent=a(rent * 12))
                if disabled == "status":
                    person["immigration_status"] = a("TPS")
                if disabled is True:
                    person["is_disabled"] = a(True)
                if settled:
                    person["takes_up_ssi_if_eligible"] = a(False)
            s["people"][name] = person
        for k in ("households", "spm_units", "families", "tax_units"):
            s[k][f"{k}{n}"] = {"members": names}
        if disabled == "both":
            s["marital_units"][f"m{n}"] = {"members": names[:1]}
            s["marital_units"][f"m{n}_b"] = {"members": names[1:2]}
        else:
            s["marital_units"][f"m{n}"] = {"members": names[:len(adults)]}
        for j, name in enumerate(names[len(adults):]):
            s["marital_units"][f"m{n}_{j}"] = {"members": [name]}
        s["households"][f"households{n}"].update(state_code=a("NY"), county_fips=a("36061"))
        unit = s["spm_units"][f"spm_units{n}"]
        months = [f"{YEAR}-{m:02}" for m in range(1, 13)]
        unit["ny_safety_net_assistance"] = {m: pay for m in months}
        if kids and disabled != "both":
            unit["ny_safety_net_assistance_received"] = {m: True for m in months}
        unit["takes_up_housing_assistance_if_eligible"] = a(False)
        if settled and disabled != "both":
            unit["takes_up_tanf_if_eligible"] = a(False)
    return s


def inner(tree, core):
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_us import Simulation
    out = {}
    for label, cases in (("directed", list(directed())), ("drawn", list(draw()))):
        for settled in (False, True):
            sim = Simulation(situation=build(cases, settled))
            out[f"{label} {'settled' if settled else 'plain'}"] = {v: [round(float(x), 2) for x in sim.calculate(v, YEAR, map_to="household")] for v in OUT}
    print("RESULT" + json.dumps(out))


def outer():
    core = next(p for p in sys.path if "/runtime/core-" in p)
    base = (F / "base").read_text().split()[0]
    got = {}
    for at in ("main", "change"):
        tree = f"/w/tree-{at}"
        git = lambda *c: subprocess.run(["git", "-C", tree, *c], check=True)
        subprocess.run(["git", "init", "-q", tree], check=True)
        for tried in range(3):
            if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode:
                break
            time.sleep(20)
        git("checkout", "-q", "FETCH_HEAD")
        if at == "change":
            git("apply", "--index", str(F / "change.patch"))
        done = subprocess.run([sys.executable, "-I", "-B", __file__ if "__file__" in globals() else sys.argv[0], "inner", tree, core], capture_output=True, text=True)
        line = [l for l in done.stdout.splitlines() if l.startswith("RESULT")]
        if not line:
            print(at, "stopped", done.stderr[-2500:]); sys.exit(1)
        got[at] = json.loads(line[0][6:])
        version = [l for l in pathlib.Path(tree, "pyproject.toml").read_text().splitlines() if l.startswith("version")][0]
        print(at, "ran at", base, version, core.split("/")[-1], flush=True)
    print("DIRECTED 2026, amounts a year. housing assistance entered as not taken up everywhere. law = the change with Family Assistance and SSI take-up entered as no")
    for i, case in enumerate(directed()):
        for v in OUT:
            m, c, w = got["main"]["directed plain"][v][i], got["change"]["directed plain"][v][i], got["change"]["directed settled"][v][i]
            s = got["main"]["directed settled"][v][i]
            print(f"{case[0]} | {v} | main {m} | change {c} | law {w} | main with the entries {s}")
    print("DRAWN 2026")
    for mode in ("plain", "settled"):
        table = {}
        for i, case in enumerate(draw()):
            v = "household_net_income"
            m, c, w = got["main"][f"drawn {mode}"][v][i], got["change"][f"drawn {mode}"][v][i], got["change"]["drawn settled"][v][i]
            before, after = abs(m - w), abs(c - w)
            row = table.setdefault(case[0], dict(n=0, nearer=0, further=0, same=0, sum_nearer=0.0, sum_further=0.0, most_nearer=0.0, most_further=0.0, off_main=0.0, off_change=0.0))
            row["n"] += 1; row["off_main"] += before; row["off_change"] += after
            side = "same" if abs(before - after) < 1 else "nearer" if after < before else "further"
            row[side] += 1
            if side != "same":
                row[f"sum_{side}"] += abs(before - after); row[f"most_{side}"] = max(row[f"most_{side}"], abs(before - after))
        if mode == "plain":
            rows = []
            for i, case in enumerate(draw()):
                v = "household_net_income"
                m, c, w = got["main"]["drawn plain"][v][i], got["change"]["drawn plain"][v][i], got["change"]["drawn settled"][v][i]
                rows.append((round(abs(c - w) - abs(m - w), 1), case[:6], "main", m, "change", c, "law", w, "tanf", got["change"]["drawn plain"]["tanf"][i], "snap", got["change"]["drawn plain"]["snap"][i], "snap by law", got["change"]["drawn settled"]["snap"][i]))
            families = [r for r in rows if "parent" in r[1][0]]
            print("families", len(families), "with Family Assistance too", sum(r[9] > 0 for r in families), "above the law with the change", sum(r[5] > r[7] + 1 for r in families), "below it on main", sum(r[3] < r[7] - 1 for r in families))
            print("mean above", round(sum(r[5] - r[7] for r in families) / len(families), 1), "most above", max(round(r[5] - r[7], 1) for r in families), "mean below on main", round(sum(r[7] - r[3] for r in families) / len(families), 1))
            for r in sorted((r for r in families if r[0] > 1), reverse=True, key=lambda r: r[0])[:8]:
                print("FURTHER FAMILY", r)
        for kind, row in table.items():
            print(mode, "|", kind, "|", {k: round(x, 1) for k, x in row.items()})


if len(sys.argv) > 1 and sys.argv[1] == "inner":
    inner(sys.argv[2], sys.argv[3])
else:
    outer()
