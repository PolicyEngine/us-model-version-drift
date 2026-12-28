"""Made-up California homes for 2025 and 2026 and the lawful California income tax of each, by hand from the forms. Imports no model code.

Schedules X, Y and Z, the standard deduction, the exemption credits and their income limits, the renter's credit and its limit: FTB's 2025 forms and 2026 tax rate schedules.
2026 amounts that FTB doesn't print yet (minimum tax, earned income credit, young child credit) are 2025's times 1.034 in whole dollars; the income limit of the earned income credit stays at $32,901, as in the model."""
import math, random

RATES = [0.01, 0.02, 0.04, 0.06, 0.08, 0.093, 0.103, 0.113, 0.123]
X = {2025: [0, 11079, 26264, 41452, 57542, 72724, 371479, 445771, 742953], 2026: [0, 11456, 27157, 42861, 59498, 75197, 384109, 460927, 768213]}
Z = {2025: [0, 22173, 52530, 67716, 83805, 98990, 505208, 606251, 1010417], 2026: [0, 22927, 54316, 70018, 86654, 102356, 522385, 626864, 1044771]}
START = {y: {"X": X[y], "Z": Z[y], "Y": [2 * a for a in X[y]]} for y in X}
SCHEDULE = {"SINGLE": "X", "SEPARATE": "X", "HEAD_OF_HOUSEHOLD": "Z", "JOINT": "Y"}
up = lambda a: {2025: a, 2026: math.floor(a * 1.034 + 0.5)}
STANDARD = {2025: 5706, 2026: 5900}
PERSONAL, DEPENDENT = {2025: 153, 2026: 158}, {2025: 475, 2026: 491}
LIMIT = {"SINGLE": up(252203), "SEPARATE": up(252203), "HEAD_OF_HOUSEHOLD": up(378310), "JOINT": up(504411)}
STEP = {"SINGLE": 2500, "SEPARATE": 1250, "HEAD_OF_HOUSEHOLD": 2500, "JOINT": 2500}
AMT_EXEMPT = {"SINGLE": up(92749), "SEPARATE": up(61830), "HEAD_OF_HOUSEHOLD": up(92749), "JOINT": up(123667)}
AMT_LOW = {"SINGLE": up(347808), "SEPARATE": up(231868), "HEAD_OF_HOUSEHOLD": up(347808), "JOINT": up(463745)}
AMT_SEPARATE_TOP = up(479188)
RENTER_CAP = {2025: 53994, 2026: 55830}
EITC_TOP = {0: up(4661), 1: up(6998), 2: up(9823), 3: up(9823)}
EITC_RATE = {0: 0.0765, 1: 0.34, 2: 0.40, 3: 0.45}
EITC_LAST = {2025: (251, 635), 2026: (260, 656)}   # the credit at which the second phase-out starts, without and with a child
EITC_END = 32901
YCTC, YCTC_START, YCTC_CUT = up(1189), up(27425), 0.2171


def regular(status, x, y):
    starts = START[y][SCHEDULE[status]]
    return sum(r * max(0, min(x, hi) - lo) for r, lo, hi in zip(RATES, starts, starts[1:] + [1e12]))


def caleitc(wages, children, y):
    n = min(children, 3); top, rate = EITC_TOP[n][y], EITC_RATE[n] * 0.85; last = EITC_LAST[y][n > 0]
    turn = top + (top * rate - last) / rate
    if wages >= EITC_END: return 0
    if wages <= top: return wages * rate
    if wages <= turn: return top * rate - (wages - top) * rate
    return last * (EITC_END - wages) / (EITC_END - turn)


def law(status, y, wages, children=(), aged=0, tax_on_home=0, rent=0, method=None, adjustment=0, apart=True, renter=None):
    """status: the California status. method: "I" or "S" if the partner's method binds, else the larger deduction. children: ages."""
    agi = wages + adjustment; two = status == "JOINT"
    over = max(0, agi - LIMIT[status][y])
    cut = min(0.8 * tax_on_home, 0.06 * over)
    itemized = tax_on_home - cut; standard = STANDARD[y] * (2 if status in ("JOINT", "HEAD_OF_HOUSEHOLD") else 1)
    itemizes = method == "I" or method is None and itemized > standard
    taxable = max(0, agi - (itemized if itemizes else standard)); tax = regular(status, taxable, y)
    signed = agi - (itemized if itemizes else standard)
    amti = signed + (tax_on_home - cut if itemizes else standard)   # lines 1 to 5 add the deduction back, line 18 takes the limit's part off
    if status == "SEPARATE" and amti > AMT_SEPARATE_TOP[y]: amti += min(0.25 * (amti - AMT_SEPARATE_TOP[y]), AMT_EXEMPT[status][y])
    exempt = max(0, AMT_EXEMPT[status][y] - 0.25 * max(0, amti - AMT_LOW[status][y]))
    minimum = max(0, 0.07 * max(0, amti - exempt) - tax)
    steps = math.ceil(over / STEP[status])
    credits = ((2 if two else 1) + aged) * max(0, PERSONAL[y] - 6 * steps) + len(children) * max(0, DEPENDENT[y] - 6 * steps)
    if rent and agi <= RENTER_CAP[y] * (2 if status in ("JOINT", "HEAD_OF_HOUSEHOLD") else 1):
        credits += renter if renter is not None else 120 if status in ("JOINT", "HEAD_OF_HOUSEHOLD") else 60
    allowed = status != "SEPARATE" or bool(children) and apart
    earned = caleitc(wages, len(children), y) if allowed else 0
    young = 0
    if allowed and any(a < 6 for a in children) and (earned > 0 or wages <= 0): young = max(0, YCTC[y] - YCTC_CUT * max(0, wages - YCTC_START[y]))
    return max(0, tax - credits) + minimum - earned - young


def home(kind, y, federal, people, lawful, tu=None, new=None, read="ca_income_tax", name=""):
    return dict(kind=kind, year=y, federal=federal, people=people, law=lawful, tu=tu or {}, new=new or {}, read=read, name=name)


def draw(seed=20261228):
    r = random.Random(seed); out = []
    def wages(high=False):
        if high: return r.randrange(250000, 1000001, 100)
        u = r.random()
        return 0 if u < 0.08 else r.randrange(1000, 35000, 50) if u < 0.35 else r.randrange(35000, 100000, 100) if u < 0.75 else r.randrange(100000, 250000, 100)
    def children(n): return sorted(r.randrange(0, 18) for _ in range(n))
    for y in (2025, 2026):
        for i in range(450):
            high, separate = 315 <= i < 360, i >= 360
            rent = r.random() < 0.5; home_tax = 0 if rent else r.randrange(0, 40001 if high else 20001, 250); rent = 12000 if rent else 0
            if not separate:
                what = r.choice("SSSJJJHHH" if not high else "SJJH")
                kids = children(0 if what == "S" else r.choice((0, 1, 2, 3)) if what == "J" else r.choice((1, 2, 3)))
                adult = max(kids, default=0) + r.randrange(20, 35) if kids else r.randrange(22, 80)
                w = wages(high); w2 = 0
                if what == "J" and not high and r.random() < 0.6: w2 = wages() // 2
                status = {"S": "SINGLE", "J": "JOINT", "H": "HEAD_OF_HOUSEHOLD"}[what]
                people = [dict(age=adult, employment_income=w, rent=rent, real_estate_taxes=home_tax)]
                if what == "J": people.append(dict(age=adult, employment_income=w2, spouse=True))
                people += [dict(age=a, child=True) for a in kids]
                aged = (adult >= 65) * (2 if what == "J" else 1)
                out.append(home("ordinary" if not high else "higher income", y, status, people, law(status, y, w + w2, kids, aged, home_tax, rent)))
                continue
            what = r.choice("SSSSSSSSSSHHHHHM"); federal = {"S": "SINGLE", "H": "HEAD_OF_HOUSEHOLD", "M": "SEPARATE"}[what]
            kids = children(r.choice((1, 1, 2)) if what == "H" else 0)
            adult = max(kids, default=0) + r.randrange(20, 35) if kids else r.randrange(22, 65)
            w = wages(r.random() < 0.15)
            truth, known = r.choice("IS"), r.random() < 0.67
            apart = r.random() < 0.5; said = r.random() < 0.67
            half = 60 if r.random() < 0.7 else 120
            adjustment = r.choice((1500, -1500)) if w > 60000 and r.random() < 0.2 else 0
            tu = {"filing_status": "SEPARATE"} if what == "M" else {}
            if said: tu["eitc_spouses_lived_apart_last_six_months"] = apart
            new = {"ca_separate_return": {"I": "PARTNER_ITEMIZES", "S": "PARTNER_TAKES_STANDARD"}[truth] if known else "PARTNER_METHOD_UNKNOWN"}
            if adjustment: new["ca_federal_agi_adjustment"] = adjustment
            people = [dict(age=adult, employment_income=w, rent=rent, real_estate_taxes=home_tax)] + [dict(age=a, child=True) for a in kids]
            out.append(home("separate, " + ("method known" if known else "method unknown"), y, federal, people,
                            law("SEPARATE", y, w, kids, 0, home_tax, rent, truth, adjustment, apart, half if rent else None), tu, new,
                            name=f"{'apart' if apart else 'together'}{'' if said else ', not entered'}; partner {truth}{'' if known else ', not entered'}; renter's half {half if rent else '-'}"))
    return out


def fixed():
    I, S, U = ({"ca_separate_return": x} for x in ("PARTNER_ITEMIZES", "PARTNER_TAKES_STANDARD", "PARTNER_METHOD_UNKNOWN")); out = []
    def add(name, lawful, wages, status="SINGLE", kids=(), new=None, tu=None, y=2025, read="ca_income_tax", spouse=False, **facts):
        people = [dict(age=40, employment_income=wages, **facts)] + ([dict(age=40, employment_income=0, spouse=True)] if spouse else []) + [dict(age=a, child=True) for a in kids]
        out.append(home("fixed", y, status, people, lawful, tu, new, read, name))
    HOH, apart = "HEAD_OF_HOUSEHOLD", {"eitc_spouses_lived_apart_last_six_months": True}
    add("single 60,000", 1639.53, 60000); add("the same, separate, unknown", 1639.53, 60000, new=U)
    add("head of household, child 8, 120,000", 3881.06, 120000, HOH, (8,)); add("the same, separate", 6439.98, 120000, HOH, (8,), U)
    add("couple, children 8 and 10, 150,000", 4599.14, 150000, "JOINT", (8, 10), spouse=True); add("the same, partner itemizes entered", 4599.14, 150000, "JOINT", (8, 10), I, spouse=True)
    add("head of household, child 8, 60,000", 122.03, 60000, HOH, (8,)); add("the same with rent", 2.03, 60000, HOH, (8,), rent=12000); add("the same, separate, rent", 1164.53, 60000, HOH, (8,), U, rent=12000)
    for n, v, l in (("blank", None, 4124.98), ("partner itemizes", I, 4376.64), ("partner standard", S, 4124.98)): add(f"single 90,000, property tax 3,000, {n}", l, 90000, new=v, real_estate_taxes=3000)
    for n, v, l in (("blank", None, 2031.05), ("partner standard", S, 3194.98), ("unknown", U, 2031.05)): add(f"single 80,000, property tax 20,000, {n}", l, 80000, new=v, real_estate_taxes=20000)
    for n, v, l in (("blank", None, 15272.35), ("partner itemizes", I, 17864.21)): add(f"single 300,000, property tax 100,000, {n}", l, 300000, new=v, real_estate_taxes=100000)
    for n, v, l in (("blank", None, 29858.43), ("partner itemizes", I, 34051.71)): add(f"single 485,000, property tax 200,000, {n}", l, 485000, new=v, real_estate_taxes=200000)
    add("parent 15,000, child 3, blank", -1727.67, 15000, HOH, (3,)); add("the same, separate, together, no answer", 0, 15000, HOH, (3,), U); add("the same, separate, apart, entered", -1727.67, 15000, HOH, (3,), U, apart); add("the same, separate, apart, no answer", -1727.67, 15000, HOH, (3,), U)
    for n, v, l in (("blank", None, 4124.98), ("partner itemizes", I, 4376.64)): add(f"federal separate 90,000, property tax 3,000, {n}", l, 90000, "SEPARATE", new=v, tu={"filing_status": "SEPARATE"}, real_estate_taxes=3000)
    add("head of household without a child, 100,000, investment_expenses 50,000", 2631.29, 100000, HOH, tu={"filing_status": HOH}, investment_expenses=50000)
    for n, v, l in (("blank", None, 23456.34), ("unknown", U, 23489.34), ("partner standard", S, 23807.98)): add(f"single 300,000, charity 12,000, {n}", l, 300000, new=v, tu={"ca_charitable_deduction": 12000})
    for w, l in ((53993, 120), (53994, 120), (53994.01, 0), (53995, 0)): add(f"renter's credit, separate head of household, {w}", l, w, HOH, (8,), U, read="ca_renter_credit", rent=12000)
    for w, a, b in ((252203, 153, 153), (252204, 147, 147), (254000, 147, 141)): add(f"exemption credit 2025, single, {w}", a, w, read="ca_exemptions"); add(f"exemption credit 2025, separate, {w}", b, w, new=U, read="ca_exemptions")
    for w, a, b in ((260777, 158, 158), (260778, 158, 158), (260779, 152, 152), (262028, 152, 152), (262029, 152, 146), (263278, 152, 146), (263279, 146, 140)): add(f"exemption credit 2026, single, {w}", a, w, y=2026, read="ca_exemptions"); add(f"exemption credit 2026, separate, {w}", b, w, new=U, y=2026, read="ca_exemptions")
    for w, l in ((231868, 61830), (231869, 61829.75)): add(f"minimum tax exemption 2025, separate, {w}", l, w, new=S, read="ca_amt_exemption")
    add("young child credit, own loss 36,000 with an adjustment of 1,500", 0, 0, HOH, (3,), {**U, "ca_federal_agi_adjustment": 1500}, apart, read="ca_yctc", short_term_capital_gains=-36000)
    add("young child credit, own loss 35,640", 1189, 0, HOH, (3,), U, apart, read="ca_yctc", short_term_capital_gains=-35640)
    out.append(home("fixed", 2025, "SINGLE", [dict(age=16, employment_income=0, taxable_interest_income=100000, investment_interest_expense=1000, claimed_as_dependent_on_another_return=True)], 6317.50, name="child of 16 with 100,000 of interest and 1,000 of investment interest"))
    out.append(home("fixed", 2025, "SINGLE", [dict(age=16, employment_income=0, taxable_interest_income=100000, claimed_as_dependent_on_another_return=True)], 6317.50, name="the same without investment interest"))
    return out


if __name__ == "__main__":
    f = lambda *a, **k: round(law(*a, **k), 2)
    checks = [(f("SINGLE", 2025, 60000), 1639.53), (f("HEAD_OF_HOUSEHOLD", 2025, 120000, (8,)), 3881.06), (f("SEPARATE", 2025, 120000, (8,)), 6439.98), (f("JOINT", 2025, 150000, (8, 10)), 4599.14),
              (f("SEPARATE", 2025, 300000, tax_on_home=100000, method="I"), 17864.21), (f("SINGLE", 2025, 300000, tax_on_home=100000), 15272.35), (f("SEPARATE", 2025, 485000, tax_on_home=200000, method="I"), 34051.71),
              (f("SINGLE", 2025, 485000, tax_on_home=200000), 29858.43), (f("HEAD_OF_HOUSEHOLD", 2025, 15000, (3,)), -1727.67), (f("SEPARATE", 2025, 90000, tax_on_home=3000, method="I"), 4376.64), (f("SEPARATE", 2025, 80000, tax_on_home=20000, method="S"), 3194.98)]
    for a, b in checks: print("ok " if abs(a - b) < 0.011 else "DIFFERS", a, b)
    d = draw(); print(len(d), "drawn", len(fixed()), "fixed")
    from collections import Counter
    print(Counter((h["kind"], h["year"]) for h in d))
