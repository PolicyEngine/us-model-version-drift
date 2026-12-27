"""1,000 made-up Indiana homes for program years 2021 to 2025, every other one with a second SPM unit, and their twins. Ordinary amounts."""
import copy, random
R = random.Random(13301)
FUEL = dict(NATURAL_GAS="gas_expense", ELECTRICITY="pre_subsidy_electricity_expense", PROPANE="bottled_gas_expense", WOOD="wood_expense", FUEL_OIL="fuel_oil_expense")
MONTHLY = ["is_in_foster_care", "is_incarcerated", "is_in_medicaid_facility", "is_in_residential_care_facility", "ssi_lives_in_medical_treatment_facility"]; ANY_AGE = ["is_in_residential_care_facility", "in_out_of_home_care_facility"]; ADULT = MONTHLY[1:] + ["in_out_of_home_care_facility"]
BASE = dict(immigration_status="CITIZEN", employment_income=0, qualified_medicaid_waiver_payments=0, social_security_retirement=0, social_security_disability=0, child_support_expense=0, rent=0, is_veteran=False, is_pregnant=False, is_disabled=False,
            is_in_secondary_school=False, is_full_time_college_student=False, is_tax_unit_dependent=False, ssi=0, receives_ssi=False, receives_medicaid=False, medicare_part_b_premium=0, in_out_of_home_care_facility=False, **{m: False for m in MONTHLY})
def P(age, pay=0, **k): return dict(BASE, age=age, employment_income=pay, **k)
def pay(top=48000): return R.choice([0, 100 * R.randrange(20, top // 100), 100 * R.randrange(20, top // 100), R.randrange(2000, top), R.randrange(200000, top * 100) / 100])
def grown(top=48000):
    p = P(R.randrange(22, 59), pay(top))
    if R.random() < .06: p["is_veteran"] = True
    if R.random() < .05: p["child_support_expense"] = 100 * R.randrange(5, 60)
    if R.random() < .06: p["immigration_status"] = R.choice(["LEGAL_PERMANENT_RESIDENT", "UNDOCUMENTED"])
    if R.random() < .04 and p["age"] < 45: p["is_pregnant"] = True
    return p
def family(): return [grown()] + ([grown()] if R.random() < .3 else []) + [P(R.randrange(0, 18)) for _ in range(R.choice([0, 0, 1, 1, 2, 3]))]
def older(): return [P(R.randrange(62, 90), R.choice([0, 0, 0, 100 * R.randrange(20, 120)]), social_security_retirement=100 * R.randrange(70, 300)) if R.random() < .7 else P(R.randrange(25, 60), 0, social_security_disability=100 * R.randrange(70, 240))]
def away(y):
    """somebody whom Section 3.3 leaves out; one in twelve is away for part of the year only"""
    w = R.randrange(5)
    if w == 0: p, f = P(R.randrange(22, 59), R.choice([0, 0, 100 * R.randrange(20, 300)])), R.choice(ADULT)
    elif w == 1: p, f = P(R.randrange(62, 88), 0, social_security_retirement=100 * R.randrange(60, 300)), R.choice(["is_in_medicaid_facility", "ssi_lives_in_medical_treatment_facility"])
    elif w == 2: p, f = P(R.randrange(0, 17)), "is_in_foster_care"
    elif w == 3: p, f = P(R.randrange(6, 18)), R.choice(ANY_AGE)
    else: p, f = P(R.randrange(0, 6)), R.choice(ANY_AGE + ["is_in_foster_care"])
    p[f] = True if f not in MONTHLY or R.random() > 1 / 12 else (lambda n: {f"{y}-{m:02d}": m <= n for m in range(1, 13)})(R.randrange(1, 9))
    return p
def second(y):
    w = R.random()
    if w < .5: return [grown()]
    if w < .62: return family()
    if w < .72: return older()
    if w < .80: return [P(R.randrange(18, 26), R.choice([0, 100 * R.randrange(10, 250)]), is_full_time_college_student=True, immigration_status="UNDOCUMENTED")]
    if w < .85: return [P(R.randrange(18, 21), R.choice([0, 100 * R.randrange(10, 250)]), is_in_foster_care=True)]
    return [grown(), away(y)]
def home(y, two):
    if R.random() < .05: w = 100 * R.randrange(60, 380); one = older() + [P(R.randrange(20, 59), w, qualified_medicaid_waiver_payments=w)]
    else: one = family() if R.random() < .8 else older()
    if R.random() < .65: one += [away(y) for _ in range(R.choice([1, 1, 1, 2]))]
    us = [one] + ([second(y)] if two else []); fuel = R.choices(list(FUEL), [50, 22, 15, 4, 9])[0]; dw = R.choices(["SINGLE_FAMILY", "MOBILE_HOME", "MULTI_UNIT"], [55, 15, 30])[0]; rent = R.random() < .1; own = R.random() < .25; H = dict(year=y, units=[], pays=not rent)
    for i, u in enumerate(us):
        s = dict(heating_type=fuel, in_eap_dwelling_type=dw, pre_subsidy_electricity_expense=0); s[FUEL[fuel]] = 0
        if rent: u[0]["rent"] = 100 * R.randrange(24, 90) if i == 0 or R.random() < .5 else 0
        elif i == 0 or own: s["pre_subsidy_electricity_expense"] = R.randrange(300, 2400); s[FUEL[fuel]] = R.randrange(300, 2400)
        H["units"].append(dict(people=u, bills=s))
    return H
def always(p, f): return all(p[f].values()) if isinstance(p[f], dict) else bool(p[f])
def out(p): return any(always(p, f) for f in (ADULT if p["age"] >= 18 else ANY_AGE + ["is_in_foster_care"]))
def apart(h):
    """the home without the people whom Section 3.3 leaves out, SPM units as they are"""
    return dict(h, units=[dict(u, people=[p for p in u["people"] if not out(p)]) for u in h["units"]])
def together(h):
    """the same, all SPM units as one household"""
    b = {}
    for u in h["units"]:
        for k, v in u["bills"].items(): b[k] = v if isinstance(v, str) else b.get(k, 0) + v
    return dict(h, units=[dict(people=[p for u in apart(h)["units"] for p in u["people"]], bills=b)])
def case(name, homes):
    year = homes[0]["year"]; ppl = [p for h in homes for u in h["units"] for p in u["people"]]; dated = {m for m in MONTHLY if any(isinstance(p[m], dict) for p in ppl)}  # an entry has one form for everybody
    full = lambda p: {k: {f"{year}-{m:02d}": v for m in range(1, 13)} if k in dated and not isinstance(v, dict) else v for k, v in p.items()}; pe, tu, su, hh = {}, {}, {}, {}; i = j = t = 0
    for k, h in enumerate(homes, 1):
        every = []
        for u in h["units"]:
            ids = []; j += 1
            for p in u["people"]:
                i += 1; ids.append(f"p{i}"); pe[f"p{i}"] = full(p)
                if p["age"] >= 18 or len(ids) == 1: t += 1; tu[f"t{t}"] = dict(members=[f"p{i}"])
                else: tu[f"t{t}"]["members"].append(f"p{i}"); pe[f"p{i}"]["is_tax_unit_dependent"] = True
            su[f"s{j}"] = dict(members=ids, **u["bills"]); every += ids
        hh[f"h{k}"] = dict(members=every, state_code="IN", tenant_pays_utilities=h["pays"])
    return dict(name=name, period=year, input=dict(people=pe, tax_units=tu, spm_units=su, households=hh))
def draws():
    """[(name, homes)], 50 homes a case; twins have the suffix A (units apart) or B (one household)"""
    S = []
    for y in range(2021, 2026):
        hs = [home(y, n % 2 == 1) for n in range(200)]
        for b in range(4): S.append((f"new {y} {b + 1}", hs[50 * b:50 * b + 50]))
    return S
def examples():
    gas = dict(heating_type="NATURAL_GAS", gas_expense=1000, pre_subsidy_electricity_expense=1000); no = dict(heating_type="NATURAL_GAS", gas_expense=0, pre_subsidy_electricity_expense=0); E = []
    def a(n, y, *u): E.append(("example " + n, [dict(year=y, pays=True, units=[dict(people=copy.deepcopy(p), bills=b) for p, b in u])]))
    for y in (2026, 2027):
        a(f"{y}: payer $30,000, roommate $24,000", y, ([P(40, 30000)], gas), ([P(33, 24000)], no))
        a(f"{y}: the same with four times $6,000 for the year ($3,600 and $2,400 in three months)", y, ([P(40, 14400)], gas), ([P(33, 9600)], no))
        a(f"{y}: parent $20,000 in a group home with the bills, child 16 and roommate $4,000 at home", y, ([P(45, 20000, is_in_residential_care_facility=True), P(16)], gas), ([P(28, 4000)], no))
        a(f"{y}: child 16 and roommate $4,000, no bills in their name", y, ([P(16)], no), ([P(28, 4000)], no))
        a(f"{y}: retiree 70 with $20,000, relative with $30,000 of waiver pay, one unit", y, ([P(70, 0, social_security_retirement=20000), P(45, 30000, qualified_medicaid_waiver_payments=30000)], gas))
        a(f"{y}: the same, two units", y, ([P(70, 0, social_security_retirement=20000)], gas), ([P(45, 30000, qualified_medicaid_waiver_payments=30000)], no))
        a(f"{y}: the same pay without the waiver entry, one unit", y, ([P(70, 0, social_security_retirement=20000), P(45, 30000)], gas))
    for y in range(2021, 2026):
        a(f"{y}: adult $34,000, spouse in prison, other adult $4,000", y, ([P(45, 34000), P(44, is_incarcerated=True)], gas), ([P(28, 4000)], no)); a(f"{y}: the same without the other adult", y, ([P(45, 34000), P(44, is_incarcerated=True)], gas))
    return E
