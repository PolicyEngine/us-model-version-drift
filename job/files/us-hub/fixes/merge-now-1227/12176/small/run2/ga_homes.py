"""Made-up homes in Alameda County for policyengine-us#12176, ordinary ones first, and the county's rule by hand. Nothing here imports the model."""
import random

YEARS = (2016, 2018, 2019, 2025, 2026)
FBR = {2016: 733.00, 2018: 750.00, 2019: 771.00, 2025: 967.00, 2026: 994.00}          # SSI for one person
TOTAL = {2016: 889.40, 2018: 910.72, 2019: 931.72, 2025: 1206.94, 2026: 1233.94}      # with California's supplement, 65 or older, own home
PLAIN = ("employment_income_before_lsr", "unemployment_compensation", "veterans_benefits", "taxable_private_pension_income", "taxable_public_pension_income", "military_retirement_pay", "taxable_ira_distributions", "taxable_401k_distributions", "rental_income", "taxable_interest_income", "qualified_dividend_income")


def adult(age, unit=0, role="HEAD", spouse=None, **more):
    return dict(age=age, unit=unit, role=role, spouse=spouse, income={}, property=0, aid=None, **more)


def fill(r, p, small=False, none=0.35):
    """Income of an adult under 65, whole dollars a year."""
    if r.random() < none:
        return p
    amount = lambda: 12 * r.choice([r.uniform(10, 330), r.uniform(10, 330), r.uniform(330, 900), r.uniform(900, 3000)])
    if small:
        amount = lambda: 12 * r.uniform(10, 240)
    got = {}
    kinds = [("employment_income_before_lsr", 30), ("unemployment_compensation", 4), ("veterans_benefits", 4), ("interest", 20), ("rental_income", 5), ("military_retirement_pay", 1)]
    if p["age"] >= 50:
        kinds += [("taxable_ira_distributions", 3), ("taxable_401k_distributions", 3)]
    if p["age"] >= 55:
        kinds += [("taxable_private_pension_income", 8), ("taxable_public_pension_income", 7)]
    if p["age"] >= 62:
        kinds += [("social_security_retirement", 25)]
    for k in dict.fromkeys(r.choices([k for k, _ in kinds], [w for _, w in kinds], k=r.choice([1, 1, 2]))):
        if k == "interest":
            k = r.choice(["taxable_interest_income", "taxable_interest_income", "qualified_dividend_income"])
            x = r.randint(1, 40) if r.random() < 0.85 or small else r.randint(100, 2000)
            if x > 40:
                p["property"] = x * 25      # savings at 4 percent
        else:
            x = round(amount())
            if k == "rental_income" and r.random() < 0.2:
                x = -x
        got[k] = x
    p["income"] = got
    return p


def elder(r, p, year, status):
    low, high = FBR[year], TOTAL[year]
    month = {"ssi": r.uniform(0, 0.6 * low), "supplement": r.uniform(low + 45, high - 10), "neither": r.uniform(high + 120, high + 2000)}[status]
    p["income"] = {r.choice(["taxable_private_pension_income", "taxable_public_pension_income", "social_security_retirement"]): round(12 * month)}
    p["aid"] = status != "neither"
    return p


def draw(r, k, year):
    age = lambda a=20, b=61: r.randint(a, b)
    if k == "one adult":
        return [fill(r, adult(age(20, 64)))]
    if k == "retiree under 65":
        p = adult(age(55, 64)); p["income"] = {r.choice(["taxable_private_pension_income", "taxable_public_pension_income", "taxable_ira_distributions"]): round(12 * r.choice([r.uniform(20, 330), r.uniform(330, 3000)]))}
        return [p]
    if k == "married couple":
        a = age(25, 64)
        return [fill(r, adult(a, spouse=1)), fill(r, adult(max(20, min(64, a + r.randint(-6, 6))), role="SPOUSE", spouse=0))]
    if k == "parent with children":
        return [fill(r, adult(age(24, 50)))] + [dict(adult(r.randint(0, 16), role="DEPENDENT"), child=True) for _ in range(r.randint(1, 3))]
    if k.startswith("couple with one spouse of 65 or older"):
        status = r.choice(["ssi", "ssi", "ssi", "supplement", "neither"])
        return [elder(r, adult(r.randint(66, 80), spouse=1), year, status), fill(r, adult(age(50, 64), role="SPOUSE", spouse=0), small=True)]
    if k == "one adult of 65 or older":
        return [elder(r, adult(r.randint(66, 85)), year, r.choice(["ssi", "supplement", "neither"]))]
    if k == "grown child on their own return with a parent":
        return [fill(r, adult(age(45, 64)), none=0.2), fill(r, adult(age(18, 26), 1), small=True, none=0.7)]
    if k == "grown child on a parent's return":
        return [fill(r, adult(age(42, 62)), none=0.2), adult(age(18, 23), role="DEPENDENT")]
    if k == "grown child with married parents":
        a = age(48, 64)
        return [fill(r, adult(a, spouse=1), none=0.2), fill(r, adult(max(45, a - 3), role="SPOUSE", spouse=0)), fill(r, adult(age(18, 26), 1), small=True, none=0.7)]
    return [fill(r, adult(age(21, 60))), fill(r, adult(age(21, 60), 1))]


MIX = (("one adult", 30), ("retiree under 65", 10), ("married couple", 20), ("parent with children", 10), ("couple with one spouse of 65 or older", 10), ("one adult of 65 or older", 3), ("grown child on their own return with a parent", 6), ("grown child on a parent's return", 3), ("grown child with married parents", 3), ("two adults who aren't related", 5))


def homes(each=400):
    out = []
    for year in YEARS:
        r = random.Random(f"12176 {year}")
        for n in range(each):
            k = r.choices([k for k, _ in MIX], [w for _, w in MIX])[0]
            out.append(dict(id=f"{year}-{n}", year=year, kind=k, people=draw(r, k, year)))
    return out


def one(kind, people, year):
    return dict(id=f"{kind} | {year}", year=year, kind=kind, people=people)


def with_income(p, **income):
    p["income"] = income; return p


def limit_homes():
    A, W = adult, with_income
    pair = lambda a, b, **x: [W(A(a, spouse=1), **x), A(b, role="SPOUSE", spouse=0)]
    old = lambda q, **x: dict(W(q, **x), aid=True)
    dep = lambda age: A(age, role="DEPENDENT")
    P = "taxable_private_pension_income"
    homes = [
        ("table 1: adult of 58, public pension of $30,000", [W(A(58), taxable_public_pension_income=30000)]),
        ("table 2: couple, 58 and 56, private pension of $2,400", pair(58, 56, **{P: 2400})),
        ("table 3: adult of 50, $24 of interest", [W(A(50), taxable_interest_income=24)]),
        ("table 4: adult of 45, $1,200 of rent", [W(A(45), rental_income=1200)]),
        ("table 5: adult of 60, $4,200 from a retirement account", [W(A(60), taxable_ira_distributions=4200)]),
        ("table 6: couple, 60 and 70, SSI, $6,000 of Social Security", [A(60, spouse=1), old(A(70, role="SPOUSE", spouse=0), social_security_retirement=6000)]),
        ("table 7: couple, 30 and 70, SSI, pension of $2,400", [A(30, spouse=1), old(A(70, role="SPOUSE", spouse=0), **{P: 2400})]),
        ("table 8: couple, 30 and 70, supplement only, pension of $12,600", [A(30, spouse=1), old(A(70, role="SPOUSE", spouse=0), **{P: 12600})]),
        ("table 9: child of 30, own return, parent of 58, pension of $24,000", [W(A(58), **{P: 24000}), A(30, 1)]),
        ("table 10: child of 30, own return, married parents", pair(58, 56, **{P: 24000}) + [A(30, 1)]),
        ("table 11: grown child of 22 on the parent's return", [W(A(58), **{P: 24000}), dep(22)]),
        ("text: siblings, one with a pension of $1,200", [W(A(58), **{P: 1200}), A(55, 1)]),
        ("bound: parent of 58 with wages of $2,544 and a pension of $24,000, child of 30 on their own return", [W(A(58), employment_income_before_lsr=2544, **{P: 24000}), A(30, 1)]),
        ("bound: the same without wages, pension of $1,488", [W(A(58), **{P: 1488}), A(30, 1)]),
        ("bound: married parents, pension of $24,000, one child of 20 on their return", pair(58, 56, **{P: 24000}) + [dep(20)]),
        ("bound: married parents, pension of $24,000, children of 22 and 20 on their return", pair(58, 56, **{P: 24000}) + [dep(22), dep(20)]),
        ("bound: one parent, pension of $24,000, children of 22 and 20 on the parent's return", [W(A(58), **{P: 24000}), dep(22), dep(20)]),
    ]
    return [one(n, p, y) for y in (2018, 2025) for n, p in homes]


def year_homes():
    return [h for y in range(2015, 2028) for h in (one("one adult of 58, pension of $2,400", [with_income(adult(58), taxable_private_pension_income=2400)], y), one("one adult of 45, rent of $1,200 and interest of $24", [with_income(adult(45), rental_income=1200, taxable_interest_income=24)], y), one("one adult, no income", [adult(45)], y))]


def neighbour(h, n):
    a = [with_income(adult(59), taxable_private_pension_income=24000), adult(28, 1)]
    b = [dict(with_income(adult(72, spouse=1), taxable_public_pension_income=2400), aid=True), adult(58, role="SPOUSE", spouse=0)]
    return dict(id="neighbour", year=h["year"], kind="neighbour", people=(a, b)[n % 2])


def law(h):
    """Dollars a year. Each adult, or each married couple, is a case (9-5-0.111, 9-4-3.1). Somebody on SSI or the supplement gets nothing and their income is left out (9-3-2.6, 9-5-1.78). The rest of the case gets $336 for one or $548 for two, less its income (9-5-0.11, 9-3-6.1); a loss from rent is no income; property above $1,000 ends the aid (9-3-7.1). Minor children aren't counted."""
    p, total = h["people"], 0.0
    for i, q in enumerate(p):
        if q.get("child") or (q["spouse"] is not None and q["spouse"] < i):
            continue
        case = [q] + ([p[q["spouse"]]] if q["spouse"] is not None else [])
        if sum(x["property"] for x in case) > 1000:
            continue
        rest = [x for x in case if not x["aid"]]
        if rest:
            total += max(0.0, 12 * {1: 336, 2: 548}[len(rest)] - sum(max(0, v) for x in rest for v in x["income"].values()))
    return round(total, 2)
