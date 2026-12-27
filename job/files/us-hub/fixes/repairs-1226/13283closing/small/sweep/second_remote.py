"""On a GitHub runner, after sweep_remote.py: a year's amounts of the homes above $98,304 that two entries leave open, and a check that
nobody else moves between the pull request's earlier commit and the new one. One calculation at a time. Prints counts and at most 200 rows."""
import json, os, pathlib, random, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sweep_remote as first

W, TREES, CORE = first.W, {k: first.TREES[k] for k in ("earlier", "now")}, first.CORE
YEAR = "2026"


def random_homes():
    """Homes with several kinds of income in whole cents. In half of the Oregon ones the total is close to the state's limit."""
    r = random.Random(2613283)
    homes = []
    for i in range(3000):
        state = "OR" if i < 2000 else r.choice(("FL", "MD", "MI", "OH", "WA", "NY", "TX", "IL", "MA", "PA", "CO", "LA"))
        n = r.choice((1, 2, 3, 4, 5, 6, 7, 8, 9, 10))
        base = first.LIMIT["2026-06"].get(n, 2660 if n == 1 else 9287 + 947 * (n - 8)) * 1200
        total = base + r.choice((-1, 0, 1, r.randint(-60000, 60000))) if r.random() < 0.5 else r.randint(300_000, int(base * 1.1))
        status = r.choice(("none", "none", "UNDOCUMENTED", "student")) if n > 1 else "none"
        kinds = r.sample(("employment_income", "social_security", "self_employment_income_before_lsr", "pension_income", "alimony_income"), r.randint(1, 3))
        paid = r.randint(0, 600_000) if r.random() < 0.25 else 0
        left, parts = total + paid, []
        for j, kind in enumerate(kinds):
            amount = left if j == len(kinds) - 1 else r.randint(0, left)
            left -= amount
            parts.append((r.randint(0, min(n, 2) - 1), kind, amount))
        homes.append(dict(state=state, n=n, status=status, parts=parts, paid=paid, rent=r.randint(0, 3500), care=r.randint(0, 3500) if n > 2 else 0, costs=r.random() < 0.5, age=r.choice((40, 40, 40, 67))))
    return homes


def build(homes, month):
    people, spm, tax, house = {}, {}, {}, {}
    for i, h in enumerate(homes):
        members = [f"p{i}_{j}" for j in range(h["n"])]
        for j, key in enumerate(members):
            people[key] = {"age": {YEAR: h["age"] if j == 0 else 40 if j == 1 else 2 + j}, "ssi": {month: 0}}
            if j < 2:
                people[key]["weekly_hours_worked_before_lsr"] = {YEAR: 40}
            else:
                people[key]["is_tax_unit_dependent"] = {YEAR: True}
        for who, kind, amount in h["parts"]:
            facts = people[members[who]].setdefault(kind, {YEAR: 0})
            facts[YEAR] = round(facts[YEAR] + amount / 100, 2)
        if h["paid"]:
            people[members[0]]["child_support_expense"] = {YEAR: h["paid"] / 100}
        if h["status"] == "UNDOCUMENTED":
            people[members[1]]["immigration_status"] = {YEAR: "UNDOCUMENTED"}
        if h["status"] == "student":
            people[members[1]]["is_snap_ineligible_student"] = {month: True}
        spm[f"s{i}"] = {"members": members, "housing_cost": {YEAR: h["rent"] * 12}, "childcare_expenses": {YEAR: h["care"] * 12}, "snap_utility_allowance": {month: 0}, "tanf": {month: 0}, "snap_self_employment_has_allowable_cost": {YEAR: h["costs"]}}
        tax[f"t{i}"] = {"members": members}
        house[f"h{i}"] = {"members": members, "state_code": {YEAR: h["state"]}}
    return {"people": people, "spm_units": spm, "tax_units": tax, "households": house}


def open_homes():
    """Homes at or a cent under the June limit whose larger wage is above $98,304."""
    return [h for h in first.draw() if h["month"] == "2026-06" and h["step"] < 1 and max(h["w"]) > 98_304_00]


def calculate(which):
    tree = TREES[which]
    sys.path[:0] = [CORE, tree]
    os.chdir(tree)
    import numpy as np
    from policyengine_core.simulations import SimulationBuilder
    from policyengine_us import CountryTaxBenefitSystem
    system = CountryTaxBenefitSystem()

    def simulate(values, period):
        builder = SimulationBuilder()
        builder.set_default_period(period)
        return builder.build_from_dict(system, values)

    sim = simulate(build(random_homes(), "2026-06"), "2026-06")
    out = {"random": [round(float(x), 2) for x in sim.calculate("snap", "2026-06")]}
    if which == "now":
        homes = open_homes()
        values = first.situation(homes, "2026-06")
        for unit in values["spm_units"].values():
            unit["snap_utility_allowance"] = unit["tanf"] = first.none
        sim = simulate(values, "2026")
        months = np.array([np.asarray(sim.calculate("snap", m), dtype=float) for m in first.MONTHS])
        out["year"] = [round(float(x), 2) for x in months.sum(axis=0)]
        out["june"] = [round(float(x), 2) for x in months[5]]
    (W / f"second-{which}.json").write_text(json.dumps(out))
    print(which, "done", flush=True)


def main():
    W.mkdir(parents=True, exist_ok=True)
    first.fetch(TREES["earlier"], first.EARLIER); first.fetch(TREES["now"], first.MAIN)
    git = lambda *a: subprocess.run(["git", "-C", TREES["now"], *a], check=True, capture_output=True, text=True).stdout.strip()
    git("apply", "--index", str(first.F / "change.patch"))
    assert git("write-tree") == first.word("tree.txt")
    print("tree is the commit's tree: True", first.word("head"), flush=True)
    for which in TREES:
        subprocess.run([sys.executable, "-B", __file__, which], check=True, env={**os.environ, "SWEEP_CORE": CORE})
    got = {which: json.loads((W / f"second-{which}.json").read_text()) for which in TREES}
    homes = random_homes()
    moved = [i for i in range(len(homes)) if abs(got["now"]["random"][i] - got["earlier"]["random"][i]) > 0.5]
    print("random homes", len(homes), "with SNAP", sum(x > 0 for x in got["now"]["random"]), "moved from the earlier commit", len(moved))
    for i in moved[:100]:
        print(homes[i], "earlier", got["earlier"]["random"][i], "now", got["now"]["random"][i])
    paid, unpaid, more = [], [], 0
    amounts = {}
    for h, year, june in zip(open_homes(), got["now"]["year"], got["now"]["june"]):
        law, open_ = first.lawful(h, "2026-06")
        if open_:
            continue
        amounts[(h["pair"], h["step"])] = year
        if h["step"] == 0 and june > 0.5:
            paid.append((year, h["n"], h["w"], h["mixed"], h["rent"], h["care"]))
        if h["step"] == -1 and law and june < 0.5:
            unpaid.append((law, h["n"], h["w"], h["mixed"], h["who"], h["rent"], h["care"]))
    print("June homes above 98,304 at the limit that get SNAP:", len(paid), "largest for the year", sorted(paid, reverse=True)[:4])
    print("June homes above 98,304 a cent under the limit that get none though the rule pays:", len(unpaid), "largest for June", sorted(unpaid, reverse=True)[:4])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in TREES:
        calculate(sys.argv[1])
    else:
        main()
