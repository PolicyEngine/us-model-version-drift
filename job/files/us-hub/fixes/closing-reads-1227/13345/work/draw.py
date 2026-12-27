"""Draws households and compares the student loan payments of two versions of the formulas. Prints counts and at most 200 rows."""
import importlib.util, json, os, pathlib, random, sys, traceback
import numpy as np
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem

OLD = pathlib.Path(os.environ["OLDFORMULAS"])
PLANS = ["income_based_repayment_payment", "pay_as_you_earn_payment", "income_contingent_repayment_payment", "save_plan_payment", "repayment_assistance_plan_payment"]
UNIT = "repayment_assistance_plan_applicable_monthly_payment"
now, main = CountryTaxBenefitSystem(), CountryTaxBenefitSystem()
sys.path.insert(0, str(OLD))
for name in PLANS[:4] + [UNIT]:
    spec = importlib.util.spec_from_file_location("old_" + name, OLD / f"{name}.py")
    module = importlib.util.module_from_spec(spec); sys.modules["old_" + name] = module; spec.loader.exec_module(module)
    main.replace_variable(getattr(module, name))
print("two systems ready", flush=True)


def build(system, year, homes, trace=False):
    people, units, houses = {}, {}, {}
    for h, (members, unit, state) in enumerate(homes):
        ids = [f"p{h}_{i}" for i in range(len(members))]
        people.update(zip(ids, members))
        units[f"u{h}"] = {"members": ids, **unit}
        houses[f"h{h}"] = {"members": ids, "state_code": state}
    builder = SimulationBuilder(); builder.set_default_period(str(year))
    sim = builder.build_from_dict(system, json.loads(json.dumps({"people": people, "tax_units": units, "households": houses})))
    sim.default_calculation_period = builder.default_period
    sim.trace = trace
    return sim


def draw(r, year, own_income, dependent_debt=0.35):
    joint = r.random() < 0.45
    members = [{"age": r.randint(30, 68)}] + ([{"age": r.randint(28, 68)}] if joint else [])
    kids = r.choice([0, 1, 1, 2, 3])
    for i, m in enumerate(members):
        if r.random() < 0.55:
            m["federal_student_loan_balance"] = r.choice([0.01, 40, 900, r.randint(1, 160000), r.randint(1, 40000)])
        if r.random() < 0.15:
            m["federal_ffel_loan_balance"] = r.randint(1, 40000)
        m["federal_student_loan_graduate_share"] = r.choice([0, 0, 0.5, 1])
    for k in range(kids):
        age = r.choice([1, 9, 16, 18, 20, 22, 23])
        m = {"age": age}
        if age >= 16:
            m["employment_income"] = r.choice([0, 6000, 25000, 48000])
            m["is_full_time_student"] = r.random() < 0.6
        if age >= 18 and r.random() < dependent_debt:
            m["federal_student_loan_balance"] = r.randint(1, 60000)
            if own_income:
                m["income_driven_repayment_dependent_adjusted_gross_income"] = r.choice([0, 15000, 28000, 52000])
        if age >= 18 and r.random() < 0.1:
            m["federal_ffel_loan_balance"] = r.randint(1, 9000)
        members.append(m)
    for m in members:
        m["federal_student_loan_interest_rate"] = r.choice([0, 0.0375, 0.06, 0.0855])
        m["is_income_based_repayment_new_borrower"] = r.random() < 0.3
        if year >= 2026:
            m["has_federal_student_loan_made_on_or_after_2026_07_01"] = r.random() < 0.15
    status = "JOINT" if joint else ("HEAD_OF_HOUSEHOLD" if kids else r.choice(["SINGLE", "SINGLE", "SEPARATE"]))
    agi = r.choice([0, r.randint(0, 40000), r.randint(20000, 90000), r.randint(20000, 90000), r.randint(60000, 400000)]) + r.choice([0, 0.01, 0.99])
    return members, {"filing_status": status, "adjusted_gross_income": agi}, r.choice(["OH", "CA", "AK", "HI", "PR"])


losers = []
def note(*row):
    if len(losers) < 200:
        losers.append(row)

# 1. 2015 to 2030: every amount has to stay exactly the same
r = random.Random(13345)
compared = different = positive = people_n = 0
for year in range(2015, 2031):
    for own in (True, False):
        homes = [draw(r, year, own) for _ in range(90)]
        a, b = build(main, year, homes), build(now, year, homes)
        people_n += sum(len(h[0]) for h in homes)
        for month in (1, 6, 7, 12):
            for name in PLANS + [UNIT]:
                x, y = a.calculate(name, f"{year}-{month:02d}"), b.calculate(name, f"{year}-{month:02d}")
                compared += len(x); positive += int((x > 0).sum()); bad = np.flatnonzero(x != y); different += len(bad)
                for i in bad[:3]:
                    note("2015+", year, month, name, float(x[i]), float(y[i]))
    print(year, "done", compared, different, flush=True)
print(f"PART 1 2015-2030: {people_n} people, {compared} monthly amounts, {positive} above zero, {different} different", flush=True)

# 2. before 2015: one family in a run, against a hand calculation from the rule
FPG = {2013: {"C": (11490, 4020), "AK": (14350, 5030), "HI": (13230, 4620)}, 2014: {"C": (11670, 4060), "AK": (14580, 5080), "HI": (13420, 4670)}}
def small(amount, direct):
    return min(0 if amount < 5 - 1e-9 else max(round(amount, 2), 10), direct)
def hand(year, month, name, home, roles):
    members, unit, state = home
    get = lambda m, k: m.get(k, 0) or 0
    first, more = FPG[year][state if state in ("AK", "HI") else "C"]
    couple = sum(get(m, "federal_student_loan_balance") + get(m, "federal_ffel_loan_balance") for m, hs in zip(members, roles) if hs)
    res = []
    for m, hs in zip(members, roles):
        d, f = get(m, "federal_student_loan_balance"), get(m, "federal_ffel_loan_balance")
        if d <= 0 or name in (PLANS[3], PLANS[4]):  # REPAYE from July 2016, RAP from July 2026
            res.append(0); continue
        if name == PLANS[2]:
            res.append(None); continue  # needs the 2013 or 2014 factor table
        income, size = (unit["adjusted_gross_income"], len(members)) if hs else (m.get("income_driven_repayment_dependent_adjusted_gross_income", get(m, "employment_income")), 1)
        over = max(income - 1.5 * (first + more * (size - 1)), 0) / 12
        rate = 0.1 if name == PLANS[1] or (m["is_income_based_repayment_new_borrower"] and (year, month) >= (2014, 7)) else 0.15
        i, e = m["federal_student_loan_interest_rate"] / 12, d + f
        ten = min(max(e * i / (1 - (1 + i) ** -120) if i else e / 120, 50), e)
        res.append(small(min(rate * over, ten) * d / (couple if hs else e), d))
    return res
def run(system, year, homes, name, month, trace=False):
    try:
        return build(system, year, homes, trace).calculate(name, f"{year}-{month:02d}")
    except Exception as error:
        return f"stops: {type(error).__name__}"
count = {}
def add(*key):
    count[key] = count.get(key, 0) + 1
kept = {}
for n in range(110):
    year = r.choice([2013, 2014, 2014])
    home = draw(r, year, r.random() < 0.5, 0.2)
    if n % 4 == 0:  # families without any debt
        for m in home[0]:
            m.pop("federal_student_loan_balance", None); m.pop("federal_ffel_loan_balance", None)
    roles = [bool(v) for v in build(now, year, [home]).calculate("is_tax_unit_head_or_spouse", year)]
    kept[n] = (year, home)
    dep_debt = any((not hs) and m.get("federal_student_loan_balance", 0) > 0 for m, hs in zip(home[0], roles))
    any_debt = any(m.get("federal_student_loan_balance", 0) > 0 for m in home[0])
    kind = "no debt" if not any_debt else "a child owes" if dep_debt else "only head or spouse owes, child" if not all(roles) else "only head or spouse owes, no child"
    for name in PLANS:
        for month in (3, 10):
            x, y, z = run(main, year, [home], name, month), run(now, year, [home], name, month), hand(year, month, name, home, roles)
            m_ = "stops" if isinstance(x, str) else "number"
            if isinstance(y, str):
                n_ = "stops"
            elif any(v is None for v in z):
                n_ = "number, no hand value"
            else:
                n_ = "right" if np.all(np.abs(np.asarray(y, float) - np.asarray(z, float)) <= 0.0101) else "WRONG"
            if m_ == "number" and n_ != "stops" and not np.array_equal(x, y):
                n_ += " and CHANGED"
            add(name, f"{year}-{month:02d}", kind, "main " + m_, "now " + n_)
            if "WRONG" in n_ or "CHANGED" in n_ or (m_ == "number" and n_ == "stops"):
                note("before 2015", year, month, name, kind, x if isinstance(x, str) else [round(float(v), 4) for v in x], y if isinstance(y, str) else [round(float(v), 4) for v in y], z, json.dumps(home)[:400])
print("PART 2 before 2015, one family in a run:")
for key in sorted(count):
    print("  ", count[key], *key, sep=" | ")
sys.stdout.flush()

# 3. two families in one run give what each gives alone
same = other = joint_stop = skipped = 0
for n in range(60):
    i, j = r.sample(sorted(kept), 2)
    (yi, hi), (yj, hj) = kept[i], kept[j]
    if yi != yj:
        continue
    for name in PLANS:
        alone = [run(now, yi, [h], name, 10) for h in (hi, hj)]
        both = run(now, yi, [hi, hj], name, 10)
        if any(isinstance(v, str) for v in alone):
            skipped += 1
        elif isinstance(both, str):
            joint_stop += 1; note("pair stops", yi, name)
        elif np.array_equal(both, np.concatenate(alone)):
            same += 1
        else:
            other += 1; note("pair differs", yi, name, [float(v) for v in both], [float(v) for v in np.concatenate(alone)], json.dumps([hi, hj])[:600])
print(f"PART 3 pairs before 2015: same {same}, differ {other}, together stops but alone not {joint_stop}, one stops alone {skipped}", flush=True)

# 4. with the calculation log switched on
agree = 0; bad = []
for year in (2014, 2019, 2026):
    homes = [draw(r, year, True, 0) for _ in range(6)]
    for name in ("save_plan_payment", "repayment_assistance_plan_payment", "income_based_repayment_payment"):
        x, y = run(now, year, homes, name, 10), run(now, year, homes, name, 10, trace=True)
        if not isinstance(x, str) and not isinstance(y, str) and np.array_equal(x, y):
            agree += 1
        else:
            bad.append((year, name, str(x)[:80], str(y)[:80]))
print("PART 4 with the log: agree", agree, "of 9;", bad, flush=True)

# 5. a reform that starts the Repayment Assistance Plan in 2024
from policyengine_core.periods import instant
for system in (now, main):
    system.parameters.gov.ed.student_loans.repayment_assistance_plan.in_effect.update(start=instant("2024-01-01"), stop=instant("2026-06-30"), value=True)
    if hasattr(system, "reset_parameters_caches"): system.reset_parameters_caches()
    if hasattr(system, "_parameters_at_instant_cache"): system._parameters_at_instant_cache.clear()
compared = different = positive = 0
for year in (2023, 2024, 2025):
    homes = [draw(r, year, True) for _ in range(120)]
    a, b = build(main, year, homes), build(now, year, homes)
    for month in (1, 7, 12):
        for name in (PLANS[4], UNIT):
            x, y = a.calculate(name, f"{year}-{month:02d}"), b.calculate(name, f"{year}-{month:02d}")
            compared += len(x); positive += int((x > 0).sum()); different += int((x != y).sum())
print(f"PART 5 plan started in 2024 by a reform: {compared} amounts, {positive} above zero, {different} different")
print("LOSERS", len(losers))
for row in losers[:200]:
    print("  ", *row, sep=" | ")
