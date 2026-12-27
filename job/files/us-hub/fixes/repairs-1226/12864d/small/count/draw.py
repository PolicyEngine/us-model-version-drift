"""Made-up Indiana homes of the kinds that the last steps touch. Whole dollars, ordinary amounts."""
import random
R = random.Random(20261227)
BILL = dict(NATURAL_GAS="gas_expense", ELECTRICITY="pre_subsidy_electricity_expense", PROPANE="bottled_gas_expense", WOOD="wood_expense", FUEL_OIL="fuel_oil_expense")
BASE = dict(immigration_status="CITIZEN", employment_income=0, social_security_retirement=0, social_security_disability=0, child_support_expense=0, rent=0, is_veteran=False, is_pregnant=False, is_disabled=False,
            is_in_foster_care=False, is_in_secondary_school=False, is_full_time_college_student=False, is_tax_unit_dependent=False, ssi=0, receives_ssi=False, receives_medicaid=False, medicare_part_b_premium=0)
P = lambda age, pay=0, **k: dict(BASE, age=age, employment_income=pay, **k)
pay = lambda top=48000: R.choice([0, 100 * R.randrange(20, top // 100), 100 * R.randrange(20, top // 100), R.randrange(2000, top)])
def grown(lo=22, hi=59, top=48000):
    p = P(R.randrange(lo, hi), pay(top))
    if R.random() < .06: p["is_veteran"] = True
    if R.random() < .05: p["child_support_expense"] = 100 * R.randrange(5, 60)
    if R.random() < .05: p["immigration_status"] = "LEGAL_PERMANENT_RESIDENT"
    return p
def family(top=48000): return [grown(top=top)] + ([grown(top=top)] if R.random() < .35 else []) + [P(R.randrange(0, 18)) for _ in range(R.choice([0, 1, 1, 2, 3]))]
def older():
    a = P(R.randrange(62, 90), R.choice([0, 0, 0, 100 * R.randrange(20, 120)]), social_security_retirement=100 * R.randrange(70, 300)) if R.random() < .7 else P(R.randrange(25, 60), 0, social_security_disability=100 * R.randrange(70, 240))
    return [a] + ([P(R.randrange(62, 85), 0, social_security_retirement=100 * R.randrange(40, 160))] if R.random() < .2 else [])
NQ = lambda: R.choices(["UNDOCUMENTED", "DACA", "TPS"], [80, 12, 8])[0]
def student(**k): return P(R.randrange(18, 27), R.choice([0, 100 * R.randrange(10, 250), 100 * R.randrange(10, 250)]), **dict(dict(is_full_time_college_student=True, immigration_status=NQ()), **k))
def neighbour():
    """a person who differs from such a student in one fact, so the entries settle that the person counts"""
    return R.choice([lambda: student(immigration_status="CITIZEN"), lambda: student(immigration_status="LEGAL_PERMANENT_RESIDENT"), lambda: student(is_full_time_college_student=False), lambda: student(is_tax_unit_dependent=True)])()
def youth_family(): return [P(R.randrange(18, 21), R.choice([0, 100 * R.randrange(10, 280), 100 * R.randrange(10, 280)]), is_in_foster_care=True)] + [P(R.choice([0, 0, 1, 1, 2, 3])) for _ in range(R.choice([1, 1, 1, 2]))]
def home(units, year, extra=()):
    """The first unit pays the bills. extra: unit numbers that pay for electricity instead of the first."""
    fuel = R.choices(list(BILL), [50, 25, 12, 4, 9])[0]; way = R.choices(["bills", "rent"], [90, 10])[0]; dw = R.choices(["SINGLE_FAMILY", "MOBILE_HOME", "MULTI_UNIT"], [55, 15, 30])[0]
    if extra: way = "bills"; fuel = R.choice(["NATURAL_GAS", "PROPANE"])
    heat, elec = R.randrange(300, 2400), R.randrange(300, 2400); us = []
    for i, u in enumerate(units):
        s = dict(heating_type=fuel, in_eap_dwelling_type=dw)
        if way == "bills" and i == 0:
            s[BILL[fuel]] = heat
            if fuel != "ELECTRICITY" and not extra: s["pre_subsidy_electricity_expense"] = elec
        if i in extra: s["pre_subsidy_electricity_expense"] = elec
        if way == "rent" and (i == 0 or R.random() < .5): u[0]["rent"] = 100 * R.randrange(24, 90)
        us.append(dict(people=u, bills=s))
    return dict(year=year, units=us, pays=way == "bills")
KINDS = {
    "college student, one other unit": (2000, lambda y: home([family(), [student()]], y)),
    "college student, two other units": (2000, lambda y: home([family(), [grown()], [student()]], y)),
    "college student with an electricity bill": (2000, lambda y: home([family(), [student()]], y, (1,))),
    "neighbours of a college student": (2000, lambda y: home([family(), [neighbour()]], y)),
    "foster youth with an own child": (2000, lambda y: home([family(), youth_family()], y)),
    "guest or roommate": (2000, lambda y: home([family(), [grown(top=60000)]], y)),
    "care costs paid back, own unit": (2000, lambda y: home([older(), [P(R.randrange(20, 59), 100 * R.randrange(60, 420))]], y)),
    "care costs paid back, one unit": (2000, lambda y: home([older() + [P(R.randrange(20, 59), 100 * R.randrange(60, 420))]], y)),
}
def bills(h, i, how):
    """how unit i shares in the bills: not at all, pays the electricity instead of the first unit, or pays a second electricity bill"""
    if h["pays"] and how == "second": h["units"][i]["bills"]["pre_subsidy_electricity_expense"] = R.randrange(60, 900)
    return h
def with_bill(units, y, how=None):
    how = how or R.choice(["second", "instead"]); i = len(units) - 1
    return home(units, y, (i,)) if how == "instead" else bills(home(units, y), i, how)
def pupil(**k): return P(R.choice([18, 18, 18, 19, 19, 20]), R.choice([0, 100 * R.randrange(10, 200), 100 * R.randrange(10, 200)]), **dict(dict(is_in_secondary_school=True, immigration_status=NQ()), **k))
def two(): return R.choice([lambda: [student(), student()], lambda: [student(), student()], lambda: [student(), pupil()], lambda: [pupil(), pupil()]])()
def one(): return [student() if R.random() < .7 else pupil()]
def left_out():
    """a family in which the entries leave somebody out: a foster child, a spouse in a facility, or the waiver pay of a caregiver"""
    w = R.randrange(3)
    if w == 0: return family() + [P(R.randrange(0, 17), is_in_foster_care=True)]
    if w == 1: return [grown()] + [P(R.randrange(24, 59), R.choice([0, 100 * R.randrange(20, 300)]), **{R.choice(["is_incarcerated", "is_in_medicaid_facility", "is_in_residential_care_facility"]): True})] + [P(R.randrange(0, 18)) for _ in range(R.choice([0, 0, 1, 2]))]
    w = 100 * R.randrange(60, 380); return older() + [P(R.randrange(20, 59), w, qualified_medicaid_waiver_payments=w)]
def two_one_off():
    a = student() if R.random() < .7 else pupil(); return [a, neighbour()]
KINDS.update({
    "student with a second electricity bill, one other unit": (2000, lambda y: with_bill([family(), one()], y, "second")),
    "two students in one unit, one other unit": (2000, lambda y: R.choice([lambda: home([family(), two()], y), lambda: with_bill([family(), two()], y)])()),
    "student with a bill or two students, two other units": (2000, lambda y: R.choice([lambda: with_bill([family(), [grown()], one()], y), lambda: home([family(), [grown()], two()], y), lambda: with_bill([family(), [grown()], two()], y)])()),
    "student and somebody left out, one other unit": (2000, lambda y: R.choice([lambda: home([left_out(), one()], y), lambda: with_bill([left_out(), one()], y)])()),
    "neighbours with a bill or in a shared unit": (2000, lambda y: R.choice([lambda: with_bill([family(), [neighbour()]], y), lambda: home([family(), two_one_off()], y), lambda: with_bill([family(), two_one_off()], y)])()),
})
def each(units, y):
    """every SPM unit has bills of its own"""
    fuel = R.choices(list(BILL), [45, 20, 20, 5, 10])[0]; dw = R.choices(["SINGLE_FAMILY", "MOBILE_HOME", "MULTI_UNIT"], [65, 10, 25])[0]; us = []
    for u in units:
        s = dict(heating_type=fuel, in_eap_dwelling_type=dw); s["pre_subsidy_electricity_expense"] = R.randrange(200, 1800); s[BILL[fuel]] = R.randrange(200, 1800); us.append(dict(people=u, bills=s))
    return dict(year=y, units=us, pays=True)
def add_guest(h, g): return dict(h, units=h["units"] + [dict(people=g, bills=dict(heating_type=h["units"][0]["bills"]["heating_type"], in_eap_dwelling_type=h["units"][0]["bills"]["in_eap_dwelling_type"]))])
def some(): return R.choices([family(28000), [grown(top=24000)], older()], [30, 30, 40])[0]
def guest_pair(y):
    h = each([some() for _ in range(R.choice([1, 2, 2, 3, 3]))], y); return [h, add_guest(h, [grown(top=60000)] if R.random() < .7 else older())]
def care_pair(y):
    """a caregiver whose reimbursement is left out (first home) or entered as wages (second home)"""
    us = [some() for _ in range(R.choice([0, 1, 1, 2]))] + [older()]; h = each(us, y); c = P(R.randrange(20, 59)); w = dict(c, employment_income=100 * R.randrange(30, 420))
    if R.random() < .7: return [add_guest(h, [c]), add_guest(h, [w])]
    put = lambda p: dict(h, units=h["units"][:-1] + [dict(h["units"][-1], people=h["units"][-1]["people"] + [p])]); return [put(c), put(w)]
PAIRS = {"guest": (3000, guest_pair), "care costs": (3000, care_pair)}
def fixed():
    """Homes of the list, gas heat in a single-family home, program year 2027."""
    gas = dict(heating_type="NATURAL_GAS", gas_expense=800, pre_subsidy_electricity_expense=600); no = dict(heating_type="NATURAL_GAS"); prop = dict(heating_type="PROPANE", bottled_gas_expense=800, pre_subsidy_electricity_expense=600)
    S = dict(is_full_time_college_student=True, immigration_status="UNDOCUMENTED"); F = dict(is_in_foster_care=True)
    H = [("host 39 with $32,000, college student 20 with $6,000", [([P(39, 32000)], gas), ([P(20, 6000, **S)], no)]), ("the same, roommate not in college", [([P(39, 32000)], gas), ([P(20, 6000, immigration_status="UNDOCUMENTED")], no)]),
         ("host with $16,000, college student with $9,000", [([P(39, 16000)], gas), ([P(20, 9000, **S)], no)]),
         ("adult $36,000, foster youth 19 with a baby", [([P(45, 36000)], gas), ([P(19, **F), P(1)], no)]), ("adult $20,000, foster youth 19 with $26,000 and child 7", [([P(45, 20000)], gas), ([P(19, 26000, **F), P(7)], no)]),
         ("resident $34,600, guest $17,900", [([P(39, 34600)], gas), ([P(30, 17900)], no)]), ("parent $9,000 with child 4, propane, guest $60,000", [([P(30, 9000), P(4)], prop), ([P(35, 60000)], no)]),
         ("disabled 43 with $5,900 and $8,000, carer 28 with $21,500 entered as wages", [([P(43, 5900, social_security_disability=8000)], gas), ([P(28, 21500)], no)]),
         ("retiree 80 with $9,000 and relative with $50,000 entered as wages, one unit, propane", [([P(80, 0, social_security_retirement=9000), P(45, 50000)], prop)]),
         ("adult with two foster youths, one without a child", [([P(45, 36000)], gas), ([P(19, **F)], no), ([P(20, **F), P(0)], no)]),
         ("parent $22,600, child 4, student 18 with $23,000 in secondary school, one unit, propane", [([P(35, 22600), P(4), P(18, 23000, is_in_secondary_school=True, immigration_status="UNDOCUMENTED")], prop)]),
         ("the same without the student", [([P(35, 22600), P(4)], prop)]),
         ("retiree 60 with $17,000, foster youth 19 with $29,000, one unit, propane", [([P(60, 0, social_security_retirement=17000), P(19, 29000, **F)], prop)]), ("the same without the youth", [([P(60, 0, social_security_retirement=17000)], prop)]),
         ("parent $36,000 and foster youth 19 in one unit, roommate without income", [([P(40, 36000), P(19, **F)], gas), ([P(30)], no)]), ("the same without the youth", [([P(40, 36000)], gas), ([P(30)], no)])]
    el = dict(no, pre_subsidy_electricity_expense=300); Q = dict(is_in_secondary_school=True, immigration_status="UNDOCUMENTED"); half = dict(heating_type="NATURAL_GAS", gas_expense=400, pre_subsidy_electricity_expense=300); N = {}
    H += [("LIST host $32,000, college student $6,000 with $300 electricity", [([P(39, 32000)], gas), ([P(20, 6000, **S)], el)]), ("LIST the same, in secondary school", [([P(39, 32000)], gas), ([P(20, 6000, **Q)], el)]),
          ("LIST two college students in one unit, $6,000, no bill", [([P(39, 32000)], gas), ([P(20, 6000, **S), P(20, **S)], no)]), ("LIST the same home with a citizen student with the bill", [([P(39, 32000)], gas), ([P(20, 6000, is_full_time_college_student=True)], el)]),
          ("the same home with a nonqualified person who is no student", [([P(39, 32000)], gas), ([P(20, 6000, immigration_status="UNDOCUMENTED")], el)]),
          ("host $34,600 with a citizen student with $17,900", [([P(39, 34600)], gas), ([P(20, 17900, is_full_time_college_student=True)], el)]),
          ("host $32,000 pays gas, college student pays electricity", [([P(39, 32000)], dict(no, gas_expense=800)), ([P(20, 6000, **S)], dict(no, pre_subsidy_electricity_expense=600))]),
          ("parent $22,600, child 4, propane, two students with $23,000 together", [([P(35, 22600), P(4)], prop), ([P(20, 13000, **S), P(21, 10000, **S)], dict(heating_type="PROPANE"))]),
          ("parent $22,600, child 4, propane, student with $23,000 and a second bill", [([P(35, 22600), P(4)], prop), ([P(20, 23000, **S)], dict(heating_type="PROPANE", pre_subsidy_electricity_expense=300))]),
          ("GUEST resident $34,600 alone", [([P(39, 34600)], gas)]), ("GUEST resident $36,800 alone", [([P(39, 36800)], gas)]), ("GUEST resident $36,800, guest $1,700", [([P(39, 36800)], gas), ([P(30, 1700)], no)]),
          ("GUEST three residents 65, 67, 70, no guest", [([P(65)], gas), ([P(67)], half), ([P(70)], half)]), ("GUEST the same with a guest of 30 with $10,000", [([P(65)], gas), ([P(67)], half), ([P(70)], half), ([P(30, 10000)], no)]),
          ("seasonal: host $12,000, roommate $36,000", [([P(40, 12000)], gas), ([P(33, 36000)], no)]),
          ("host $22,000, spouse 58 in a nursing home with $14,000, college student $6,000", [([P(45, 22000), P(58, 14000, is_in_medicaid_facility=True)], gas), ([P(20, 6000, **S)], no)]),
          ("host $24,300, foster child 2, college student $6,000", [([P(40, 24300), P(2, is_in_foster_care=True)], gas), ([P(20, 6000, **S)], no)])]
    return [(n, dict(year=2027, pays=True, units=[dict(people=p, bills=b) for p, b in u])) for n, u in H] + [("2020: $17,008.96, $6,499.06 and $367.98, child 10", dict(year=2020, pays=True, units=[dict(people=[P(35, 17008.96), P(35, 6499.06), P(35, 367.98), P(10)], bills=gas)]))]
def case(name, year, homes):
    """Homes of one year as one input. Tax units: one for each adult; children go with the adult before them."""
    pe, tu, su, hh = {}, {}, {}, {}; i = j = t = 0
    for k, h in enumerate(homes, 1):
        every = []
        for u in h["units"]:
            ids = []; j += 1
            for p in u["people"]:
                i += 1; ids.append(f"p{i}"); pe[f"p{i}"] = p
                if p["age"] >= 18 or len(ids) == 1: t += 1; tu[f"t{t}"] = dict(members=[f"p{i}"])
                else: tu[f"t{t}"]["members"].append(f"p{i}"); pe[f"p{i}"] = dict(p, is_tax_unit_dependent=True)
            su[f"s{j}"] = dict(members=ids, **u["bills"]); every += ids
        hh[f"h{k}"] = dict(members=every, state_code="IN", tenant_pays_utilities=h["pays"])
    return dict(name=name, period=year, input=dict(people=pe, tax_units=tu, spm_units=su, households=hh))
def cases():
    out = [case("row " + n, h["year"], [h]) for n, h in fixed()]
    for nm, (n, make) in KINDS.items():
        for y in (2026, 2027):
            hs = [make(y) for _ in range(n // 2)]
            for b in range(0, len(hs), 200): out.append(case(f"draw {nm} | {y} {b // 200 + 1}", y, hs[b:b + 200]))
    for nm, (n, make) in PAIRS.items():
        for y in (2026, 2027):
            hs = [x for _ in range(n // 2) for x in make(y)]
            for b in range(0, len(hs), 200): out.append(case(f"pair {nm} | {y} {b // 200 + 1}", y, hs[b:b + 200]))
    return out
