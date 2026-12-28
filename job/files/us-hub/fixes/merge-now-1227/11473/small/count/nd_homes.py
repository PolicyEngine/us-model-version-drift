"""Made-up North Dakota homes and the rules worked out by hand. Nothing here reads the model.

TANF for a month (manual 400-19-110-15 and -20, 400-19-105-25, N.D.A.C. 75-02-01.2-42, -43 and -53):
  wages less 27% (at least $180); of the rest 50% counts in months 1 to 6, 65% in 7 to 9, 75% in 10 to 12; other income counts in full.
  No grant if that is not below the standard of need. Otherwise the standard less what is left of that income after the cost of care that a job makes necessary.
  Whole dollars, rounded down; under $10 nothing is paid. The cost of care comes off only if CCAP pays no part of it (400-19-55-30-10).
Aid starts in January of each year. CCAP pays the whole bill for these homes: the bills are below the state's rates and the incomes below the limit for a co-payment.
SNAP for a month: the maximum for the size less 30% of (80% of wages + TANF - standard deduction - the cost of care that the family pays). No rent, no heating bill.
"""
import math
import random as R

FLAG = "nd_tanf_ccap_pays_for_care"
# caretakers, children: standard of need from October 2024 and from October 2025 (manual 400-19-110-05)
NEED = {(1, 1): (704, 739), (1, 2): (916, 962), (1, 3): (1119, 1175), (2, 1): (916, 962), (2, 2): (1119, 1175), (2, 3): (1327, 1393)}
# USDA, fiscal years 2025, 2026 and 2027: maximum for the size, standard deduction for the size
SNAP_MAX = {2: (536, 546, 562), 3: (768, 785, 808), 4: (975, 994, 1023)}
SNAP_STANDARD = {2: (204, 209, 217), 3: (204, 209, 217), 4: (217, 223, 229)}


def tanf(year, m, caretakers, kids, wages, other, care):
    need = NEED[caretakers, kids][(year, m) >= (2025, 10)]
    rest = max(wages - max(0.27 * wages, 180), 0) if wages > 0 else 0
    income = rest * (0.5 if m <= 6 else 0.65 if m <= 9 else 0.75) + other
    if round(income, 4) >= need:
        return 0
    grant = math.floor(round(need - max(income - care, 0), 4))
    return grant if grant >= 10 else 0


def law(h):
    """Yearly TANF, CCAP and SNAP by the rules, with the family's answers; a month without an answer is read as the model reads it."""
    year, cash, aid, food = h["year"], 0, 0, 0
    kids = len(h["kids"])
    for m in range(1, 13):
        answer = h["answer"].get(m)
        award = h["bill"] if h["bill"] and h["wages"] > 0 else 0  # what CCAP would pay
        pays = answer == "PAYS" or (answer is None and award > 0)
        care = 0 if pays else h["care"].get(m, 0)
        paid = award if pays else 0
        grant = tanf(year, m, h["caretakers"], kids, h["wages"], h["other"], care)
        cash, aid = cash + grant, aid + paid
        i = 0 if (year, m) < (2025, 10) else 1 if (year, m) < (2026, 10) else 2
        size = kids + h["caretakers"]
        net = max(0.8 * h["wages"] + h["other"] + grant - SNAP_STANDARD[size][i] - (h["bill"] - paid), 0)
        food += max(SNAP_MAX[size][i] - 0.3 * net, 0)
    return {"tanf": cash, "ccap": aid, "snap": round(food, 2)}


def home(kind, year, caretakers=1, kids=(8,), wages=0, bill=0, care=None, answer=None, other=0, age=30, more=None, unit=None, note=""):
    h = dict(kind=kind, year=year, caretakers=caretakers, kids=list(kids), wages=wages, bill=bill, care=care or {}, answer=answer or {}, other=other, age=age, more=more or {}, unit=unit or {}, note=note)
    h["law"] = law(h)
    return h


ALL = range(1, 13)
every = lambda value, months=ALL: {m: value for m in months}
KINDS = [("no care cost", 30), ("care, CCAP modeled, no answer", 14), ("care, CCAP modeled, answer: pays nothing", 20), ("care, CCAP modeled, answer: pays", 8), ("own share, bill not entered, answer: pays", 7),
         ("care, bill not entered, no answer", 8), ("care, bill not entered, answer: pays nothing", 7), ("bill, no cost claimed for TANF, answer: pays nothing", 6)]


def drawn(year):
    kind = R.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0]
    shape = R.choices(["parent", "couple", "grandparent"], [80, 12, 8])[0]
    kids = [R.randint(4, 12) for _ in range(1 if shape == "grandparent" else R.choices([1, 2, 3], [50, 35, 15])[0])]
    if shape == "couple":
        kids = kids[:2]
    wages = R.choice([0, 0, 0, *range(200, 1701, 50)]) if kind == "no care cost" else R.randrange(200, 1701, 25)
    cost = min(sum(R.randrange(40, 201, 10) for _ in kids), 400)
    months = R.choices([list(ALL), list(range(4, 13)), [R.randint(1, 12)]], [60, 25, 15])[0]
    say = "PAYS_NOTHING" if "pays nothing" in kind else "PAYS" if "answer: pays" in kind else None
    return home(kind, year, 2 if shape == "couple" else 1, kids, wages, bill=0 if "not entered" in kind or kind == "no care cost" else cost, care={} if kind == "no care cost" or "no cost claimed" in kind else every(cost),
                answer=every(say, months) if say else {}, age={"parent": R.randint(20, 45), "couple": R.randint(25, 45), "grandparent": R.randint(52, 59)}[shape], note=shape)


def named():
    out = []
    add = lambda *a, **k: out.append(home("named", 2026, *a, **k))
    no, yes, spring = every("PAYS_NOTHING"), every("PAYS"), range(4, 13)
    base = dict(wages=1000, bill=120, care=every(120))
    add(note="1. parent, child 8, $1,000, $120 of care, no answer", **base)
    add(note="2. the same, CCAP pays nothing", answer=no, **base)
    add(note="3. the same, CCAP pays nothing from April", answer=every("PAYS_NOTHING", spring), **base)
    add(note="4. the same, CCAP pays nothing in April only", answer={4: "PAYS_NOTHING"}, **base)
    add(note="5. the same, CCAP pays", answer=yes, **base)
    add(note="6. parent, child 8, $1,000, $415 of care, CCAP pays nothing", wages=1000, bill=415, care=every(415), answer=no)
    add(note="7. parent, children 8 and 4, $1,000, $300 of care, CCAP pays nothing", kids=(8, 4), wages=1000, bill=300, care=every(300), answer=no)
    add(note="8. couple, father disabled, child 8, $1,000, $120, CCAP pays nothing", caretakers=2, answer=no, **base)
    add(note="9. grandmother 58, child 6, $1,025, $120, CCAP pays nothing", kids=(6,), age=58, wages=1025, bill=120, care=every(120), answer=no)
    add(note="10. parent, child 6, $1,200, own share $250, bill not entered, CCAP pays", kids=(6,), age=40, wages=1200, care=every(250), answer=yes)
    add(note="11. parent 32, child 7, $1,000, bill $150, care $150 from April, CCAP pays nothing all year", kids=(7,), age=32, wages=1000, bill=150, care=every(150, spring), answer=no)
    add(note="12. the same, CCAP pays nothing from April", kids=(7,), age=32, wages=1000, bill=150, care=every(150, spring), answer=every("PAYS_NOTHING", spring))
    add(note="13. the same, no answer", kids=(7,), age=32, wages=1000, bill=150, care=every(150, spring))
    add(note="14. parent, children 4, 5 and 8, $1,500, $300 from April, CCAP pays nothing all year", kids=(4, 5, 8), wages=1500, bill=300, care=every(300, spring), answer=no)
    five = dict(kids=(5,), age=31, wages=1000, bill=120, care=every(120, spring))
    add(note="15. parent 31, child 5, $120 from April, nothing about CCAP (law: CCAP pays)", **five)
    zero = home("named", 2026, answer=no, **five)["law"]
    for n, name, value in ((16, "nd_ccap", {"2026": 0}), (17, "nd_ccap", {f"2026-{m:02}": 0 for m in ALL}), (18, "nd_child_care_subsidies", {"2026": 0}), (19, "child_care_subsidies", {"2026": 0}), (20, "nd_child_care_subsidies", {"2026-04": 0})):
        add(note=f"{n}. home 15 with {name} entered as 0, {'by month' if len(value) == 12 else 'for April' if '2026-04' in value else 'for the year'}", unit={name: value}, **five)
        out[-1]["law"] = zero
    add(note="21. home 15 with child_care_subsidies 0 for the year and CCAP pays nothing", unit={"child_care_subsidies": {"2026": 0}}, answer=no, **five)
    add(note="22. home 15 with nd_child_care_subsidies 0 for the year and CCAP pays nothing", unit={"nd_child_care_subsidies": {"2026": 0}}, answer=no, **five)
    # limits: the grant of $10 and the income test, with and without the cost of care
    for n, care in ((23, 4.99), (24, 5), (25, 5.01)):
        add(note=f"{n}. $1,000, other income $369, care ${care} in April to June, CCAP pays nothing", wages=1000, other=369, care=every(care, (4, 5, 6)), answer=no)
    for n, other in ((26, 373.99), (27, 374), (28, 374.01)):
        add(note=f"{n}. $1,000, other income ${other}, care $120 in April to June, CCAP pays nothing", wages=1000, other=other, care=every(120, (4, 5, 6)), answer=no)
    add(note="29. home 2 with $0.01 of care", wages=1000, bill=0, care=every(0.01), answer=no)
    # certified, grant under $10 (parent 30, child 4, $23,970 of wages, $18,000 of interest, which TANF leaves out)
    cert = dict(kids=(4,), age=30, wages=1997.5, more={"parent": {"taxable_interest_income": {"2026": 18000}, "medicaid_enrolled": {"2026": False}}, "kid0": {"medicaid_enrolled": {"2026": False}}})
    half = {f"2026-{m:02}": m <= 6 for m in ALL}
    keep = {"takes_up_snap_if_eligible": {"2026": False}}
    add(note="30. grant under $10, nothing entered", unit=keep, **cert)
    add(note="31. grant under $10, is_tanf_enrolled January to June", unit={**keep, "is_tanf_enrolled": half}, **cert)
    add(note="32. grant under $10, nd_tanf_certified_eligible January to June", unit={**keep, "nd_tanf_certified_eligible": half}, **cert)
    return out


def neighbour(h):
    """Another household with the other answer: it must not change a result."""
    say = {4: "PAYS"} if "PAYS_NOTHING" in h["answer"].values() else every("PAYS_NOTHING")
    return home("neighbour", h["year"], 1, (9,), 900, 130, every(130) if h["care"] else {}, say)


def all_homes():
    R.seed(1147320261228)
    homes = [drawn(year) for year in (2026, 2025) for _ in range(600 if year == 2026 else 300)] + named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes
