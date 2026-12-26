"""Two new groups of made-up homes for the count of 13251.
"month": a parent with one to three children and yearly income near the initial limit, and an amount entered for January itself, from two cents under a twelfth of the year's to two cents over, or far from it. The law is worked out here in exact cents.
"returns": an adult or a couple and one or two children who stand on separate tax returns or on one, without ids, with ids or with a count of own children. The adult is a parent, a relative or a stranger. The law is law_own.py; a child without a parent or relative gets no grant (10:90-2.7(a)1)."""
import random
from fractions import Fraction as F
import sweep_homes_nj as s
from own_homes import DrawOwn
import law_nj as L

W, P, H = "employment_income_before_lsr", "self_employment_income_before_lsr", "weekly_hours_worked_before_lsr"
E = dict(ssi="entered", style="full", ids="none", away=False, step=False, own="nobody", raising=False, support="parent", hours="total", school="default")
KINDS = ["tanf_gross_earned_income", "nj_wfnj_monthly_workers_compensation", "tanf_gross_unearned_income", "nj_wfnj_unearned_income"]


def months(count=3000):
    r = random.Random(261226); out = []
    for n in range(count):
        kind = KINDS[n % 4]; kids = r.choice([1, 1, 2, 3]); limit = L.TEST[kids + 1] * 100; hours = r.choice([9, 15, 25, 40]); how = r.choice(["cents", "cents", "cents", "far"])
        wages, comp, pension = (r.randrange(5000, 50000), r.randrange(500, 20000), r.randrange(500, 20000))  # a month, in cents
        if r.random() < .3 and kind != KINDS[1]: comp = 0
        if r.random() < .3 and kind != KINDS[2]: pension = 0
        wages = limit - comp - pension if how == "cents" else wages
        if wages < 1000: comp, pension, wages = 100 * (comp > 0) + 100, 100, limit - 200 - 100 * (comp > 0)
        year = dict(wages=12 * wages, comp=12 * comp, pension=12 * pension); part = {KINDS[0]: "wages", KINDS[1]: "comp", KINDS[2]: "pension", KINDS[3]: "pension"}[kind]
        year[part] += r.randrange(-24, 25)  # the year's amount, up to two cents a month away
        other = comp if kind == KINDS[3] else 0  # the total holds the compensation too
        entered = max((year[part] // 12) + other + r.choice([-2, -1, 0, 0, 1, 2]) + (r.randrange(-15000, 15000) if how == "far" else 0), 0)
        jan = dict(wages=F(year["wages"], 12), comp=F(year["comp"], 12), pension=F(year["pension"], 12)); feb = dict(jan)
        if kind == KINDS[3]: jan["comp"], jan["pension"] = F(0), F(entered)
        else: jan[part] = F(entered)
        most = L.MOST[kids + 1] * 100; law = []
        for m in range(1, 13):
            x = jan if m == 1 else feb; share = F(0) if m == 1 else F(1, 4) if m <= 7 and hours >= 20 else F(1, 2)
            law.append(0.0 if m == 1 and sum(x.values()) > limit else float(max(most - x["wages"] * share - x["comp"] - x["pension"], 0)) / 100)
        a = dict(id="a", age=39, row={W: year["wages"] / 100, H: hours, "workers_compensation": year["comp"] / 100, "pension_income": year["pension"] / 100}, month={kind: entered / 100})
        out.append(dict(n=f"m{n}", group="month " + kind, kind=how, entered=E, good_cause=True, law=law, people=[a] + [dict(id=f"c{i}", age=4 + 3 * i, parents=["a"], month={kind: 0.0}) for i in range(kids)], returns=[[["a"], [f"c{i}" for i in range(kids)]]]))
    return out


def returns(count=4000):
    d = DrawOwn(26122613); out = []
    for n in range(count):
        who = d.of([("parent", .5), ("relative", .2), ("stranger", .3)]); entry = d.of([("nothing", .6), ("ids", .2), ("count", .2)]) if who == "parent" else "nothing"
        home = dict(n=f"r{n}", kind=who + ", " + entry, good_cause=True, entered=dict(E, ids="all" if entry == "ids" else "none", own="every" if entry == "count" else "nobody", style=d.of([("full", .7), ("bare", .3)])))
        a = d.adult("a", .5, 500, age=d.age(30, 58)); grown = [a]
        if d.yes(.2): b = d.mate(a, .5, 500, low=max(a["age"] - 10, 28), i="b", spouse="a"); b["age"] = min(b["age"], a["age"] + 10); a["spouse"] = "b"; grown.append(b); home["entered"]["style"] = "full"
        up = [q["id"] for q in grown] if who == "parent" else []; kids = []
        for i in range(2 if d.yes(.35) else 1):
            k = dict(id=f"c{i}", age=d.age(14, 17) if i == 0 and d.yes(.7) else d.age(1, 13), parents=up)
            if who == "relative": k["caretaker"] = "a"
            if k["age"] >= 14:
                k["row"] = {"is_in_secondary_school": True}
                if d.yes(.7): k["wages"] = d.dollars(420, .5, 60, 1300); k["hours"] = round(k["wages"] * 12 / 52 / (15.92 + 4 * d.r()), 1)
            kids.append(k)
        where = d.of([("separate", .7), ("one return", .3)]); names = [k["id"] for k in kids]; home["group"] = where
        home["returns"] = [[["a"], []], *([[["b"], []]] if len(grown) > 1 else []), *[[[k], []] for k in names]] if where == "separate" else [[[q["id"] for q in grown], names]]
        home["people"] = [*grown, *kids]; out.append(home)
    return out


plain = s.situation


def situation(homes):
    made = plain(homes)
    for h, home in enumerate(homes):
        for i, q in enumerate(home["people"]):
            for name, v in (q.get("month") or {}).items(): made["people"][f"h{h}p{i}"][name] = {"2026-01": v}
    return made


run_of = lambda home: (home["entered"]["ssi"], home["entered"]["style"], home["group"] if home["n"][0] == "m" else "")
draw = {"months": months, "returns": returns}
