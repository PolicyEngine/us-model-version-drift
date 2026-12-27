"""Made-up households, the same for both versions. Ordinary amounts only."""
import random
from fractions import Fraction as F

from law import AMT, SD, printed, tax_return

BASE = dict(married=0, w1=0, w2=0, interest=0, q=0, se=0, ws=0, stax=0, ed=0, sl=0, pen=0, k1=0, k2=0, care=0, bill=0, deps=(), student="head", state="TX")


def home(kind, w1, **more):
    h = dict(BASE, kind=kind, w1=w1, **more)
    h["deps"] = list(h["deps"])
    return h


KINDS = {"single": ("independent", 24000, 40000), "couple": ("independent", 34000, 60000), "dep_one": ("dependent", 42000, 90000),
         "dep_two": ("dependent", 44000, 100000), "lone": ("parent", 45000, 106000), "married1": ("parent", 48000, 112000)}
ALL = {"single": {}, "couple": dict(married=1), "dep_one": dict(student="dep", deps=[18]), "dep_two": dict(married=1, student="dep", deps=[18]),
       "lone": dict(deps=[8]), "married1": dict(married=1, deps=[8])}


def students(y, n=2000):
    """Independent and dependent students and student parents, wages in steps of $50. Half have one or two deductions with
    cents, a tenth have a tax or a taxable income entered from their return."""
    r, out = random.Random(f"students-{y}"), []
    order = list(range(n))
    r.shuffle(order)
    with_cents, entered = set(order[: n // 2]), set(r.sample(range(n), n // 10))
    for i in range(n):
        kind = list(KINDS)[i % 6]
        _, lo, hi = KINDS[kind]
        total = r.randrange(lo, hi, 50)
        w2 = r.randrange(0, total // 2, 50) if ALL[kind].get("married") and r.random() < 0.6 else 0
        h = home(kind, total - w2, w2=w2, **ALL[kind])
        if kind.startswith("dep"):
            h["ws"] = r.choice([0, 0, r.randrange(1000, 12000, 50), r.randrange(15000, 24000, 50)])
            if h["ws"] >= 15000:
                h["stax"] = float(printed(h["ws"] - SD[y - 2]["S"], y - 2, "S") + r.choice([F(0), F(r.randrange(1, 100), 100)]))
        if i in with_cents:
            two, near = r.random() < 0.6, r.random() < 0.4
            a, b = r.randrange(20, 300), r.randrange(20, 600)
            if two and near:  # together just above a full step of the table, each just above a dollar
                b = 50 * r.randrange(2, 14) - a
                while b < 10:
                    b += 50
                ca, cb = r.randrange(26, 50), r.randrange(26, 50)
            else:
                ca, cb = r.randrange(1, 100), r.randrange(1, 100)
            names = r.choice([("ed", "sl"), ("ed", "pen"), ("pen", "sl")]) if total < 65000 else ("ed", "pen")
            h[names[0]] = min(a + ca / 100, 299.99) if names[0] == "ed" else a + ca / 100
            if two:
                h[names[1]] = b + cb / 100
        if i in entered:
            what = r.choice(["line24", "line24", "line22", "taxable"])
            h["filed"] = r.choice(["cents", "dollars"])
            if what != "taxable" and r.random() < 0.5:
                t = tax_return(h, y - 2, "cents")
                h["amt"] = AMT[y - 2][t["status"]] + int((t["line22"] + (2000 if h["deps"] else 0) + r.randrange(1, 700)) * 100 / 26)
            h["entry"] = [what]
        out.append(h)
    return out


def mixed(y, cents, n=800):
    """Wages, interest, dividends and self-employment, the older kind of draw."""
    r, out = random.Random(f"mixed-{y}-{cents}"), []
    wide = dict(ALL, lone2=dict(deps=[8, 5]), married2=dict(married=1, deps=[8, 5]), dep_two_sib=dict(married=1, student="dep", deps=[18, 9]))
    span = {"single": (24000, 48000), "couple": (32000, 72000), "lone": (40000, 105000), "lone2": (50000, 125000), "married1": (40000, 118000),
            "married2": (48000, 140000), "dep_one": (40000, 92000), "dep_two": (40000, 108000), "dep_two_sib": (48000, 118000)}
    for i in range(n):
        kind = list(span)[i % 9]
        total = r.randrange(*span[kind]) if i % 3 else r.randrange(span[kind][0] // 500, span[kind][1] // 500) * 500
        w2 = round(total * r.choice([0.2, 0.35, 0.5]) / 10) * 10 if wide[kind].get("married") and r.random() < 0.6 else 0
        h = home(kind, total - w2, w2=w2, interest=r.choice([0, 0, 0, 0, 37, 250, 1210]), q=r.choice([0, 0, 0, 0, 0, 640, 2115, 3870]), **wide[kind])
        h["ws"] = r.choice([0, 0, 3500, 9120, 12400]) if kind.startswith("dep") else 0
        if cents:
            for k in ("w1", "w2", "interest", "q"):
                h[k] = h[k] + r.randrange(100) / 100 if h[k] else 0
        if r.random() < 0.15:
            h["se"], h["w1"] = int(h["w1"]), 0
        out.append(h)
    return out


def minimum(y, n, kind):
    """An entered income for the minimum tax, from the exemption to twice the exemption; a third near the point where the tax begins."""
    r, out = random.Random(f"minimum-{kind}-{y}"), []
    e = AMT[y - 2]["S"]
    for k in range(n):
        w = r.randrange(28000, 60000) if kind == "single" else r.randrange(30000, 110000)
        a = r.randrange(e, 2 * e + 1)
        if k % 3 == 0:
            a = min(2 * e, max(e, e + int(0.115 * max(0, w - SD[y - 2]["S" if kind == "single" else "H"]) / 0.26) + r.randrange(-400, 401)))
        out.append(home(kind, w, amt=a, **ALL[kind]))
    return out


def itemizers(n=600):
    """Couples in New Hampshire with mortgage interest and gifts, with cents."""
    r, out = random.Random("itemizers"), []
    for k in range(n):
        m, c = r.randrange(26000, 30000) + r.randrange(100) / 100, r.randrange(100, 1200) + r.randrange(100) / 100
        out.append(home("couple", r.randrange(46000, 64000, 50), married=1, mort=m, char=c, state="NH"))
    return out


def deferral(y, n=1500):
    """Wages with a 401(k) deferral of 1 to 15 percent, for students, couples and parents. A third have cents."""
    r, out = random.Random(f"deferral-{y}"), []
    for i in range(n):
        kind = list(KINDS)[i % 6]
        _, lo, hi = KINDS[kind]
        total = r.randrange(lo, int(hi * 1.1))
        w2 = r.randrange(0, total // 2) if ALL[kind].get("married") and r.random() < 0.6 else 0
        h = home(kind, total - w2, w2=w2, **ALL[kind])
        cents = r.random() < 1 / 3
        for w, k in (("w1", "k1"), ("w2", "k2")):
            if h[w] and (w == "w1" or r.random() < 0.5):
                h[k] = int(h[w] * r.randrange(1, 16) / 100)
            if cents and h[w]:
                h[w] += r.randrange(100) / 100
                h[k] += r.randrange(100) / 100 if h[k] else 0
        if kind.startswith("dep"):
            h["ws"] = r.choice([0, 0, 3500, 9120, 12400])
        out.append(h)
    return out


def care(y, n=600):
    """Student parents with dependent care benefits from an employer. The care costs as much as the benefits, or no cost is entered.
    Half of the couples have one earner, who can exclude nothing (IRC 129(b))."""
    r, out = random.Random(f"care-{y}"), []
    for i in range(n):
        kind = ("lone", "married1")[i % 2]
        _, lo, hi = KINDS[kind]
        total = r.randrange(lo, int(hi * 1.1), 50)
        w2 = r.randrange(10000, total // 2, 50) if kind == "married1" and i % 4 == 1 else 0
        c = r.randrange(500, 5001, 50)
        out.append(home(kind, total - w2, w2=w2, care=c, bill=c if r.random() < 0.7 else 0, **ALL[kind]))
        out[-1]["kind"] += ", one earner" if kind == "married1" and not w2 else ""
    return out


def always_two_rows(n=100):
    return [home("couple", 46000 + 50 * k, married=1, mort=27000.40, char=1000.40, state="NH") for k in range(n)]


def groups():
    g = {}
    for y in (2024, 2025, 2026):
        g[f"students {y}"] = (y, True, students(y))
        for cents in (False, True):
            rows = mixed(y, cents)
            g[f"mixed {'cents' if cents else 'whole'} {y}"] = (y, True, rows)
        g[f"deferral {y}"] = (y, True, deferral(y))
        g[f"care {y}"] = (y, True, care(y))
        g[f"off, care {y}"] = (y, False, care(y)[:300])
        g[f"off, deferral {y}"] = (y, False, deferral(y)[:900])
        g[f"off {y}"] = (y, False, mixed(y, False) + [{k: v for k, v in h.items() if k not in ("entry", "filed")} for h in students(y)[:800]])
        for kind, n in (("single", 134 if y == 2024 else 133), ("lone", 100)):
            g[f"minimum {kind} {y}"] = (y, True, minimum(y, n, kind))
    g["two deductions, 100.40 and 200.40"] = (2024, True, [home("single", w, ed=100.40, sl=200.40) for w in range(31300, 36300, 50)])
    g["the same with taxable income in cents"] = (2024, True, [home("single", w, ed=100.40, sl=200.40, entry=["taxable"], filed="cents") for w in range(31300, 36300, 50)])
    g["the same with taxable income in whole dollars"] = (2024, True, [home("single", w, ed=100.40, sl=200.40, entry=["taxable"], filed="dollars") for w in range(31300, 36300, 50)])
    for filed, label in (("cents", "in cents"), ("dollars", "in whole dollars")):
        for what, text in (("agi", "adjusted gross income"), ("line24", "income tax paid")):
            g[f"the same with {text} {label}"] = (2024, True, [home("single", w, ed=100.40, sl=200.40, entry=[what], filed=filed) for w in range(31300, 36300, 50)])
    for what in ("line24", "line22"):
        g[f"minimum tax with cents, {what} entered"] = (2024, True, [home("single", 33000, amt=a, entry=[what], filed="cents") for a in range(85900, 86000)])
    g["minimum tax with cents, calculated"] = (2024, True, [home("single", 33000, amt=a) for a in range(85900, 86000)])
    g["81 parents"] = (2024, True, [home("lone", w, deps=[8]) for w in range(102000, 106001, 50)])
    for label, start in (("25 cents below a row", 30999.75), ("at a row", 31000), ("40 cents above a row", 31000.4)):
        g["101 students " + label] = (2024, True, [home("single", start + 50 * i) for i in range(101)])
    near = [home("lone", w, deps=[8]) for w in range(38470, 38531)] + [home("lone2", w, deps=[8, 5]) for w in range(55145, 55206)]
    near += [home("married1", w, married=1, deps=[8]) for w in range(45870, 45931)] + [home("married2", w, married=1, deps=[8, 5]) for w in range(62628, 62689)]
    near += [home("dep_one", w, deps=[18], student="dep") for w in range(24370, 24431)]
    g["305 credits near the tax"] = (2024, True, near)
    profits = range(30000, 48000, 5)
    g["profits"] = (2024, True, [home("single", 0, se=p) for p in profits])
    g["profits, adjusted gross income"] = (2024, True, [home("single", 0, se=p, entry=["agi"], filed="dollars") for p in profits])
    g["profits, adjusted gross income and self-employment tax"] = (2024, True, [home("single", 0, se=p, entry=["agi", "setax"], filed="dollars") for p in profits])
    g["itemizers"] = (2024, True, itemizers())
    g["itemizers, always two rows"] = (2024, True, always_two_rows())
    d = dict(deps=[17])
    g["named 2024"] = (2024, True, [
        home("parent, 80,000 in 2022 and 78,990 in 2024", 80000, now=78990, **d), home("parent of one child, 101,000", 101000, deps=[8]),
        home("student, 33,000", 33000), home("parent of one child, 104,000", 104000, deps=[8]), home("student, 32,099.75", 32099.75), home("student, 32,100", 32100),
        home("student, 38,300, 94,150 for the minimum tax", 38300, amt=94150),
        home("student, 33,000, 85,901 for the minimum tax, line 24 entered", 33000, amt=85901, entry=["line24"], filed="cents"),
        home("the same, line 22 entered", 33000, amt=85901, entry=["line22"], filed="cents"), home("the same, calculated", 33000, amt=85901),
        home("student, 31,300, deductions of 100.40 and 200.40", 31300, ed=100.40, sl=200.40),
        home("the same, taxable income of 18,049.20", 31300, ed=100.40, sl=200.40, entry=["taxable"], filed="cents"),
        home("the same, taxable income of 18,050", 31300, ed=100.40, sl=200.40, entry=["taxable"], filed="dollars"),
        home("the same, adjusted gross income of 30,999.20", 31300, ed=100.40, sl=200.40, entry=["agi"], filed="cents"),
        home("the same, adjusted gross income of 31,000", 31300, ed=100.40, sl=200.40, entry=["agi"], filed="dollars"),
        home("student, 32,100, the same deductions, taxable income of 18,850", 32100, ed=100.40, sl=200.40, entry=["taxable"], filed="dollars"),
        home("the same, adjusted gross income of 31,800", 32100, ed=100.40, sl=200.40, entry=["agi"], filed="dollars"),
        home("couple, 51,841.25 and interest 703.32", 51841.25, interest=703.32, married=1), home("couple, 51,841 and 703", 51841, interest=703, married=1),
        home("parent, 103,766.15 and interest 232.73", 103766.15, interest=232.73, deps=[8]), home("parent, 103,766 and 233", 103766, interest=233, deps=[8]),
        home("student, 32,503 with a deferral of 1,000", 32503, k1=1000), home("student, 31,503", 31503), home("student, 36,000 with a deferral of 5,000", 36000, k1=5000),
        home("parent, 80,000 with a deferral of 4,000", 80000, k1=4000, deps=[8]), home("couple, 40,000 and 12,000 with a deferral of 4,000", 40000, w2=12000, k1=4000, married=1),
        home("parent, 80,000 with care benefits of 4,000 that are excluded", 80000, care=4000, bill=4000, deps=[8]),
        home("couple with a child, one earns 100,000, with care benefits of 3,000 that are taxed", 100000, care=3000, bill=3000, married=1, deps=[8]),
        home("parent, 104,000 with a deferral of 500", 104000, k1=500, deps=[8]), home("parent, 104,000 with a deferral of 4,000", 104000, k1=4000, deps=[8]),
        home("parent, 108,000 with a deferral of 4,000", 108000, k1=4000, deps=[8]),
        home("student, 32,846.60", 32846.60), home("student, 32,847", 32847),
        home("student, profit 46,881", 0, se=46881), home("the same, whole-dollar adjusted gross income", 0, se=46881, entry=["agi"], filed="dollars"),
        home("the same, self-employment tax too", 0, se=46881, entry=["agi", "setax"], filed="dollars")])
    g["named without the earlier year 2024"] = (2024, False, [home("parent, 80,000 with a deferral of 4,000", 80000, k1=4000, deps=[8]), home("parent, 76,000", 76000, deps=[8]),
                                                              home("couple, 40,000 and 12,000 with a deferral of 4,000", 40000, w2=12000, k1=4000, married=1)])
    g["broadband"] = (2024, True, [home("parent, 104,000", 104000, deps=[8], broadband=600), home("parent, 104,000, Tribal land", 104000, deps=[8], broadband=1200, tribal=True),
                                   home("couple, 51,841.25 and interest 703.32", 51841.25, interest=703.32, married=1, broadband=600)])
    g["named 2026"] = (2026, True, [home("dependent student, one parent with 71,000", 71000, student="dep", deps=[18]), home("student, 33,800", 33800)])
    return g


def filers(y, n=800):
    """Filers with every line that the minimum tax reads, to see that it moves for nobody."""
    r, out = random.Random(f"filers-{y}"), []
    some = lambda p, lo, hi: r.randrange(lo, hi) if r.random() < p else 0
    for _ in range(n):
        w = some(0.8, 10000, 900000)
        tax = {"foreign_tax_credit_potential": some(0.3, 10, 9000), "form_4972_lumpsum_distributions": some(0.1, 100, 9000), "foreign_earned_income_exclusion": min(w, some(0.2, 5000, 110000))}
        if r.random() < 0.4:
            tax["amt_income"] = r.randrange(50000, 1500000)
        out.append(dict(head=dict(age=r.randrange(25, 80), employment_income=w, long_term_capital_gains=some(0.4, 1000, 600000), qualified_dividend_income=some(0.3, 100, 50000), taxable_interest_income=some(0.3, 100, 20000)),
                        spouse=dict(age=r.randrange(25, 80), employment_income=some(0.5, 10000, 200000)) if r.random() < 0.5 else None, tax=tax, state=r.choice(["TX", "CA", "NY"])))
    return out
