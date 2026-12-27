"""On a GitHub runner: draw households at one commit, compare the new deduction with the earlier formula and with a separate reading of the statute, and run three property test files."""
import collections, os, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
CHANGE = os.environ["CHANGE"]
TREE = "/w/draw-tree"
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", CHANGE]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
print("commit", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
sys.path[:0] = [CORE, TREE]
os.chdir(TREE)
import numpy as np
from policyengine_us import Simulation

D, T = "nm_medical_care_expense_deduction", "nm_income_tax_before_non_refundable_credits"


EARLIER = '''from policyengine_us.model_api import *


class nm_medical_care_expense_deduction(Variable):  # the formula before the change
    value_type = float
    entity = TaxUnit
    label = "earlier formula"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.deductions.medical_care_expense
        fs = tax_unit("filing_status", period)
        s = fs.possible_values
        agi = tax_unit("adjusted_gross_income", period)
        fed = tax_unit("tax_unit_itemizes", period) * tax_unit("medical_expense_deduction", period)
        left = max_(0, tax_unit("itemized_medical_expenses", period) - fed)
        rate = select(
            [fs == s.SINGLE, fs == s.JOINT, fs == s.HEAD_OF_HOUSEHOLD, fs == s.SEPARATE, fs == s.SURVIVING_SPOUSE],
            [p.single.calc(agi, right=True), p.joint.calc(agi, right=True), p.head_of_household.calc(agi, right=True), p.separate.calc(agi, right=True), p.surviving_spouse.calc(agi, right=True)],
        )
        return left * rate


class earlier(Reform):
    def apply(self):
        self.update_variable(nm_medical_care_expense_deduction)
'''
os.makedirs('/w/earlier', exist_ok=True)
pathlib.Path('/w/earlier/earlier_formula.py').write_text(EARLIER)
sys.path.append('/w/earlier')
from earlier_formula import earlier


def statute_rate(status, agi, year):
    """7-2-37(A) and (B), written from the text."""
    if not 2015 <= year <= 2024:
        return 0.0
    first, second = {"JOINT": (30000, 70000), "SURVIVING_SPOUSE": (30000, 70000), "SINGLE": (15000, 35000), "SEPARATE": (15000, 35000), "HEAD_OF_HOUSEHOLD": (20000, 50000)}[status]
    return 0.25 if agi <= first else 0.15 if agi <= second else 0.10


r = random.Random(20261227)
count, tax_count, moved, kinds, losers = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), []
biggest = 0
for year in (2015, 2016, 2018, 2020, 2021, 2023, 2024, 2025):
    people, tu, mu, hh, facts = {}, {}, {}, {}, []
    for i in range(300):
        joint, kid = r.random() < 0.4, r.random() < 0.3
        state = "NM" if r.random() < 0.95 else r.choice(["AZ", "CO", "TX"])
        zero = r.random() < 0.7
        ns, care, dep_care, wages_all = [], 0, 0, 0
        for n in "ab"[: 1 + joint]:
            a = {"age": r.choice([19, 26, 40, 55, 64, 65, 72, 85])}
            if r.random() < 0.15: a["is_blind"] = True
            if zero:
                how = r.choice(["none", "none", "ss", "loss", "wage_loss", "capital_loss", "ssi"])
                if how == "ss" and a["age"] >= 64: a["social_security_retirement"] = r.choice([6000, 9000, 12000])
                if how == "loss": a["self_employment_income"] = -r.choice([1, 500, 5000, 30000])
                if how == "wage_loss": a["employment_income"], a["self_employment_income"] = 10000, -r.choice([10000, 10000.01, 25000])
                if how == "capital_loss": a["long_term_capital_gains"] = -r.choice([1000, 8000])
                if how == "ssi": a["is_disabled"] = True
            else:
                a["employment_income"] = r.choice([0.01, 100, 9000, 15000, 15000.01, 20000, 30000, 35000, 60000, 120000])
            a["other_medical_expenses"] = r.choice([0, 0, 350, 1000, 2750, 6000, 14000, 26000])
            if r.random() < 0.4: a["health_insurance_premiums"] = r.choice([600, 2400, 9000])
            wages_all += a.get("employment_income", 0)
            care += a["other_medical_expenses"]
            k = f"p{i}{n}"; people[k] = a; ns.append(k)
        mu[f"m{i}"] = {"members": list(ns)}
        if kid:
            k = f"p{i}k"; dep_care = r.choice([0, 0, 500, 3000])
            people[k] = {"age": r.choice([3, 10, 17]), "other_medical_expenses": dep_care}; ns.append(k); mu[f"mk{i}"] = {"members": [k]}
        unit = {"members": ns}
        if state == "NM" and r.random() < 0.5: unit["nm_other_additions"] = r.choice([5000, 30000, 90000])
        unit["filing_status"] = "JOINT" if joint else r.choice(["HEAD_OF_HOUSEHOLD", "HEAD_OF_HOUSEHOLD", "SURVIVING_SPOUSE"]) if kid else r.choice(["SINGLE", "SINGLE", "SINGLE", "SEPARATE"])
        tu[f"t{i}"] = unit
        hh[f"h{i}"] = {"members": list(ns), "state_code": state}
        excluded = r.random() < 0.05  # own care that the statute leaves out
        facts.append((state, care, dep_care, wages_all, r.random() < 0.7, excluded))
    status = [tu[f"t{i}"]["filing_status"] for i in range(300)]
    dated = lambda group: {k: {n: v if n == "members" else {str(year): v} for n, v in e.items()} for k, e in group.items()}
    same = {k: {"members": v["members"]} for k, v in hh.items()}
    situation = {"people": dated(people), "tax_units": dated(tu), "marital_units": mu, "households": dated(hh), "spm_units": same, "families": same}
    got = {}
    for name, extra in (("now", {}), ("main", {"reform": earlier})):
        sim = Simulation(situation=situation, **extra)
        got[name] = {v: np.asarray(sim.calculate(v, year), dtype=float) for v in (D, T, "adjusted_gross_income", "medical_expense_deduction", "itemized_medical_expenses", "nm_taxable_income", "income_tax")}
        got[name]["it"] = np.asarray(sim.calculate("tax_unit_itemizes", year))
        got[name]["other"] = np.asarray(sim.calculate("snap", year), dtype=float) if year >= 2020 else np.zeros(300)
    n, m = got["now"], got["main"]
    for i, (state, care, dep, wages, funded, excluded) in enumerate(facts):
        agi = n["adjusted_gross_income"][i]
        for v in ("adjusted_gross_income", "medical_expense_deduction", "itemized_medical_expenses", "income_tax", "other"):
            if n[v][i] != m[v][i]: moved["another amount moved: " + v] += 1
        change = n[D][i] - m[D][i]
        if state != "NM":
            count["other state"] += 1
            if n[D][i] or m[D][i]: moved["another state has an amount"] += 1
            continue
        if agi > 0 and change: moved["moved above zero"] += 1
        if year == 2025 and (n[D][i] or m[D][i]): moved["an amount in 2025"] += 1
        premiums = n["itemized_medical_expenses"][i] - care - dep
        counted = (0 if excluded else care) + dep + (min(premiums, wages) if funded else 0)
        fed = n["it"][i] * n["medical_expense_deduction"][i]
        law = statute_rate(status[i], agi, year) * max(0, counted - fed)
        a, b = abs(m[D][i] - law) <= 0.02, abs(n[D][i] - law) <= 0.02
        kind = "right in both" if a and b else "only now" if b else "only main" if a else "neither"
        zone = "at or below zero" if agi <= 0 else "above zero"
        count[zone, kind] += 1
        nearer = abs(n[D][i] - law) - abs(m[D][i] - law)
        if nearer < -0.02: count[zone, "closer"] += 1
        if nearer > 0.02:
            count[zone, "further"] += 1
            kinds["further, own care left out by the statute" if excluded else "further, other reason"] += 1
            if len(losers) < 40: losers.append((year, status[i], round(agi, 2), "care", care, "child", dep, "premiums", round(premiums, 2), "itemizes", bool(n["it"][i]), "left out", excluded, "main", round(m[D][i], 2), "now", round(n[D][i], 2), "law", round(law, 2)))
        if kind == "neither" and agi <= 0:
            kinds["neither: child's care" if dep else "neither: premiums" if premiums else "neither: own care left out" if excluded else "neither: other"] += 1
            if n[D][i] > law + 0.02 and not excluded: kinds["neither and too high, care not left out"] += 1
        # the tax follows by the marginal effect of the deduction alone
        if n[T][i] > m[T][i] + 0.01: moved["tax went up"] += 1
        if n[T][i] < m[T][i] - 0.01: moved["tax went down"] += 1; biggest = max(biggest, m[T][i] - n[T][i])
        if agi <= 0 and m["nm_taxable_income"][i] > 0 and abs((m["nm_taxable_income"][i] - n["nm_taxable_income"][i]) - min(change, m["nm_taxable_income"][i])) > 0.05: moved["taxable income did not follow"] += 1
    print("year", year, "done", flush=True)
for title, c in (("deduction", count), ("moved", moved), ("kinds", kinds)):
    print("==", title)
    for k, v in sorted(c.items(), key=str): print("  ", k, v)
print("largest fall in tax", round(biggest, 2))
print("== further from the law, at most 40")
for l in losers: print("  ", *l)
tests = ["policyengine_us/tests/core/test_schedule_a_payer_attribution_properties.py", "policyengine_us/tests/core/test_nm_ctc_children_medical_exemption_invariants.py", "policyengine_us/tests/core/test_schedule_a_pre_tax_premium_invariants.py"]
done = 0
for t in tests:
    code = f"import sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nimport pytest\nsys.exit(pytest.main(['-q', '-x', '-p', 'no:cacheprovider', {t!r}]))"
    x = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=TREE, capture_output=True, text=True)
    print("rc", x.returncode, t, "|", (x.stdout.strip().splitlines() or ["no output"])[-1][:200], flush=True)
    done |= x.returncode
sys.exit(done)
