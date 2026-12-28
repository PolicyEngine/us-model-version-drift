"""1,500 made-up New Mexico homes, 500 of them with minor or young couples, the lawful New Mexico tax of those 500 worked out
from the statute's amounts without the model, and named examples. Used by one_tree.py and count.py."""
import random

YEARS = (2019, 2024, 2025)
SD = {2019: dict(JOINT=24_400, SINGLE=12_200, SEPARATE=12_200), 2024: dict(JOINT=29_200, SINGLE=14_600, SEPARATE=14_600), 2025: dict(JOINT=31_500, SINGLE=15_750, SEPARATE=15_750)}
# NMSA 7-2-7: (from, rate), for 2008-2024 and from 2025
OLD = dict(JOINT=((0, .017), (8_000, .032), (16_000, .047), (24_000, .049), (315_000, .059)), SINGLE=((0, .017), (5_500, .032), (11_000, .047), (16_000, .049), (210_000, .059)),
           SEPARATE=((0, .017), (4_000, .032), (8_000, .047), (12_000, .049), (157_500, .059)))
NEW = dict(JOINT=((0, .015), (8_000, .032), (25_000, .043), (50_000, .047), (100_000, .049), (315_000, .059)), SINGLE=((0, .015), (5_500, .032), (16_500, .043), (33_500, .047), (66_500, .049), (210_000, .059)),
           SEPARATE=((0, .015), (4_000, .032), (12_500, .043), (25_000, .047), (50_000, .049), (157_500, .059)))
# NMSA 7-2-18.34: credit for each qualifying child by adjusted gross income
CREDIT = {2024: ((0, 622), (25_000, 414), (50_000, 207), (75_000, 103), (100_000, 77), (200_000, 51), (350_000, 25)), 2025: ((0, 637), (25_000, 424), (50_000, 212), (75_000, 106), (100_000, 79), (200_000, 53), (350_000, 26))}


def P(age, wages=0, gains=0, role="DEPENDENT", child=True, **more):
    return dict(age=age, wages=wages, gains=gains, role=role, child=child, **more)


def home(kind, people, couples=(), status="JOINT", agi=None, **more):
    """agi: a number, or None for not entered."""
    return dict(kind=kind, people=people, couples=[list(c) for c in couples], status=status, agi=agi, **more)


def law(h, year):
    """(net capital gains deduction, deduction for certain dependents, tax before credits, tax) of a home whose adjusted gross income is entered and above every low-income limit."""
    agi, status = h["agi"], h["status"]
    filers = [p for p in h["people"] if p["role"] != "DEPENDENT"]
    deps = [p for p in h["people"] if p["role"] == "DEPENDENT"]
    g = max(0, sum(p["gains"] for p in filers))
    gains = max(min(g, 1_000), .4 * g) if year < 2025 else min(g, 2_500)
    if status == "SEPARATE":
        gains /= 2
    dependents = 4_000 * max(0, len(deps) - 1) if status == "JOINT" else 0
    taxable = max(0, agi - SD[year][status] - gains - dependents)
    table = (OLD if year < 2025 else NEW)[status]
    tax = sum((min(taxable, table[i + 1][0] if i + 1 < len(table) else 9e99) - a) * r for i, (a, r) in enumerate(table) if taxable > a)
    oldest = max(p["age"] for p in filers)
    kids = sum(p["child"] and (p["age"] < min(19, oldest) or p.get("disabled", False)) for p in deps)
    credit = kids * [c for a, c in CREDIT[year] if agi > a][-1] if year >= 2023 else 0
    return gains, dependents, tax, max(0, tax - credit)


def homes(seed=1341313):
    r, out = random.Random(seed), []
    amount = lambda lo, hi: r.randint(lo, hi) + r.choice((0, 0, 0.37, 0.5, 0.99))
    for i in range(1500):
        x = i % 3
        if x == 0:
            k = r.choices(("two couples", "couple with siblings or a baby", "couple alone", "filer whose spouse died claims a couple", "young couple with one adult"), (220, 130, 50, 50, 50))[0]
            wages, gains = amount(70_137, 140_000), amount(200, 100_000) if r.random() < .75 else 0
            off = r.randint(500, 8_000) if r.random() < .2 else 0  # above-the-line deductions
            base = wages + gains
            if k == "two couples":
                a = r.choice((16, 17, 17, 17))
                f = [P(a, wages, 0, "HEAD"), P(r.randint(15, a), 0, 0, "SPOUSE")]
                f[r.random() < .3]["gains"] = gains
                b = a if r.random() < .6 else r.choice((a - 1, a + 1 if a < 17 else a - 1))
                way = r.choices(("none", "less", "close", "more"), (22, 25, 12, 41))[0]
                inc = {"none": 0, "less": amount(500, int(base) - 2), "close": base + r.choice((-0.99, -0.5, 0.01, 0.5, 0.99)), "more": base + amount(2, 100_000)}[way]
                part = r.choice((0, 0, 1, .5))  # of it gains
                # The filers' younger sibling earns (26 USC 152(c)); the sibling's spouse has no income (152(d)).
                d = [P(b, child=False), P(r.randint(14, a - 1), round(inc * (1 - part), 2), round(inc * part, 2))]
                if r.random() < .5:
                    f, d = d, f
                people = f + d
                if r.random() < .15:
                    people.append(P(r.randint(0, 3)))
                out.append(home(k + ": dependents earn " + {"none": "nothing"}.get(way, way), people, [(0, 1), (2, 3)], agi=round(base - off, 2), off=off, same_age=a == b))
            elif k == "couple with siblings or a baby":
                a = r.randint(16, 17)
                people = [P(a, wages, 0, "HEAD"), P(r.randint(15, a), 0, 0, "SPOUSE")]
                people[r.random() < .3]["gains"] = gains
                people += [P(r.randint(0, a - 1)) for _ in range(r.randint(1, 2))]
                way = r.choices(("nothing", "less", "more"), (30, 35, 35))[0]
                people[2]["wages"] = {"nothing": 0, "less": amount(500, 40_000), "more": round(base + amount(2, 80_000), 2)}[way]
                out.append(home(k + ": the others earn " + way, people, [(0, 1)], agi=round(base - off, 2), off=off))
            elif k == "couple alone":
                a = r.randint(16, 17)
                people = [P(a, wages, 0, "HEAD"), P(r.randint(15, a), 0, 0, "SPOUSE")]
                people[r.random() < .3]["gains"] = gains
                s = r.choices(("JOINT", "SEPARATE"), (35, 15))[0]
                out.append(home(k + ", " + s.lower(), people, [(0, 1)], s, agi=round(base - off, 2), off=off))
            elif k == "filer whose spouse died claims a couple":
                inc = r.choice((0, amount(500, 60_000), amount(60_000, 240_000)))
                a = r.randint(15, 18)
                people = [P(a, wages, gains, "HEAD"), P(r.randint(16, 19), child=False), P(r.randint(14, a - 1), 0, inc)]
                out.append(home(k, people, [(1, 2)], agi=round(base - off, 2), off=off))
            else:
                people = [P(r.randint(18, 21), wages, 0, "HEAD"), P(r.randint(16, 17), 0, 0, "SPOUSE")]
                people[r.random() < .5]["gains"] = gains
                if r.random() < .5:
                    people.append(P(r.randint(0, 2)))
                if r.random() < .3:
                    people.append(P(r.randint(13, 15), amount(500, 200_000)))
                out.append(home(k, people, [(0, 1)], agi=round(base - off, 2), off=off))
        else:
            k = r.choices(("adult alone", "couple", "couple with children", "one parent", "retired", "minor alone", "grown child at home"), (22, 18, 28, 14, 9, 4, 5))[0]
            w = lambda: r.choice((0, amount(1_000, 30_000), amount(20_000, 160_000)))
            g = lambda: r.choice((0, 0, amount(100, 60_000), -r.randint(100, 9_000)))
            kids = [P(r.randint(0, 17)) for _ in range(r.randint(1, 4))]
            for c in kids:
                if c["age"] > 13 and r.random() < .5:
                    c["wages"], c["gains"] = amount(200, 20_000), r.choice((0, amount(100, 9_000)))
            if k == "adult alone":
                h = home(k, [P(r.randint(18, 64), w(), g(), "HEAD")], (), "SINGLE")
            elif k in ("couple", "couple with children"):
                h = home(k, [P(r.randint(22, 64), w(), g(), "HEAD"), P(r.randint(22, 64), w(), g(), "SPOUSE")] + (kids if k != "couple" else []), [(0, 1)])
            elif k == "one parent":
                h = home(k, [P(r.randint(20, 55), w(), g(), "HEAD")] + kids, (), "HEAD_OF_HOUSEHOLD")
            elif k == "retired":
                h = home(k, [P(r.randint(65, 90), 0, g(), "HEAD", ss=r.randint(6_000, 40_000)), P(r.randint(62, 90), 0, g(), "SPOUSE", ss=r.randint(0, 25_000))], [(0, 1)])
            elif k == "minor alone":
                h = home(k, [P(r.randint(14, 17), w(), g(), "HEAD")], (), "SINGLE")
            else:
                h = home(k, [P(r.randint(40, 60), w(), g(), "HEAD"), P(r.randint(38, 60), w(), g(), "SPOUSE"), P(r.randint(18, 23), amount(500, 30_000), g())], [(0, 1)])
            if r.random() < .3:
                h["agi"] = round(max(0, sum(p["wages"] + max(-3_000, p["gains"]) for p in h["people"] if p["role"] != "DEPENDENT")), 2)
            h["kind"] = "other: " + k
            out.append(h)
    return out


def situation(hs, year, roles=False):
    people, tax, marital, whole, house = {}, {}, {}, {}, {}
    for j, h in enumerate(hs):
        ids = [f"p{j}_{k}" for k in range(len(h["people"]))]
        for i, p in zip(ids, h["people"]):
            row = {"age": p["age"], "employment_income": p["wages"], "long_term_capital_gains": p["gains"]}
            if p.get("ss"):
                row["social_security_retirement"] = p["ss"]
            if p.get("disabled"):
                row["is_permanently_and_totally_disabled"] = True
            if roles:
                row["tax_unit_role_input"] = p["role"]
            people[i] = {v: {year: x} for v, x in row.items()}
        tax[f"t{j}"] = {"members": ids, "filing_status": {year: h["status"]}} | ({"adjusted_gross_income": {year: h["agi"]}} if h["agi"] is not None else {})
        done = set()
        for c in h["couples"]:
            marital[f"m{j}_{c[0]}"] = {"members": [ids[k] for k in c]}
            done |= set(c)
        for k, i in enumerate(ids):
            if k not in done:
                marital[f"m{j}_{k}"] = {"members": [i]}
        whole[f"w{j}"] = {"members": ids}
        house[f"h{j}"] = {"members": ids, "state_code": {year: "NM"}}
    return {"people": people, "tax_units": tax, "marital_units": marital, "families": whole, "spm_units": whole, "households": house}


F, S = (lambda a, w=0, g=0, **m: P(a, w, g, "HEAD", **m)), (lambda a, w=0, g=0: P(a, w, g, "SPOUSE"))
TWO = [(0, 1), (2, 3)]
RICH = lambda x=168_000, g=0: [P(17, child=False), P(16, x, g)]
# name: (year, home)
EXAMPLES = {
    "1 two couples, dependents earn 18,000 more": (2024, home("", [F(17, 65_000, 85_000), S(16)] + RICH(), TWO, agi=150_000)),
    "1 same, 2019": (2019, home("", [F(17, 65_000, 85_000), S(16)] + RICH(), TWO, agi=150_000)),
    "1 same, 2025": (2025, home("", [F(17, 65_000, 85_000), S(16)] + RICH(), TWO, agi=150_000)),
    "1 same, the dependents' income is gains": (2024, home("", [F(17, 65_000, 85_000), S(16)] + RICH(0, 168_000), TWO, agi=150_000)),
    "1 same, with a baby": (2024, home("", [F(17, 65_000, 85_000), S(16)] + RICH() + [P(1)], TWO, agi=150_000)),
    "2 a cent more, 2019": (2019, home("", [F(17, 72_000, 48_000), S(16)] + RICH(120_000.01), TWO, agi=120_000)),
    "2 99 cents more, 2019": (2019, home("", [F(17, 72_000, 48_000), S(16)] + RICH(120_000.99), TWO, agi=120_000)),
    "2 1.01 more, 2019": (2019, home("", [F(17, 72_000, 48_000), S(16)] + RICH(120_001.01), TWO, agi=120_000)),
    "2 99 cents more, 2025": (2025, home("", [F(17, 72_000, 48_000), S(16), P(17, child=False), P(16, 120_000.99)], TWO, agi=120_000)),
    "2 as much": (2024, home("", [F(17, 72_000, 48_000), S(16), P(17, child=False), P(16, 120_000)], TWO, agi=120_000)),
    "2 a dollar less": (2024, home("", [F(17, 72_000, 48_000), S(16), P(17, child=False), P(16, 119_999)], TWO, agi=120_000)),
    "3 one couple, a sibling earns more": (2024, home("", [F(17, 65_000, 85_000), S(16), P(15, 168_000)], [(0, 1)], agi=150_000)),
    "3 one couple, a sibling earns more, 2019": (2019, home("", [F(17, 65_000, 85_000), S(16), P(15, 168_000)], [(0, 1)], agi=150_000)),
    "3 the dependents' couple is a year younger": (2024, home("", [F(17, 65_000, 85_000), S(16), P(16, child=False), P(15, 168_000)], TWO, agi=150_000)),
    "3 the dependents' couple is a year older": (2024, home("", [F(16, 65_000, 85_000), S(16), P(17, child=False), P(15, 168_000)], TWO, agi=150_000)),
    "4 filers' income 5,000 above AGI, dependents earn more": (2024, home("", [F(17, 65_000, 85_000), S(16)] + RICH(), TWO, agi=145_000)),
    "4 same, dependents have gains, filers none": (2024, home("", [F(17, 150_000), S(16)] + RICH(0, 168_000), TWO, agi=145_000)),
    "4 filers' income 5,000 above AGI, dependents earn less": (2024, home("", [F(17, 65_000, 85_000), S(16)] + RICH(50_000), TWO, agi=145_000)),
    "4 same, dependents earn nothing": (2024, home("", [F(17, 65_000, 85_000), S(16)] + RICH(0), TWO, agi=145_000)),
    "4 filers' wages left out, dependents earn more than AGI": (2024, home("", [F(17, 0, 85_000), S(16)] + RICH(), TWO, agi=150_000)),
    "5 couple of 17 and 16 alone": (2024, home("", [F(17, 65_000, 85_000), S(16)], [(0, 1)], agi=150_000)),
    "5 adults of 40 and 38, married dependents of 17 and 16 earn more": (2024, home("", [F(40, 65_000, 85_000), S(38)] + RICH(), TWO, agi=150_000)),
    "5 two couples, filers have more": (2024, home("", [F(17, 100_000), S(16), P(17, 0, 4_500), P(15, child=False)], TWO, agi=100_000)),
    "6 filer of 15 whose spouse died claims 19 and 17": (2024, home("", [F(15, 100_000, 60_000), P(17), P(19)], [(1, 2)], agi=160_000)),
    "6 spouses of 17 and 16 on one separate return": (2024, home("", [F(17, 80_000, 100_000), S(16)], [(0, 1)], "SEPARATE", agi=180_000)),
    "6 couple, a sibling with 1,000 of wages": (2024, home("", [F(17, 80_000, 10_000), S(16), P(15, 1_000)], [(0, 1)], agi=90_000)),
    "7 disabled sibling of 40 with 20,000 of gains": (2024, home("", [F(16, 75_000, 15_000), P(40, 0, 20_000, disabled=True), P(17, child=False)], [(1, 2)], agi=90_000)),
    "7 dependents have 100,000 of gains, filer whose spouse died 90,000": (2024, home("", [F(17, 75_000, 15_000), P(19, child=False), P(16, 0, 100_000)], [(1, 2)], agi=90_000)),
    "7 that filer's income 90,000, AGI 85,000": (2024, home("", [F(17, 75_000, 15_000), P(19, child=False), P(16)], [(1, 2)], agi=85_000)),
}
