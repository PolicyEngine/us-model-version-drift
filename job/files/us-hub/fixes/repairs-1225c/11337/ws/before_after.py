"""Texas TANF households on main, on the pull request's earlier commit and on this change, then a sweep at the chart amount."""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "repo")
MAIN = "16536b4f3ed849b67ff66deec9c9e40b72995f45"
EARLIER = "b356b8f04eb23b2c6ace910df64506c6642adede"
OCT, NOV, SEP = "2026-10", "2026-11", "2026-09"


def family(wages, parents=2, children=2, month=OCT, enrolled=(OCT,), receives=(), extra=None, child=None, unit=None):
    people = {}
    for n in range(parents):
        people[f"p{n}"] = {"age": {"2026": 30}, "is_tax_unit_head_or_spouse": {"2026": True}}
    for n in range(children):
        people[f"c{n}"] = {"age": {"2026": 8}, **(child or {})}
    people["p0"]["employment_income"] = {"2026": wages}
    people["p0"].update(extra or {})
    names = list(people)
    spm = {"members": names, **(unit or {})}
    if enrolled:
        spm["is_tanf_enrolled"] = {m: True for m in enrolled}
    if receives:
        spm["receives_tanf"] = {m: True for m in receives}
    return month, {"people": people, "spm_units": {"u": spm}, "households": {"h": {"members": names, "state_code": {"2026": "TX"}}}}


CASES = {
    "two parents, two children, $1,751 a month": family(21012),
    "two parents, three children, $1,788 a month": family(21456, children=3),
    "one parent, five children, $1,808 a month": family(21696, parents=1, children=5),
    "two parents, two children, $1,751.10 a month": family(21013.2),
    "one parent, one child, $1,682.75 a month": family(20193, parents=1, children=1),
    "November, enrolled in October only, $1,710 a month": family(20520, month=NOV),
    "November, receipt reported for October only, $1,710 a month": family(20520, month=NOV, enrolled=(), receives=(OCT,)),
    "November, no earlier receipt, $1,710 a month": family(20520, month=NOV, enrolled=()),
    "one parent, child on SSI, no income": family(0, parents=1, children=1, child={"receives_ssi": {OCT: True}}),
    "four deduction months used, $1,710 a month": family(20520, extra={"tx_tanf_disregard_months_used": {OCT: 4}}),
    "wages and four other sources, $230.99 countable": family(1999, extra={"survivor_benefits": {"2026": 1031.24}, "veterans_benefits": {"2026": 433.42}, "alimony_income": {"2026": 481.54}, "miscellaneous_income": {"2026": 769.78}}),
    "applicant, $231 of interest a month": family(0, enrolled=(), extra={"interest_income": {"2026": 2772}}),
    "recipient, $231 of interest a month": family(0, extra={"interest_income": {"2026": 2772}}),
    "September, $1,751 a month": family(21012, month=SEP, enrolled=(SEP,)),
}


def households():
    from policyengine_us import CountryTaxBenefitSystem, Simulation
    known = CountryTaxBenefitSystem().variables
    rows = {}
    for name, (month, situation) in CASES.items():
        for person in situation["people"].values():
            for key in [k for k in person if k not in known]:
                del person[key]
        sim = Simulation(situation=situation)
        rows[name] = [round(float(sim.calculate(v, month)[0]), 2) for v in ("tx_tanf_countable_income", "tx_tanf_recognizable_needs_test", "tx_tanf_eligible", "tx_regular_tanf")]
    print("ROWS" + json.dumps(rows))


def sweep():
    """Families whose income is the chart amount to the cent, from two earners and five other sources, and the same with one more cent a year."""
    import numpy as np
    from policyengine_us import Simulation
    rng = np.random.default_rng(1)
    count = 4000
    sources = ["survivor_benefits", "veterans_benefits", "alimony_income", "miscellaneous_income", "interest_income"]
    for parents, children, amount in ((1, 1, 163), (1, 5, 288), (2, 1, 206), (2, 2, 231), (2, 3, 268), (2, 6, 356), (2, 8, 425)):
        _, situation = family(0, parents=parents, children=children)
        situation["axes"] = [[{"name": "interest_income", "count": count, "min": 0, "max": 1, "period": "2026"}]]
        size = parents + children
        for more in (0, 1):
            total = 1200 * amount + 14400 * parents + more  # cents a year: tenth of wages plus the other sources
            tenths = np.stack([rng.integers(14400, total // (2 * parents), count) for _ in range(parents)])
            rest = total - tenths.sum(axis=0)
            cuts = np.sort(rng.integers(0, rest + 1, (len(sources) - 1, count)), axis=0)
            parts = np.diff(np.vstack([np.zeros(count, int), cuts, rest]), axis=0)
            assert (parts.sum(axis=0) + tenths.sum(axis=0) == total).all() and (parts >= 0).all()
            sim = Simulation(situation=situation)
            wages = np.zeros(size * count)
            for n in range(parents):
                wages[n::size] = tenths[n] / 10
            sim.set_input("employment_income", 2026, wages)
            for name, part in zip(sources, parts):
                values = np.zeros(size * count)
                values[0::size] = part / 100
                sim.set_input(name, 2026, values)
            income = sim.calculate("tx_tanf_countable_income", OCT).values if hasattr(sim.calculate("tx_tanf_countable_income", OCT), "values") else sim.calculate("tx_tanf_countable_income", OCT)
            income = np.asarray(income)
            passes = np.asarray(sim.calculate("tx_tanf_recognizable_needs_test", OCT))
            step = np.spacing(np.float32(amount))
            steps = np.round((income.astype(float) - amount) / step).astype(int)
            low, high = int(steps.min()), int(steps.max())
            print(f"{parents} parents, {children} children, chart {amount}, {'one more cent a year' if more else 'exactly the chart amount'}: {int(passes.sum())} of {count} pass; stored income is {low} to {high} steps from the chart amount; more than one step over: {int((steps > 1).sum())}; {income.dtype}")


if os.environ.get("BA_PART") == "households":
    households()
elif os.environ.get("BA_PART") == "sweep":
    sweep()
else:
    core = sys.path[0]
    results = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, sha in (("main", MAIN), ("earlier", EARLIER), ("now", None)):
            tree = REPO
            if sha:
                tree = os.path.join(tmp, name)
                os.mkdir(tree)
                archive = subprocess.run(["git", "-C", REPO, "archive", sha, "policyengine_us"], check=True, capture_output=True).stdout
                subprocess.run(["tar", "-x", "-C", tree], input=archive, check=True)
            code = f"import sys,runpy; sys.path[:0]=[{core!r},{tree!r}]; import policyengine_us; assert policyengine_us.__file__.startswith({tree!r}); runpy.run_path({os.path.abspath(__file__)!r}, run_name='__main__')"
            done = subprocess.run([sys.executable, "-c", code], env=dict(os.environ, BA_PART="households"), capture_output=True, text=True)
            line = next((x for x in done.stdout.splitlines() if x.startswith("ROWS")), None)
            if line is None:
                print(name, "failed", done.stderr[-2500:])
                sys.exit(1)
            results[name] = json.loads(line[4:])
        for case in CASES:
            print(case)
            for name in results:
                income, needs, eligible, grant = results[name][case]
                print(f"    {name:8} countable {income:9.2f}  needs test {bool(needs)!s:5}  eligible {bool(eligible)!s:5}  grant {grant:.2f}")
        code = f"import sys,runpy; sys.path[:0]=[{core!r},{REPO!r}]; runpy.run_path({os.path.abspath(__file__)!r}, run_name='__main__')"
        done = subprocess.run([sys.executable, "-c", code], env=dict(os.environ, BA_PART="sweep"), capture_output=True, text=True)
        print(done.stdout, done.stderr[-2500:] if done.returncode else "")
        sys.exit(done.returncode)
