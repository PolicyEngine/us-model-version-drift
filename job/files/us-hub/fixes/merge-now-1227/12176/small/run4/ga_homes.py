"""Made-up homes in Alameda County for policyengine-us#12176, ordinary ones first, and the county's rule by hand. Nothing here imports the model."""
import random

YEARS = (2016, 2018, 2019, 2025, 2026)
FBR = {2016: 733.00, 2018: 750.00, 2019: 771.00, 2025: 967.00, 2026: 994.00}          # SSI for one person
TOTAL = {2016: 889.40, 2018: 910.72, 2019: 931.72, 2025: 1206.94, 2026: 1233.94}      # with California's supplement, 65 or older, own home
PLAIN = ("employment_income_before_lsr", "unemployment_compensation", "veterans_benefits", "taxable_private_pension_income", "taxable_public_pension_income", "military_retirement_pay", "taxable_ira_distributions", "taxable_401k_distributions", "rental_income", "taxable_interest_income", "qualified_dividend_income")
OLD_SOURCES = ("employment_income_before_lsr", "unemployment_compensation", "veterans_benefits", "social_security_retirement")
PENSION = "taxable_private_pension_income"


def adult(age, unit=0, role="HEAD", spouse=None, **more):
    return dict(age=age, unit=unit, role=role, spouse=spouse, income={}, property=0, aid=None, **more)


def fill(r, p, small=False, none=0.35):
    """Income of an adult under 65, whole dollars a year."""
    if r.random() < none:
        return p
    amount = (lambda: 12 * r.uniform(10, 240)) if small else (lambda: 12 * r.choice([r.uniform(10, 330), r.uniform(10, 330), r.uniform(330, 900), r.uniform(900, 3000)]))
    got = {}
    kinds = [("employment_income_before_lsr", 30), ("unemployment_compensation", 4), ("veterans_benefits", 4), ("interest", 20), ("rental_income", 5), ("military_retirement_pay", 1)]
    if p["age"] >= 50:
        kinds += [("taxable_ira_distributions", 3), ("taxable_401k_distributions", 3)]
    if p["age"] >= 55:
        kinds += [(PENSION, 8), ("taxable_public_pension_income", 7)]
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
    p["income"] = {r.choice([PENSION, "taxable_public_pension_income", "social_security_retirement"]): round(12 * month)}
    p["aid"] = status != "neither"
    return p


def child(r, own=0.5, unit=1):
    """A grown child of 18 to 35 with little or no income, on their own return or on the parent's."""
    p = adult(r.randint(18, 35), unit) if r.random() < own else adult(r.randint(18, 23), role="DEPENDENT")
    return fill(r, p, small=True, none=0.7)


def pair(r, a, b, *more, **same):
    return [fill(r, adult(a, spouse=1, **same)), fill(r, adult(b, *more, spouse=0, **same))]


def draw(r, k, year):
    age = lambda a=20, b=61: r.randint(a, b)
    near = lambda a, d=6: max(20, min(64, a + r.randint(-d, d)))
    if k == "one adult":
        return [fill(r, adult(age(20, 64)))]
    if k == "retiree under 65":
        p = adult(age(55, 64)); p["income"] = {r.choice([PENSION, "taxable_public_pension_income", "taxable_ira_distributions"]): round(12 * r.choice([r.uniform(20, 330), r.uniform(330, 3000)]))}
        return [p]
    if k == "married couple":
        a = age(25, 64); return pair(r, a, near(a), 0, "SPOUSE")
    if k == "registered partners, own returns, one marital unit":
        a = age(25, 64); return pair(r, a, near(a), 1)
    if k == "parent with young children":
        return [fill(r, adult(age(24, 50)))] + [dict(adult(r.randint(0, 16), role="DEPENDENT"), child=True) for _ in range(r.randint(1, 3))]
    if k == "couple with one spouse of 65 or older":
        return [elder(r, adult(r.randint(66, 80), spouse=1), year, r.choice(["ssi", "ssi", "ssi", "supplement", "neither"])), fill(r, adult(age(50, 64), role="SPOUSE", spouse=0), small=True)]
    if k == "one adult of 65 or older":
        return [elder(r, adult(r.randint(66, 85)), year, r.choice(["ssi", "supplement", "neither"]))]
    if k == "grown child with one parent":
        return [fill(r, adult(age(45, 64)), none=0.2), child(r)]
    if k == "grown children with married parents":
        a = age(48, 64); parents = [fill(r, adult(a, spouse=1), none=0.2), fill(r, adult(max(45, a - 3), role="SPOUSE", spouse=0))]
        return parents + [child(r, unit=u) for u in range(1, r.choice([2, 2, 2, 3]))]
    if k == "grown child with a parent of 65 or older":
        return [elder(r, adult(r.randint(66, 80)), year, r.choice(["ssi", "ssi", "supplement", "neither"])), fill(r, adult(age(30, 55), 1), none=0.6)]
    if k == "grandparent and grown grandchild":
        return [fill(r, adult(age(58, 64)), none=0.1), child(r)]
    if k == "unregistered partners":
        a = age(22, 60); home = [fill(r, adult(a)), fill(r, adult(near(a), 1))]
        return home + ([dict(adult(r.randint(0, 16), role="DEPENDENT"), child=True)] if r.random() < 0.3 else [])
    if k == "siblings":
        a = age(20, 60); return [fill(r, adult(a)), fill(r, adult(near(a), 1))]
    return [fill(r, adult(age(20, 64), u)) for u in range(r.choice([2, 2, 3]))]


MIX = (("one adult", 24), ("retiree under 65", 8), ("married couple", 16), ("registered partners, own returns, one marital unit", 3), ("parent with young children", 9), ("couple with one spouse of 65 or older", 8), ("one adult of 65 or older", 3), ("grown child with one parent", 9), ("grown children with married parents", 5), ("grown child with a parent of 65 or older", 3), ("grandparent and grown grandchild", 2), ("unregistered partners", 3), ("siblings", 3), ("housemates", 4))
ONE_CASE = {"one adult", "retiree under 65", "married couple", "registered partners, own returns, one marital unit", "parent with young children", "couple with one spouse of 65 or older", "one adult of 65 or older"}


def homes(each=400):
    out = []
    for year in YEARS:
        r = random.Random(f"12176 cases {year}")
        for n in range(each):
            k = r.choices([k for k, _ in MIX], [w for _, w in MIX])[0]
            out.append(dict(id=f"{year}-{n}", year=year, kind=k, people=draw(r, k, year)))
    return out


def W(p, **income):
    return dict(p, income=income)


def named_homes():
    A = adult
    dep = lambda age, **m: dict(A(age, role="DEPENDENT"), **m)
    two = lambda a, b, x=0, y=0, k=PENSION: [W(A(a), **{k: x}), W(A(b, 1), **{k: y})]
    wed = lambda a, b, x=0, y=0, k=PENSION: [W(A(a, spouse=1), **{k: x}), W(A(b, role="SPOUSE", spouse=0), **{k: y})]
    reg = lambda a, b, x=0: [W(A(a, spouse=1), **{PENSION: x}), A(b, 1, spouse=0)]
    ssi = lambda p, **x: dict(W(p, **x), aid=True)
    J, SS = "employment_income_before_lsr", "social_security_retirement"
    H = [
        ("a1 married parents 58 and 56, pension $24,000, child of 30 on their own return", wed(58, 56, 24000) + [A(30, 1)]),
        ("a2 parent of 58, pension $24,000, claims a child of 30", [W(A(58), **{PENSION: 24000}), dep(30)]),
        ("a3 unmarried parents 58 and 45, pension $24,000, one claims the other and a child of 8", [W(A(58), **{PENSION: 24000}), dep(45), dep(8, child=True)]),
        ("a4 the same parents on two returns", two(58, 45, 24000) + [dep(8, child=True)]),
        ("a5 married parents, pension $24,000, claim children of 30 and 25", wed(58, 56, 24000) + [dep(30), dep(25)]),
        ("b1 parent of 58, pension $24,000, child of 30 on their own return", two(58, 30, 24000)),
        ("b2 grandparent of 72, pension $18,000, grandchild of 30", two(72, 30, 18000)),
        ("b3 housemates or siblings 58 and 55, one with a pension of $24,000", two(58, 55, 24000)),
        ("b4 unregistered partners 58 and 55, pension $1,200", two(58, 55, 1200)),
        ("c1 one adult of 45, no income", [A(45)]),
        ("c2 married couple 58 and 56, no income", wed(58, 56)),
        ("c3 married couple 58 and 56, pension $2,400", wed(58, 56, 2400)),
        ("c4 registered partners in one marital unit, no income", reg(58, 55)),
        ("c5 registered partners in one marital unit, pension $1,200", reg(58, 55, 1200)),
        ("c6 registered partners in one marital unit, pension $24,000", reg(58, 55, 24000)),
        ("c7 parent of 70 on SSI with a pension of $2,400, child of 30", [ssi(A(70), **{PENSION: 2400}), A(30, 1)]),
        ("c8 parent of 70 on SSI with $6,000 of Social Security, child of 30", [ssi(A(70), **{SS: 6000}), A(30, 1)]),
        ("c9 spouse of 70 on SSI with $6,000 of Social Security, adult of 60", [A(60, spouse=1), ssi(A(70, role="SPOUSE", spouse=0), **{SS: 6000})]),
        ("d1 parent of 50, wages $24,000, child of 22 on their own return", two(50, 22, 24000, k=J)),
        ("d2 parent of 62, Social Security $24,000, child of 30", two(62, 30, 24000, k=SS)),
        ("d3 married parents 50 and 48, wages $24,000, claim a child of 20", wed(50, 48, 24000, k=J) + [dep(20)]),
        ("d4 housemates 35 and 37, wages $24,000", two(35, 37, 24000, k=J)),
        ("d5 housemates 35 and 37, wages $2,400 each", two(35, 37, 2400, 2400, k=J)),
        ("d6 housemates 35 and 37, no income", two(35, 37)),
        ("d7 parent of 45 without income claims a child of 20", [A(45), dep(20)]),
        ("d8 married parents 50 and 48 without income, child of 22 on their own return", wed(50, 48) + [A(22, 1)]),
        ("d9 three housemates, no income", [A(30), A(35, 1), A(40, 2)]),
        ("e1 parents 61 and 58, wages $1,200 and pension $3,000, child of 22", [W(A(61, spouse=1), **{J: 1200}), W(A(58, role="SPOUSE", spouse=0), **{PENSION: 3000}), A(22, 1)]),
        ("e2 parent of 61, rent $4,020, child of 40", [W(A(61), rental_income=4020), A(40, 1)]),
        ("e3 housemates, retirement account $24,000 and wages $4,020", [W(A(60), taxable_ira_distributions=24000), W(A(40, 1), **{J: 4020})]),
        ("e4 child of 30 and spouse of 29 without income, parent of 58 with a pension of $24,000", [W(A(58), **{PENSION: 24000}), A(30, 1, spouse=2), A(29, 1, "SPOUSE", spouse=1)]),
        ("e5 grandmother of 62, pension $12,000, mother of 35 and child of 8", [W(A(62), **{PENSION: 12000}), A(35, 1), dict(A(8, 1, "DEPENDENT"), child=True)]),
        ("f1 housemate with $1,500 of property, the other with none", [dict(A(50), property=1500), A(45, 1)]),
        ("f2 parent of 45, child of 17", [A(45), dep(17, child=True)]),
        ("f3 parent of 45, child of 18", [A(45), dep(18)]),
        ("g1 married 20 and 17, the younger with wages of $24,000", wed(20, 17, 0, 24000, k=J)),
        ("g2 parent of 45, child of 17 with wages of $24,000", [A(45), W(dep(17, child=True), **{J: 24000})]),
        ("t1 one adult of 58, public pension of $30,000", [W(A(58), taxable_public_pension_income=30000)]),
        ("t2 one adult of 50, $24 of interest", [W(A(50), taxable_interest_income=24)]),
        ("t3 one adult of 45, $1,200 of rent", [W(A(45), rental_income=1200)]),
        ("t4 one adult of 60, $4,200 from a retirement account", [W(A(60), taxable_ira_distributions=4200)]),
        ("t5 married 30 and 70, the older on SSI with a pension of $2,400", [A(30, spouse=1), ssi(A(70, role="SPOUSE", spouse=0), **{PENSION: 2400})]),
        ("t6 married 30 and 70, the older with a pension of $12,600", [A(30, spouse=1), W(A(70, role="SPOUSE", spouse=0), **{PENSION: 12600})]),
        ("t7 the couple of t6 and their grown child of 40 without income", [A(60, spouse=1), W(A(70, role="SPOUSE", spouse=0), **{PENSION: 12600}), A(40, 1)]),
    ]
    for x in (4031.88, 4032.00, 4032.12):
        H.append((f"l1 child of 30 with a pension of {x:.2f}, parent with $24,000", two(58, 30, 24000, x)))
        H.append((f"l2 one adult of 58, pension of {x:.2f}", [W(A(58), **{PENSION: x})]))
    for x in (6575.88, 6576.00, 6576.12):
        H.append((f"l3 married parents, pension of {x:.2f}, child of 30", wed(58, 56, x) + [A(30, 1)]))
        H.append((f"l4 registered partners in one marital unit, pension of {x:.2f}", reg(58, 55, x)))
    for x in (999.99, 1000.00, 1000.01):
        H.append((f"l5 housemates, one with {x:.2f} of property", [dict(A(50), property=x), A(45, 1)]))
        H.append((f"l6 married couple with {x:.2f} of property, half each", [dict(A(50, spouse=1), property=x / 2), dict(A(48, role="SPOUSE", spouse=0), property=x / 2)]))
    # A pension of $1,050 a month leaves the older spouse the state supplement in 2025 and 2026, and nothing in 2018.
    aided = lambda n, p, y: [dict(q, aid=True) if n[:3] in ("t6 ", "t7 ") and q["age"] == 70 and y > 2018 else q for q in p]
    return [dict(id=f"{n} | {y}", year=y, kind=n, people=aided(n, p, y)) for y in (2018, 2025, 2026) for n, p in H]


def neighbour(h, n):
    a = [W(adult(59), **{PENSION: 24000}), adult(28, 1)]
    b = [dict(W(adult(72, spouse=1), taxable_public_pension_income=2400), aid=True), adult(58, role="SPOUSE", spouse=0)]
    return dict(id="neighbour", year=h["year"], kind="neighbour", people=(a, b)[n % 2])


def law(h):
    """Dollars a year. A case is one adult of 18 or older, or a married couple or registered partners who live together (9-1-1.23, 9-3-4.1, 9-4-3.1, 9-5-0.111). Somebody on SSI or the supplement gets nothing and their income is left out (9-3-2.6, 9-5-1.78). The rest of the case gets $336 for one or $548 for two, less its income (9-5-0.11, 9-3-6.1); a loss from rent is no income; property above $1,000 ends the aid of the case (9-3-7.1). Minor children bring nothing."""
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


def entries():
    """The same facts entered in different ways, one simulation each, 2025: name, situation, by law or as main has it."""
    y = "2025"
    def s(people, tax=None, marital=None, spm=None, extra=None):
        n = list(people); d = {"people": {k: {a: {y: b} for a, b in v.items()} for k, v in people.items()}, "households": {"h": {"members": n, "state_code": {y: "CA"}, "county_fips": {y: "06001"}}}, "spm_units": {"s": {"members": n}}}
        for kind, groups in (("tax_units", tax), ("marital_units", marital)):
            if groups:
                d[kind] = {f"{kind}{i}": {"members": g, **{a: {y: b} for a, b in (extra or {}).items() if kind == "tax_units"}} for i, g in enumerate(groups)}
        return d
    P, C = {"age": 58, PENSION: 24000}, {"age": 30}
    return [
        ("parent and child on one return, no role, no marital units: the ages alone make them a couple", s({"p": P, "c": C}, [["p", "c"]]), 0, "as main pools them"),
        ("the same, marital units apart", s({"p": P, "c": C}, [["p", "c"]], [["p"], ["c"]]), 4032, "law"),
        ("the same, no marital units, a parent id", s({"p": {**P, "person_id": 1}, "c": {**C, "person_id": 2, "parent_1_id": 1}}, [["p", "c"]]), 4032, "law"),
        ("the same, no marital units, the child marked as a dependent", s({"p": P, "c": {**C, "is_tax_unit_dependent": True}}, [["p", "c"]]), 4032, "law"),
        ("two returns, no marital units", s({"p": P, "c": C}, [["p"], ["c"]]), 4032, "law"),
        ("no tax units and no marital units: the ages alone make them a couple", s({"p": P, "c": C}), 0, "as main pools them"),
        ("married parents and a child on one return, no role, no marital units", s({"p": P, "q": {"age": 56}, "c": C}, [["p", "q", "c"]]), 4032, "law"),
        ("married, two returns, one marital unit", s({"p": P, "q": {"age": 56}}, [["p"], ["q"]], [["p", "q"]]), 0, "law"),
        ("married, two separate returns, no marital units", s({"p": P, "q": {"age": 56}}, [["p"], ["q"]], extra={"filing_status": "SEPARATE"}), 0, "law"),
        ("unregistered partners with the partner entry, pension $1,200", s({"p": {"age": 58, PENSION: 1200}, "q": {"age": 55, "is_unmarried_partner_of_household_head": True}}, [["p"], ["q"]], [["p"], ["q"]]), 6864, "law"),
        ("married, a spouse without a status that qualifies has wages of $1,200", s({"p": {"age": 40}, "q": {"age": 38, "employment_income_before_lsr": 1200, "immigration_status": "UNDOCUMENTED"}}, [["p", "q"]], [["p", "q"]]), 2832, "law"),
        ("housemates, one without a status that qualifies with wages of $24,000", s({"p": {"age": 40}, "q": {"age": 38, "employment_income_before_lsr": 24000, "immigration_status": "UNDOCUMENTED"}}, [["p"], ["q"]], [["p"], ["q"]]), 4032, "law"),
        ("one adult entered as neither head nor spouse", s({"p": {"age": 30, "is_tax_unit_head_or_spouse": False}}), 0, "as main's case has it"),
    ]
