"""Made-up Kansas homes: what is true, what is entered, and the lawful help. Nothing here reads the model."""
import random

import ks_law as L

R = random.Random(20261228_11542)
PAY, HOURS, WEEKS = "employment_income_before_lsr", "weekly_hours_worked_before_lsr", "weeks_worked"
BIZ, GROSS, COST = "self_employment_income_before_lsr", "ks_ccap_self_employment_gross_income", "ks_ccap_self_employment_expenses"
DEPENDENT, STUDENT, COUNT, DISABLED, HIGH, K12 = "is_tax_unit_dependent", "is_full_time_student", "own_children_in_household", "is_disabled", "is_in_secondary_school", "is_in_k12_school"
MOST = {2: 4700, 3: 5800, 4: 6900}  # monthly income stays clear of the income limit
ORDINARY, RARE = 1200, 45


def adult(name, age, *, case=True, rate=0, job_hours=0, weeks=52, gross=0, cost=0, biz_hours=0, disabled=False, pupil=False, plan=False, ret=0, dependent=False, spouse=False, unit=0, parents=(), enter=None):
    return dict(name=name, age=age, case=case, rate=rate, job_hours=job_hours, weeks=weeks, gross=gross, cost=cost, biz_hours=biz_hours, disabled=disabled, pupil=pupil, plan=plan, ret=ret, dependent=dependent, spouse=spouse, unit=unit, parents=parents, enter=enter or {}, child=False)


def child(name, age, bill, parents=("parent",), ret=0, unit=0, enter=None):
    return dict(name=name, age=age, bill=bill, parents=parents, ret=ret, unit=unit, dependent=True, spouse=False, enter=enter or {}, child=True)


def home(kind, note, year, people, *, ordinary=False, tanf=False, weeks=None, hours=True, gross=(), links=None, split=(), law=None, twin=""):
    """weeks: the names whose weeks are entered. links: 'ids', 'counts' or None. split: homes with a second unit give the case's unit first."""
    number = {p["name"]: i + 1 for i, p in enumerate(people)}
    adults, children = [p for p in people if not p["child"]], [p for p in people if p["child"] and p["unit"] == 0]
    weeks = R.random() < 0.5 if weeks is None else weeks
    entered = {}
    for p in people:
        e = {"age": p["age"], "person_id": number[p["name"]], DEPENDENT: p["dependent"], STUDENT: False}
        if p["child"]:
            e.update({"pre_subsidy_childcare_expenses": p["bill"] * 12, "childcare_hours_per_week": 40 if p["bill"] else 0})
        else:
            e.update({"pre_subsidy_childcare_expenses": 0, "childcare_hours_per_week": 0})
            w, h = L.wages(p), p["job_hours"] + p["biz_hours"]
            if w:
                e[PAY] = w
            if h and hours:
                e[HOURS] = h
            if h and weeks:
                e[WEEKS] = p["weeks"]
            if p["biz_hours"]:
                e[BIZ] = round(p["gross"] - p["cost"], 2)
                if p["name"] in gross:
                    e[GROSS], e[COST] = p["gross"], p["cost"]
            if p["disabled"]:
                e[DISABLED] = True
        if links == "ids" and p["parents"]:
            for i, parent in enumerate(p["parents"][:2]):
                e[f"parent_{i + 1}_id"] = number[parent]
        if links == "counts" and not p["child"]:
            own = sum(p["name"] in q["parents"] for q in people)
            if own:
                e[COUNT] = own
        e.update(p["enter"])
        e = {k: v for k, v in e.items() if v is not None}  # None: left blank
        entered[p["name"]] = e
    bill = sum(c["bill"] for c in children)
    lawful = L.aid(year, adults, len(children), bill, tanf) if law is None else law
    return dict(kind=kind, note=note, year=year, people=entered, returns=[p["ret"] for p in people], units=[p["unit"] for p in people], couple=[p["name"] for p in people if p["spouse"]], tanf=tanf, bill=bill, law=lawful, ordinary=ordinary, twin=twin,
                weeks_blank=not weeks, hours_blank=not hours, short=any(a["weeks"] < 52 for a in adults if a["job_hours"] + a["biz_hours"]), low=any(a["case"] and a["job_hours"] and not a["biz_hours"] and a["rate"] < 7.25 for a in adults))


def fits(people):
    case = [p for p in people if not p["child"] and p["case"]]
    size = len(people)
    return sum(L.wages(a) + max(a["gross"] - a["cost"], 0) for a in people if not a["child"]) / 12 <= MOST.get(size, 7600) and case


def pay(low=0.03):
    """An hourly wage: one in thirty-three below the minimum."""
    return round(R.uniform(4, 7.2), 2) if R.random() < low else R.choice((7.25, 8, 9, 10, 11, 12, 12, 13, 14, 15, 15, 16, 17, 18, 19, 20, 22, 24, 26))


def week():
    return R.choice((12, 15, 18, 20, 20, 24, 25, 28, 30, 30, 32, 35, 36, 37.5, 38, 40, 40, 40, 40, 40, 40, 45, 50))


def year_weeks(part=0.15):
    return R.choice((8, 12, 16, 20, 24, 26, 30, 32, 36, 38, 40, 44, 48)) if R.random() < part else 52


def shop(hours, weeks):
    """Gross and costs of a business: net $0 to $25 an hour, one in eight with a loss."""
    net = -R.uniform(200, 6000) if R.random() < 0.125 else R.uniform(0, 25) * hours * weeks
    part = R.uniform(0.05, 0.6)
    gross = round(max(net, 1500) / (1 - part), 2)
    return gross, round(gross - net, 2)


def kids(number, parents=("parent",), ret=0):
    ages = sorted(R.choice((0, 1, 1, 2, 3, 4, 5, 6, 8, 10, 12)) for _ in range(number))
    top = lambda a: 900 if a <= 1 else 700 if a <= 4 else 500
    return [child(f"child{i + 1}", a, R.randrange(250 if a <= 4 else 150, top(a) + 1, 25) if i == 0 or R.random() < 0.6 else 0, parents, ret) for i, a in enumerate(ages)]


def link():
    return R.choices(("ids", "counts", None), (15, 15, 70))[0]


def ordinary(year):
    kind = R.choices(("one parent, wages", "two parents, both with wages", "two parents, one without work", "one parent, business", "one parent, wages and a business", "another adult on another return", "another adult on the same return", "on TANF"), (45, 27, 4, 6, 6, 4, 4, 4))[0]
    number = R.choices((1, 2, 3), (50, 35, 15))[0]
    hours, more = R.random() >= 0.06, {}
    parents = ("parent", "spouse") if kind.startswith("two") else ("parent",)
    age, note = R.randrange(20, 45), ""
    some = kids(number, parents)
    first = adult("parent", age, rate=pay(), job_hours=week(), weeks=year_weeks())
    people = [first, *some]
    if kind.startswith("two"):
        second = adult("spouse", max(age - 1, 19), spouse=True)
        if "both" in kind:
            second.update(rate=pay(), job_hours=week(), weeks=year_weeks())
        people = [first, second, *some]
    elif kind == "one parent, business":
        h, w = R.choice((20, 25, 30, 35, 40, 40, 45)), year_weeks()
        g, c = shop(h, w)
        first.update(rate=0, job_hours=0, weeks=w, biz_hours=h, gross=g, cost=c)
        note = "a loss" if c > g else "a gain"
    elif kind == "one parent, wages and a business":
        h, w = R.choice((5, 8, 10, 12, 15, 20)), year_weeks()
        g, c = shop(h, w)
        first.update(job_hours=R.choice((15, 20, 24, 25, 30, 35, 40)), weeks=w, biz_hours=h, gross=g, cost=c)
        note = "a loss" if c > g else "a gain"
    elif "another adult" in kind:
        alone = "another return" in kind
        note = R.choices(("grown son", "grandmother", "partner") if alone else ("grown son", "grandmother", "grandmother is the head"), (4, 4, 2))[0]
        idle = R.random() < 0.4
        work = {} if idle else dict(rate=pay(), job_hours=week(), weeks=year_weeks())
        if note == "grown son":
            first["age"] = R.randrange(38, 45)
            other = adult("other", R.choice((19, 20, 21, 22)), case=False, ret=int(alone), dependent=not alone, parents=("parent",), **work)
        elif note == "partner":
            other = adult("other", age + 2, ret=1, **work)
        else:
            other = adult("other", age + R.randrange(20, 32), case=False, ret=int(alone), dependent=not alone, **(work if alone else {}))
            first["parents"] = ("other",)
            if "head" in note:  # the grandmother files and claims the mother, who is on the case by section 4410
                other.update(dependent=False, rate=pay(), job_hours=week(), weeks=52)
                first["dependent"] = True
        people = [first, other, *some]
        note += ", idle" if idle and "head" not in note else ""
    elif kind == "on TANF":
        more["tanf"] = True
        first.update(rate=R.choice((0, 7.25, 8)), job_hours=R.choice((10, 15)), weeks=52)
    gross = ("parent",) if first["biz_hours"] and R.random() < 0.2 else ()
    return home(kind, note, year, people, ordinary=True, hours=hours, gross=gross, links=link(), **more), people


def rare(kind, year):
    good = lambda a, **k: adult(a, k.pop("age", 34), rate=R.choice((9, 10, 12, 14)), job_hours=R.choice((20, 25, 30, 40)), **k)
    grand = lambda **k: good("grandparent", age=R.randrange(44, 60), **k)
    baby = lambda *p, **k: child("child1", R.choice((0, 1, 1, 2)), R.randrange(300, 701, 25), p, **k)
    links = R.choice(("ids", "counts"))
    if kind.startswith("disabled spouse"):
        little = dict(rate=10, job_hours=R.choice((5, 8, 12))) if "few hours" in kind else {}
        return home(kind, "", year, [good("parent"), adult("spouse", 33, spouse=True, disabled=True, **little), baby("parent", "spouse")], links=link())
    if kind == "dependent parent with a disability, grandparent works":
        return home(kind, links, year, [grand(), adult("parent", R.randrange(19, 27), disabled=True, dependent=True, parents=("grandparent",)), baby("parent")], links=links)
    if kind == "dependent parent of 18 or 19 at high school, grandparent works":
        g = grand(); g["case"] = False
        name = R.choice((HIGH, K12))
        young = adult("parent", R.choice((18, 19)), pupil=True, dependent=True, parents=("grandparent",), enter={name: True, STUDENT: True}, **R.choice(({}, dict(rate=9, job_hours=10))))
        return home(kind, f"{links}, {name}", year, [g, young, baby("parent")], links=links)
    if kind == "grown son on his own return, low pay all year":
        return home(kind, links, year, [good("parent", age=44), adult("son", R.choice((19, 20, 23)), case=False, rate=R.choice((5, 6, 7)), job_hours=R.choice((20, 25, 30)), ret=1, parents=("parent",)), baby("parent")], links="ids" if links == "ids" else None, weeks=True)
    if kind == "dependent parent at college, 15 to 19 hours":
        plan = R.random() < 0.5
        return home(kind, "approved plan" if plan else "no plan", year, [grand(), adult("parent", R.choice((19, 20, 21, 22)), rate=R.choice((9, 10, 12)), job_hours=R.choice((15, 16, 18, 19)), plan=plan, dependent=True, parents=("grandparent",), enter={STUDENT: True}), baby("parent")], links=links)
    if kind == "single parent with a disability, no work":
        return home(kind, "", year, [adult("parent", 31, disabled=True), baby("parent")], links=link())
    if kind == "single parent with a disability, working son on his own return":
        return home(kind, "", year, [adult("parent", 44, disabled=True), adult("son", 20, case=False, rate=12, job_hours=30, ret=1, parents=("parent",)), baby("parent")], links=links)
    if kind == "idle partner on another return":
        return home(kind, links, year, [good("parent"), adult("partner", 35, ret=1), baby("parent", "partner")], links=links)
    if kind == "partner on another return with low pay, the baby's parent":
        return home(kind, links, year, [good("parent"), adult("partner", 35, rate=R.choice((5, 6, 7)), job_hours=R.choice((20, 30, 40)), ret=1), baby("parent", "partner")], links=links, weeks=True)
    if kind == "good job beside a losing business":
        g = R.randrange(2000, 9000, 500)
        fine = R.random() < 0.5
        a = adult("parent", 34, rate=10 if fine else 6.75, job_hours=20 if fine else 30, biz_hours=20 if fine else 10, gross=g, cost=g + 1000)
        return home(kind, "the job is good" if fine else "the job pays too little", year, [a, baby("parent")], weeks=True)
    if kind == "wages, weeks blank":
        w = R.choice((20, 26, 30, 36, 40))
        h, rate = R.choice((20, 30, 40)), R.choice((8, 9, 10))
        short = R.random() < 0.5
        a = adult("parent", 34, rate=rate, job_hours=h, weeks=w) if short else adult("parent", 34, rate=round(R.uniform(4, 7.2), 2), job_hours=h)
        return home(kind, "part of the year" if short else "low pay all year", year, [a, baby("parent")], weeks=False)
    if kind == "business in part of the year, weeks blank":
        w, h = R.choice((20, 26, 30, 36, 40)), R.choice((20, 30, 40))
        g = round(R.choice((13, 15, 18)) * h * w, 2)
        return home(kind, "", year, [adult("parent", 34, biz_hours=h, weeks=w, gross=g, cost=round(g * 0.3, 2)), baby("parent")], weeks=False)
    if kind == "grandmother's own child in another unit of the home":
        people = [good("parent", age=32), adult("grandmother", 58, case=False, dependent=True, enter={COUNT: 2}), child("child1", 1, 600), adult("uncle", 35, case=False, rate=15, job_hours=40, ret=1, unit=1), dict(child("boy", 12, 0, ("grandmother",), 1, 1), enter={"parent_1_id": 2})]
        return home(kind, "", year, people)
    if kind == "dependent parent of 20 to 30, idle or low pay":
        idle = R.random() < 0.5
        return home(kind, "idle" if idle else "low pay", year, [grand(), adult("parent", R.randrange(20, 31), dependent=True, parents=("grandparent",), **({} if idle else dict(rate=6, job_hours=R.choice((20, 30, 40))))), baby("parent")], links=links, weeks=True)
    if kind == "grandmother with a disability on her own return":
        return home(kind, "", year, [good("parent"), adult("grandmother", 66, case=False, disabled=True, ret=1), baby("parent")], links=link())
    if kind == "wages beside a business, weeks blank":
        note = R.choice(("part of the year", "part of the year", "good job beside a small business", "both pay too little all year"))
        w = R.choice((20, 26, 30, 36, 40)) if note.startswith("part") else 52
        h, b = R.choice((20, 25, 30, 35)), R.choice((5, 8, 10, 15))
        rate = round(R.uniform(4, 7), 2) if note.startswith("both") else R.choice((7.5, 8, 9, 10))
        g = round((R.uniform(9, 14) if note.startswith("part") else R.uniform(1, 5)) * b * w, 2)
        a = adult("parent", R.randrange(22, 45), rate=rate, job_hours=h, biz_hours=b, weeks=w, gross=g, cost=round(g * R.choice((0.3, 0.3, 1.2)), 2))
        return home(kind, note, year, [a, baby("parent")], weeks=False, gross=("parent",) if R.random() < 0.3 else ())
    if kind.startswith("dependent parent with "):
        note, some = R.choices((("20 hours or more, pay above the floor", (20, 24, 30, 40)), ("fewer than 20 hours", (8, 12, 15, 18)), ("20 hours or more, pay below the floor", (20, 30))), (5, 3, 1))[0]
        h, w, rate = R.choice(some), R.choice((52, 52, 52, 30, 40)), 6 if "below" in note else R.choice((8, 9, 10, 12))
        g = round(rate * h * w / 0.7, 2)
        work = dict(biz_hours=h, gross=g, cost=round(g * 0.3, 2)) if "business" in kind else dict(rate=rate, job_hours=h)
        return home(kind, note, year, [grand(), adult("parent", R.randrange(19, 30), weeks=w, dependent=True, parents=("grandparent",), enter={HOURS: R.choice((None, 0))}, **work), baby("parent")], links=links)
    raise SystemExit(kind)


KINDS = ("disabled spouse, the other works", "disabled spouse with a few hours, the other works", "dependent parent with a disability, grandparent works", "dependent parent of 18 or 19 at high school, grandparent works", "grown son on his own return, low pay all year",
         "dependent parent at college, 15 to 19 hours", "single parent with a disability, no work", "single parent with a disability, working son on his own return", "idle partner on another return", "partner on another return with low pay, the baby's parent",
         "good job beside a losing business", "wages, weeks blank", "business in part of the year, weeks blank", "grandmother's own child in another unit of the home", "dependent parent of 20 to 30, idle or low pay", "grandmother with a disability on her own return",
         "wages beside a business, weeks blank", "dependent parent with wages, hours blank", "dependent parent with a business, hours blank")


def named():
    """The homes at each limit, and the ones that the texts name."""
    out, b = [], lambda *p: child("child1", 1, 750, p or ("parent",))
    single = lambda note, law, total, hours, weeks=None, **enter: out.append((note, law, [adult("parent", 34, enter={PAY: total, HOURS: hours, **({WEEKS: weeks} if weeks is not None else {}), **enter}), b()]))
    for weeks, law in ((None, 9000), (0, 9000), (1, 9000), (30, 9000), (31, 9000), (32, 9000), (41, 9000), (42, 0), (51, 0), (52, 0)):
        single(f"$12,000 at 40 hours, weeks {'blank' if weeks is None else weeks}", law, 12000, 40, weeks)
    for hours, law in ((19.99, 0), (20, 9000), (20.01, 9000)):
        single(f"$6,000 at {hours} hours, weeks blank", law, 6000, hours)
    for total, law in ((7539.99, 0), (7540, 9000), (7540.01, 9000)):
        single(f"${total:,.2f} at 20 hours, 52 weeks", law, total, 20, 52)
    single("$7,539.99 at 20 hours, weeks blank", 9000, 7539.99, 20)
    single("$6 an hour, 20 hours, 52 weeks", 0, 6240, 20, 52)
    single("hours alone, no pay entered", 0, 0, 40)
    single("$12,000 at 40 hours, weeks blank, a business with a $1 loss", 9000, 12000, 40, None, **{BIZ: -1})
    single("$12,000 at 40 hours, weeks blank, gross business income 0", 9000, 12000, 40, None, **{GROSS: 0})
    single("business of $12,000 at 40 hours, weeks blank", 0, 0, 40, None, **{BIZ: 12000})
    grand = lambda **k: adult("grandparent", 52, enter={PAY: 24000, HOURS: 40}, **k)
    young = lambda age, law, **enter: out.append((f"grandparent with $24,000, parent of {age} " + (", ".join(k for k in enter) or "with nothing entered") + ", baby", law, [grand(), adult("parent", age, dependent=True, enter=enter), dict(b(), enter={"parent_1_id": 2})]))
    young(22, 9000, is_disabled=True)
    young(22, 0)
    for age, law in ((17, 9000), (18, 9000), (19, 9000), (19.99, 9000), (20, 0)):
        young(age, law, is_in_secondary_school=True)
    young(18, 0)
    couple = lambda note, law, one, two, **k: out.append((note, law, [adult("parent", 35, enter=one), adult("spouse", 34, spouse=True, enter=two), b()]))
    couple("couple, $24,000 at 40 hours and a disabled spouse", 9000, {PAY: 24000, HOURS: 40}, {DISABLED: True})
    couple("couple, $24,000 at 40 hours and an idle spouse", 0, {PAY: 24000, HOURS: 40}, {})
    couple("couple, both disabled, no work", 0, {DISABLED: True}, {DISABLED: True})
    couple("couple, $8,000 at 19 hours and a disabled spouse", 0, {PAY: 8000, HOURS: 19}, {DISABLED: True})
    out.append(("single parent with a disability, no work", 0, [adult("parent", 34, enter={DISABLED: True}), b()]))
    other = lambda note, law, enter, baby=None: out.append((note, law, [adult("parent", 45, enter={PAY: 24000, HOURS: 40}), adult("son", enter.pop("age", 19), ret=1, enter=enter), dict(b(), enter=baby or {})]))
    for hours, law in ((19.99, 8288), (20, 8288)):
        other(f"mother with $24,000, son of 19 with $5,200 at {hours} hours on his own return, 52 weeks", law, {PAY: 5200, HOURS: hours, WEEKS: 52})
    other("the same son without work", 8288, {})
    other("idle partner of 44 on another return", 0, {"age": 44})
    other("partner of 44 with $5,200 at 20 hours, 52 weeks, named as the baby's parent", 0, {"age": 44, PAY: 5200, HOURS: 20, WEEKS: 52}, {"parent_1_id": 1, "parent_2_id": 2})
    side = {BIZ: 2872}
    for weeks, law in ((None, 9000), (0, 9000), (40, 9000), (46, 9000), (47, 0), (52, 0)):
        single(f"$9,500 of wages and $2,872 from a business at 37 hours, weeks {'blank' if weeks is None else weeks}", law, 9500, 37, weeks, **side)
    for hours, law in ((19.99, 0), (20, 9000), (20.01, 9000)):
        single(f"$4,000 of wages and $1,500 from a business at {hours} hours, weeks blank", law, 4000, hours, None, **{BIZ: 1500})
    single("$12,000 at 40 hours, weeks blank, gross business income 1,000", 9000, 12000, 40, None, **{GROSS: 1000})
    single("a 20-hour job with $10,400 beside 20 hours in a losing business, weeks blank", 9000, 10400, 40, None, **{BIZ: -1000})
    single("a 20-hour job with $10,400 beside 20 hours in a losing business, 52 weeks", 9000, 10400, 40, 52, **{BIZ: -1000})
    single("one parent with $24,000, hours blank", 8288, 24000, None)
    for pay_, hours, law in ((15000, None, 7860), (15000, 0, 7860), (15000, 0.01, 0), (15000, 19.99, 0), (15000, 20, 7860), (15000, 40, 7860), (0, None, 0), (0.01, None, 0)):
        out.append((f"grandparent with $24,000, parent of 22 with ${pay_:,} and a child count, hours {'blank' if hours is None else hours}", law, [grand(), adult("parent", 22, dependent=True, enter={PAY: pay_, HOURS: hours, COUNT: 1}), b()]))
    for net, law in ((15000, 7860), (-1000, 0)):
        out.append((f"grandparent with $24,000, parent of 22 with a business of ${net:,} and a child count, hours blank", law, [grand(), adult("parent", 22, dependent=True, enter={BIZ: net, COUNT: 1}), b()]))
    out.append(("disabled grandparent without work, parent of 22 with $15,000 and a child count, hours blank", 0, [adult("grandparent", 52, enter={DISABLED: True}), adult("parent", 22, dependent=True, enter={PAY: 15000, COUNT: 1}), b()]))
    out.append(("grandparent with $24,000, parent of 22 with $15,000 and no hours, sibling of 24 without work, a child count for each", 0, [grand(), adult("parent", 22, dependent=True, enter={PAY: 15000, COUNT: 1}), adult("sibling", 24, dependent=True, enter={COUNT: 1}), b()]))
    return [dict(home("named", note, 2026, people, law=law, weeks=False), named=True) for note, law, people in out]


def neighbours(year):
    b = lambda: child("child1", 1, 600)
    return [home("neighbour", "part-year wages", year, [adult("parent", 30, rate=10, job_hours=40, weeks=26), b()], weeks=True),
            home("neighbour", "disabled parent alone", year, [adult("parent", 30, disabled=True), b()], links="ids"),
            home("neighbour", "disabled daughter", year, [adult("grandparent", 50, rate=12, job_hours=40), adult("parent", 24, disabled=True, dependent=True, parents=("grandparent",)), b()], links="ids"),
            home("neighbour", "wages beside a business", year, [adult("parent", 30, rate=9, job_hours=25, biz_hours=10, gross=2000, cost=600, weeks=30), b()], weeks=False),
            home("neighbour", "daughter with wages and no hours", year, [adult("grandparent", 50, rate=12, job_hours=40), adult("parent", 24, rate=10, job_hours=30, dependent=True, parents=("grandparent",), enter={HOURS: None}), b()], links="counts", weeks=False)]


def all_homes():
    homes = named()
    while sum(h["ordinary"] for h in homes) < ORDINARY:
        h, people = ordinary(2025 + sum(x["ordinary"] for x in homes) % 2)
        if fits(people):
            homes.append(h)
    for kind in KINDS:
        homes += [rare(kind, 2025 + i % 2) for i in range(RARE)]
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


if __name__ == "__main__":
    import collections
    H = all_homes()
    print(len(H), collections.Counter(h["kind"] for h in H).most_common(30))
    o = [h for h in H if h["ordinary"]]
    print("ordinary", len(o), "weeks blank", sum(h["weeks_blank"] for h in o), "hours blank", sum(h["hours_blank"] for h in o), "part-year", sum(h["short"] for h in o), "low wage", sum(h["low"] for h in o), "lawful aid", sum(h["law"] > 0 for h in o))
