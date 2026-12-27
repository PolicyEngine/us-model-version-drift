"""On a GitHub runner: draws made-up Oregon households at the state's SNAP limit, works out their lawful benefit apart from the model,
and compares main, the earlier commit of the pull request and the new commit. One calculation at a time. Prints counts and at most 200 losers."""
import json, os, pathlib, random, subprocess, sys, time
from fractions import Fraction as Fr

CORE = os.environ.get("SWEEP_CORE") or next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
W = pathlib.Path("/w/sweep-work")
MAIN, EARLIER = word("base"), word("earlier")
TREES = {"main": "/w/t-main", "earlier": "/w/t-earlier", "now": "/w/t-now"}

# ---- Printed amounts. Oregon: OAR 461-155-0180(6), versions of March 2025 and March 2026. Allotments and deductions: October 2025 to September 2026.
LIMIT = {"2026-02": {2: 3525, 3: 4442, 4: 5359, 5: 6275, 6: 7192, 7: 8109, 8: 9025},
         "2026-06": {2: 3607, 3: 4554, 4: 5500, 5: 6447, 6: 7394, 7: 8340, 8: 9287}}
GUIDE = {"2026-02": (15650, 5500), "2026-06": (15960, 5680)}
MOST = {1: 298, 2: 546, 3: 785, 4: 994, 5: 1183, 6: 1421, 7: 1571, 8: 1789}
STANDARD = {1: 209, 2: 209, 3: 209, 4: 223, 5: 261, 6: 299, 7: 299, 8: 299}
CAP, LEAST = 744, 24
near = lambda x: int(x + Fr(1, 2))  # to the nearest dollar, 50 cents up


def lawful(h, month):
    """The month's SNAP by the state's rules, and whether both readings of its rounding question agree."""
    n, first, second, mixed = h["n"], h["w"][0], h["w"][1], h["mixed"]
    limit = LIMIT[month][n]
    by_actual = first + second < limit * 1200
    by_rounded = near(Fr(first, 1200)) + near(Fr(second, 1200)) < limit
    can = n - 1 if mixed else n
    income = [Fr(first, 1200), Fr(second, 1200)]
    if mixed:
        income[h["who"]] *= Fr(n - 1, n)
    part = Fr(n * n - 1, n * n) if mixed else Fr(1)
    earned = sum(near(x) for x in income)
    before = max(earned - near(Fr(earned, 5)) - STANDARD[can] - near(h["care"] * part), 0)
    shelter = min(near(max(h["rent"] * part - Fr(before, 2), 0)), CAP)
    net = max(before - shelter, 0)
    amount = MOST[can] - -(-3 * net // 10)
    amount = max(amount, LEAST) if can <= 2 else max(amount, 0)
    first_person, more = GUIDE[month]
    exact = Fr(2 * (first_person + more * (n - 1)), 12)
    # Everybody eligible, income between the exact percentage and the printed limit: the sources don't settle it.
    unsettled = not mixed and by_actual and not by_rounded and limit > exact
    return (amount if by_actual else 0), unsettled


def draw():
    r = random.Random(13283)
    homes = []
    for month in ("2026-02", "2026-06"):
        for number in range(2000):
            n = r.choice((2, 3, 4, 5, 6, 7, 7, 8, 8, 8))
            limit = LIMIT[month][n] * 1200
            top = limit - 100
            kind = r.random()
            if limit > 98_304_00 + 200 and kind < 0.55:
                big = r.randint(98_304_01, top)
            elif limit > 65_536_00 + 200 and kind < 0.85:
                big = r.randint(65_536_01, min(top, 98_304_00))
            else:
                big = r.randint(limit // 2, min(top, 98_304_00))
            mixed, who, swap = number % 2 == 1, r.randint(0, 1), r.randint(0, 1)
            rent = r.randint(0, 3500)
            care = 0 if n == 2 else r.randint(int(limit / 1200 * 0.05), int(limit / 1200 * 0.45))
            for step in (-1, 0, 1):
                pair = [big + step, limit - big] if swap else [big, limit - big + step]
                homes.append(dict(month=month, pair=number, n=n, step=step, w=pair, mixed=mixed, who=who, rent=rent, care=care))
    return homes


def situation(homes, month):
    year = month[:4]
    people, spm, tax, house = {}, {}, {}, {}
    for i, h in enumerate(homes):
        members = []
        for j in range(h["n"]):
            key = f"p{i}_{j}"
            members.append(key)
            if j < 2:
                people[key] = {"age": {year: 40}, "employment_income": {year: h["w"][j] / 100}, "weekly_hours_worked_before_lsr": {year: 40}}
                if h["mixed"] and h["who"] == j:
                    people[key]["immigration_status"] = {year: "UNDOCUMENTED"}
            else:
                people[key] = {"age": {year: 2 + 2 * (j - 2)}, "is_tax_unit_dependent": {year: True}}
        spm[f"s{i}"] = {"members": members, "housing_cost": {year: h["rent"] * 12}, "childcare_expenses": {year: h["care"] * 12}, "snap_utility_allowance": {month: 0}, "tanf": {month: 0}}
        tax[f"t{i}"] = {"members": members}
        house[f"h{i}"] = {"members": members, "state_code": {year: "OR"}}
    return {"people": people, "spm_units": spm, "tax_units": tax, "households": house}


MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
none = {m: 0 for m in MONTHS}


def one(people, state, rent, care, **extra):
    """A single named household for the whole of 2026."""
    names = list(people)
    out = {k: {"age": {2026: v.pop("age")}, **{a: (b if isinstance(b, dict) else {2026: b}) for a, b in v.items()}} for k, v in people.items()}
    return {"people": out, "spm_units": {"s": {"members": names, "housing_cost": {2026: rent}, "childcare_expenses": {2026: care}, "snap_utility_allowance": none, "tanf": none, **extra}},
            "tax_units": {"t": {"members": names}}, "households": {"h": {"members": names, "state_code": {2026: state}}}}


def named():
    adult = lambda pay, **k: dict(age=40, employment_income=pay, weekly_hours_worked_before_lsr=40, **k)
    kid = lambda age: dict(age=age, is_tax_unit_dependent=True)
    out = {}
    for pension in (33_000, 33_002.40):
        out[f"Florida, 67, pension {pension}, medical costs 1,238 a month"] = one({"a": dict(age=67, pension_income=pension, snap_allowable_medical_expenses=14_856, ssi=none, social_security=0)}, "FL", 0, 0)
    for one_, two in ((33_000, 32_999.88), (33_000, 32_999.99), (33_000, 33_000), (33_000, 33_000.01), (33_000, 33_000.12)):
        out[f"Florida, two earners {one_} and {two}, two children, rent 2,000 and care 1,000 a month"] = one({"a": adult(one_), "b": adult(two), "c": kid(9), "d": kid(4)}, "FL", 24_000, 12_000)
    return out


def calculate(which):
    tree = TREES[which]
    sys.path[:0] = [CORE, tree]
    os.chdir(tree)
    import numpy as np
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem
    import policyengine_us
    assert policyengine_us.__file__.startswith(tree)
    system = CountryTaxBenefitSystem()

    def simulate(values, period):
        builder = SimulationBuilder()
        builder.set_default_period(period)
        return builder.build_from_dict(system, values)

    homes = json.loads((W / "homes.json").read_text())
    amounts = [None] * len(homes)
    for month in ("2026-02", "2026-06"):
        index = [i for i, h in enumerate(homes) if h["month"] == month]
        for start in range(0, len(index), 2000):
            part = index[start:start + 2000]
            sim = simulate(situation([homes[i] for i in part], month), month)
            got = np.asarray(sim.calculate("snap", month), dtype=float)
            for i, value in zip(part, got):
                amounts[i] = round(float(value), 2)
        print(which, month, "done", round(time.time() - T0), "s", flush=True)
    together, names = {"people": {}, "spm_units": {}, "tax_units": {}, "households": {}}, named()
    for i, values in enumerate(names.values()):
        for person, facts in values["people"].items():
            together["people"][f"{person}{i}"] = facts
        for kind in ("spm_units", "tax_units", "households"):
            for unit in values[kind].values():
                together[kind][f"u{i}"] = {**unit, "members": [f"{m}{i}" for m in unit["members"]]}
    sim = simulate(together, "2026")
    by_month = np.array([np.asarray(sim.calculate("snap", m), dtype=float) for m in MONTHS])
    extra = {name: [round(float(by_month[:, i].sum()), 2), round(float(by_month[10, i]), 2)] for i, name in enumerate(names)}
    (W / f"{which}.json").write_text(json.dumps({"amounts": amounts, "named": extra}))
    if which == "now":
        from policyengine_us.variables.gov.usda.snap.income.gross.snap_gross_income_helpers import entered_yearly_cents
        for low, high in ((1, 65_536_00), (65_536_01, 98_304_00), (98_304_01, 131_072_00), (131_072_01, 196_608_00)):
            single = wrong = outside = twins = 0
            for a in range(low, high + 1, 1_000_000):
                cents = np.arange(a, min(a + 1_000_000, high + 1), dtype=np.int64)
                stored = (cents / 100).astype(np.float32) / 12
                assert stored.dtype == np.float32
                lowest, highest = (np.round(x * 100).astype(np.int64) for x in entered_yearly_cents(stored))
                twin = lowest != highest
                single += int((~twin).sum()); twins += int(twin.sum())
                wrong += int((~twin & (lowest != cents)).sum()); outside += int((twin & ((lowest > cents) | (highest < cents))).sum())
            print(f"yearly cents {low / 100:,.2f} to {high / 100:,.2f}: one entry {single:,}, of them not the entered cent {wrong:,}; two or more entries {twins:,}, entered cent outside them {outside:,}", flush=True)


def fetch(tree, commit):
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)


def main():
    W.mkdir(parents=True, exist_ok=True)
    fetch(TREES["main"], MAIN); fetch(TREES["earlier"], EARLIER); fetch(TREES["now"], MAIN)
    git = lambda *a: subprocess.run(["git", "-C", TREES["now"], *a], check=True, capture_output=True, text=True).stdout.strip()
    git("apply", "--index", str(F / "change.patch"))
    print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), word("head"), flush=True)
    assert git("write-tree") == word("tree.txt")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")

    points = next(pathlib.Path(CORE).glob("policyengine_core-*.dist-info/entry_points.txt")).read_text()
    module, function = next(l.split("=")[1].strip() for l in points.splitlines() if l.replace(" ", "").startswith("policyengine-core=")).split(":")
    code = f"import sys\nsys.path[:0]=[{CORE!r},{TREES['now']!r}]\nsys.argv=['policyengine-core','check-formulas','--base-ref',{MAIN!r}]\nfrom {module} import {function}\nsys.exit({function}())"
    checked = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=TREES["now"], capture_output=True, text=True)
    print("FORMULA CHECK, core", CORE.rsplit("-", 1)[1], "against", MAIN, "code", checked.returncode, "\n", (checked.stdout + checked.stderr)[-1500:], flush=True)

    homes = draw()
    (W / "homes.json").write_text(json.dumps(homes))
    for which in TREES:
        subprocess.run([sys.executable, "-B", __file__, which], check=True, env={**os.environ, "SWEEP_CORE": CORE})
    got = {which: json.loads((W / f"{which}.json").read_text()) for which in TREES}
    main_, earlier, now = (got[w]["amounts"] for w in ("main", "earlier", "now"))
    rows, losers, unsettled, worst = {}, [], {}, {}
    for i, h in enumerate(homes):
        law, open_ = lawful(h, h["month"])
        high = max(h["w"])
        band = "A up to 65,536" if high <= 65_536_00 else "B 65,536 to 98,304" if high <= 98_304_00 else "C above 98,304"
        same = lambda a, b: abs(a - b) < 0.5
        if open_:
            u = unsettled.setdefault((h["month"], band), [0, 0]); u[0] += 1; u[1] += not same(main_[i], now[i]); continue
        key = (band, "one can't get SNAP" if h["mixed"] else "all eligible", {-1: "a cent under", 0: "at the limit", 1: "a cent over"}[h["step"]])
        row = rows.setdefault(key, [0, 0, 0, 0, 0, 0, 0])
        m, n, e = same(main_[i], law), same(now[i], law), same(earlier[i], law)
        row[0] += 1; row[1] += m and n; row[2] += n and not m; row[3] += m and not n; row[4] += not m and not n; row[5] += e; row[6] = max(row[6], abs(now[i] - main_[i]))
        if abs(now[i] - law) > abs(main_[i] - law) + 0.5:
            losers.append((h, main_[i], now[i], law))
        if not n and len(worst.setdefault(key, [])) < 4:
            worst[key].append((h["month"], h["n"], h["w"], h["who"], h["rent"], h["care"], "main", main_[i], "earlier", earlier[i], "now", now[i], "law", law))
        if not n:
            worst.setdefault("largest " + band, [0]); worst["largest " + band][0] = max(worst["largest " + band][0], abs(now[i] - law))
    print("\nCOUNT: homes | right in both | right only now | right only on main | right in neither | right at the earlier commit | largest move from main, a month")
    for key in sorted(rows):
        print(" | ".join(map(str, (*key, *rows[key]))))
    for band in "ABC":
        print("sum", band, [sum(v[c] for k, v in rows.items() if k[0][0] == band) for c in range(6)])
    print("not settled by the sources (everybody eligible, a cent under a printed limit above the exact percentage), homes and moved from main:", unsettled)
    print("FURTHER FROM THE LAW THAN ON MAIN:", len(losers))
    for row in losers[:200]:
        print(row)
    print("\nnot right now, at most four a group:")
    for key, some in worst.items():
        print(key, some)
    print("\nNAMED, a year's SNAP and November's: main | earlier | now")
    for name in got["main"]["named"]:
        print(name, "|", *(f"{got[w]['named'][name]} |" for w in ("main", "earlier", "now")))


T0 = time.time()
if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in TREES:
        calculate(sys.argv[1])
    else:
        main()
