"""Made-up North Carolina homes for the child care subsidy: the facts first, then the entries, then the lawful amount of each. Nothing here reads the model.

A home has adults (role parent, custodian or guest; wages, business, other income; study; unable = can't work and can't give care) and kids (age, true cost a month, special, cps).
Entries follow from the facts, but a household seldom enters all of them: "enters" says how the bill stands (unit, child, both, part)."""
import random

import nc_law

R = random.Random(10691202612)
WAKE = "WAKE_COUNTY_NC"


def home(kind, year, adults, kids, bill="unit", county=WAKE, returns=1, ids=False, note="", unsure=False, spm=None, want=None):
    people = {}
    for n, a in enumerate(adults):
        p = {"age": a["age"]}
        for fact, entry in (("wages", "employment_income"), ("business", "self_employment_income")):
            if a.get(fact):
                p[entry] = a[fact]
        if a.get("other"):
            p[a.get("source", "pension_income")] = a["other"]
        if a.get("study"):
            p[{"school": "is_in_secondary_school", "college": "is_full_time_college_student"}[a["study"]]] = True
        if ids:
            p["person_id"] = n + 1
        people[f"adult{n}"] = {**p, **a.get("extra", {})}
    for n, k in enumerate(kids):
        p = {"age": k["age"]}
        if bill in ("child", "both") and k["cost"] or bill == "part" and k.get("own"):
            p["pre_subsidy_childcare_expenses"] = round(12 * k["cost"], 2)
        if ids:
            p.update({f"parent_{i + 1}_id": i + 1 for i in range(min(len(adults), 2))})
        if k.get("cps"):
            p["nc_scca_has_cps_referral"] = True
        if k.get("special"):
            p.update(is_disabled=True, nc_scca_has_documented_developmental_need=True)
        people[f"kid{n}"] = {**p, **k.get("extra", {})}
    spm = dict(spm or {})
    if bill != "child":
        spm["spm_unit_pre_subsidy_childcare_expenses"] = round(12 * sum(k["cost"] for k in kids), 2)
    h = dict(kind=kind, note=note, year=year, adults=adults, kids=kids, county=county, returns=returns, people=people, spm=spm, unsure=unsure, bill=bill, want=want)
    h["law"] = nc_law.year(h)
    h["tells"] = bill in ("child", "both") or nc_law.bill_tells(h)
    return h


def cost(age):
    if age < 6:
        return R.randrange(500, 1801, 50)
    if age < 13:
        return 0 if R.random() < 0.3 else R.randrange(100, 701, 25)
    return 0 if R.random() < 0.92 else R.randrange(50, 301, 25)


def kid(low, high):
    age = R.randrange(low, high + 1)
    return dict(age=age, cost=cost(age))


def random_home(year):
    pay = lambda low=800, high=4600: 12 * R.randrange(low, high, 50)  # noqa: E731
    adult = lambda **k: dict(age=R.randrange(21, 48), **k)  # noqa: E731
    some = lambda: [[kid(0, 5)], [kid(0, 5), kid(6, 12)], [kid(0, 5), kid(0, 5)], [kid(0, 5), kid(6, 12), kid(13, 17)], [kid(6, 12)], [kid(0, 5), kid(13, 17)]][R.choices(range(6), (35, 28, 10, 7, 10, 10))[0]]  # noqa: E731
    draw, unsure, k, returns, ids, bill = 100 * R.random(), False, {}, 1, R.random() < 0.5, None
    if draw < 14:
        note, adults, kids = "working parent, one child under 6", [adult(wages=pay())], [kid(0, 5)]
    elif draw < 29:
        note, adults, kids = "working parent, one child under 6 and one of 6 to 12", [adult(wages=pay())], [kid(0, 5), kid(6, 12)]
    elif draw < 38:
        note, adults, kids = "working parent, one child under 6 and one of 13 to 17", [adult(wages=pay())], [kid(0, 5), kid(13, 17)]
    elif draw < 43:
        note, adults, kids = "working parent, one child of 6 to 12", [adult(wages=pay())], [kid(6, 12)]
    elif draw < 58:
        note, adults, kids = "couple, both work", [adult(wages=pay(400, 2600)), adult(wages=pay(400, 2600))], some()
    elif draw < 71:
        note, adults, kids = "couple, one at home and able", [adult(wages=pay()), adult()], some()
    elif draw < 80:
        note, adults, kids = "parent without work, able", [adult(**({} if R.random() < 0.5 else dict(other=pay(300, 2500), source=R.choice(("pension_income", "child_support_received")))))], some()
    elif draw < 84:
        note, adults, kids = "parent who studies", [adult(study=R.choice(("college", "college", "school")), college_months=R.randrange(0, 20))], some()
    elif draw < 87:
        note, adults, kids, unsure = "parent on Social Security disability benefits", [adult(other=pay(700, 2200), source="social_security_disability", unable=R.random() < 0.5, extra={"is_disabled": True})], some(), True
    elif draw < 88.5:
        entry = R.choice(({"receives_ssi": True, "is_disabled": True}, {"meets_ssi_disability_criteria": True, "is_disabled": True}))
        note, adults, kids, unsure = "parent on SSI", [adult(unable=R.random() < 0.5, extra=entry)], some(), True
    elif draw < 89.5:
        note, adults, kids, unsure = "parent on disability benefits from work", [adult(other=pay(700, 2200), source="disability_benefits", unable=R.random() < 0.5, extra={"is_disabled": True})], some(), True
    elif draw < 91.5:
        note, adults, kids, unsure = "couple, one works, one on Social Security disability benefits", [adult(wages=pay(800, 3200)), adult(other=pay(500, 1500), source="social_security_disability", unable=R.random() < 0.5, extra={"is_disabled": True})], some(), True
    elif draw < 93:
        note, adults, kids, unsure = "disabled parent without benefits or work", [*([adult(wages=pay())] if R.random() < 0.5 else []), adult(unable=R.random() < 0.5, extra={"is_disabled": True})], some(), True
    elif draw < 94:
        note, adults, kids = "parent incapable of self-care", [*([adult(wages=pay())] if R.random() < 0.5 else []), adult(unable=True, extra={"is_incapable_of_self_care": True})], some()
    elif draw < 96:
        works = R.random() < 0.5
        note, adults, kids, unsure, ids = "grandparent with custody, " + ("at work" if works else "retired"), [dict(age=R.randrange(62, 76), role="custodian", **(dict(wages=pay()) if works else dict(other=pay(900, 2200), source="social_security_retirement", unable=R.random() < 0.3)))], some(), not works, False
    elif draw < 98:
        note, adults, kids, returns, unsure = "unmarried parents, two returns, " + ("parent ids" if ids else "no parent ids"), [adult(wages=pay()), adult(wages=pay()) if R.random() < 0.5 else adult()], some(), 2, not ids
    elif draw < 99:
        note, adults, kids, unsure = "looks for work after a job that ended", [adult(days=R.randrange(0, 90))], some(), True
    elif draw < 99.5:
        note, adults, kids = "protective services, one child", [adult(other=pay(800, 6000))], [{**kid(0, 12), "cps": True}, *([kid(0, 12)] if R.random() < 0.5 else [])]
    else:
        note, adults, kids = "documented developmental need, one child", [adult(other=pay(300, 2500))], [{**kid(0, 15), "special": True}]
        kids[0]["cost"] = kids[0]["cost"] or 300
    way = R.random()
    bill = "unit" if way < 0.88 else "child" if way < 0.96 else "both" if way < 0.98 else "part"
    if bill == "part":
        kids[0]["own"] = True
    return home("random", year, adults, kids, bill, R.choice((WAKE, WAKE, "DURHAM_COUNTY_NC", "ROBESON_COUNTY_NC")), returns, ids, note, unsure, **k)


def named():
    out = []
    A = lambda wages=0, age=30, **k: dict(age=age, wages=wages, **k)  # noqa: E731
    K = lambda age, cost, **k: dict(age=age, cost=cost, **k)  # noqa: E731

    def add(kind, adults, kids, want, bill="unit", year=2026, **k):
        out.append(home(kind, year, adults, kids, bill, want=want, **k))

    P = A(30_000)
    add("wages $30,000, child 3", [P], [K(3, 1000)], 9_000)
    add("the same in 2025", [P], [K(3, 1000)], 9_000, year=2025)
    add("children 3 and 15", [P], [K(3, 1000), K(15, 0)], 9_000)
    add("children 3 and 7, bill $700 and $300", [P], [K(3, 700), K(7, 300)], 9_000)
    add("children 3 and 7, bill $500 and $500", [P], [K(3, 500), K(7, 500)], 9_000)
    add("children 3 and 7, bill all for the child of 3", [P], [K(3, 1000), K(7, 0)], 9_000)
    add("children 3 and 7, bill $24,000, $1,400 and $600", [P], [K(3, 1400), K(7, 600)], 17_532)
    add("wages $40,000, children 3 and 7, all for the child of 3", [A(40_000)], [K(3, 1000), K(7, 0)], 8_004)
    add("wages $40,000, children 3 and 7, $700 and $300", [A(40_000)], [K(3, 700), K(7, 300)], 8_004)
    add("couple, both $20,000, child 3", [A(20_000), A(20_000)], [K(3, 1000)], 8_004)
    add("couple, $40,000 and one at home, able", [A(40_000), A()], [K(3, 1000)], 0)
    add("couple, $40,000 and one at home, unable, nothing entered", [A(40_000), A(unable=True)], [K(3, 1000)], 0, unsure=True)
    add("couple, $40,000 and one at home, unable, finding entered", [A(40_000), A(unable=True, extra={"nc_scca_adult_incapacity": True})], [K(3, 1000)], 8_004)
    add("couple, $40,000 and one incapable of self-care", [A(40_000), A(unable=True, extra={"is_incapable_of_self_care": True})], [K(3, 1000)], 8_004)
    for unable in (True, False):
        add(f"couple, $40,000 and one with $6,000 SSDI, {'un' * unable}able", [A(40_000), A(other=6_000, source="social_security_disability", unable=unable)], [K(3, 1000)], 7_404, unsure=True)
        add(f"$15,000 SSDI alone, {'un' * unable}able", [A(other=15_000, source="social_security_disability", unable=unable)], [K(3, 1000)], 10_500, unsure=True)
    add("$15,000 disability benefits from work, unable", [A(other=15_000, source="disability_benefits", unable=True)], [K(3, 1000)], 10_500, unsure=True)
    add("reports SSI, unable", [A(unable=True, extra={"receives_ssi": True})], [K(3, 1000)], 12_000, unsure=True)
    add("SSI worked out by the model, unable", [A(unable=True, extra={"meets_ssi_disability_criteria": True})], [K(3, 1000)], 12_000, unsure=True)
    add("$15,000 SSDI beside an idle, able parent", [A(other=15_000, source="social_security_disability", unable=True), A()], [K(3, 1000)], 0)
    add("disabled, $15,000 pension, unable, nothing entered", [A(other=15_000, unable=True, extra={"is_disabled": True})], [K(3, 1000)], 0, unsure=True)
    for v, want in ((0, 0), (0.01, 12_000), (1, 12_000)):
        add(f"SSDI of ${v}, unable", [A(other=v, source="social_security_disability", unable=True)], [K(3, 1000)], want, unsure=True)
        add(f"disability benefits from work of ${v}, unable", [A(other=v, source="disability_benefits", unable=True)], [K(3, 1000)], want, unsure=True)
    add("pension $30,000, no work, able", [A(other=30_000)], [K(3, 1000)], 0)
    add("no income, no work, able", [A()], [K(3, 1000)], 0)
    for unable in (True, False):
        add(f"grandmother of 67 with custody, $18,000 retirement, {'un' * unable}able", [A(age=67, role="custodian", other=18_000, source="social_security_retirement", unable=unable)], [K(3, 1000)], 0, unsure=True)
    add("grandmother of 67 with custody, wages $30,000", [A(30_000, age=67, role="custodian")], [K(3, 1000)], 9_000)
    add("protective services, pension $60,000", [A(other=60_000)], [K(3, 1000, cps=True)], 12_000)
    add("no work, one of two children in protective services, one bill, half each", [A()], [K(3, 500, cps=True), K(3, 500)], 12_000)
    add("wages $30,000, one of two children in protective services, one bill, half each", [P], [K(3, 500, cps=True), K(3, 500)], 9_000)
    add("bill entered for the child alone", [P], [K(3, 1000)], 9_000, "child")
    add("bills per child and for the unit, 3 with $18,000 and 7 with $1,200", [P], [K(3, 1500), K(7, 100)], 13_272, "both")
    add("unit bill $12,000, own bill $6,000 for the child of 3, 7 blank", [P], [K(3, 500, own=True), K(7, 500)], 8_460, "part")
    add("unit bill $12,000, own bill $6,000 for the child of 3, 15 blank", [P], [K(3, 500, own=True), K(15, 500)], 3_000, "part")
    add("unit bill $12,000, 0 entered for the only child", [P], [K(3, 1000, extra={"pre_subsidy_childcare_expenses": 0})], 9_000)
    add("0 entered for the child of 3, own bill $4,800 for the child of 7", [P], [K(3, 0, extra={"pre_subsidy_childcare_expenses": 0}), K(7, 400)], 1_800, "both")
    add("bill below the fee, $2,400", [P], [K(3, 200)], 0)
    add("full-time college, no wages", [A(study="college")], [K(3, 1000)], 12_000)
    add("unmarried, two returns, parent ids, father idle", [P, A()], [K(3, 1000)], 0, returns=2, ids=True)
    add("unmarried, two returns, parent ids, both $15,000", [A(15_000), A(15_000)], [K(3, 1000)], 9_000, returns=2, ids=True)
    for d in (88, 89, 90, 91):
        add(f"{d} days since the job ended, entered", [A(days=d, extra={"nc_scca_activity_continuation_days_elapsed": {f"2026-{m:02d}": d for m in range(1, 13)}})], [K(3, 1000)], 12_000 if d < 90 else 0)
    for m in (19, 20, 21):
        add(f"{m} months of college, entered", [A(study="college", college_months=m, extra={"nc_scca_postsecondary_months_at_determination": {f"2026-{x:02d}": m for x in range(1, 13)}})], [K(3, 1000)], 12_000 if m < 20 else 0)
    for w in (0, 0.01, 1):
        add(f"wages of ${w}", [A(w)], [K(3, 1000)], 12_000 if w else 0)
    for age, want in ((17, 5_460), (18, 0)):
        add(f"protective services, child of {age}", [A()], [K(age, 1000, cps=True)], want)
    for age, want in ((5, 9_600), (6, 3_060), (12, 3_060), (13, 0)):
        add(f"wages $24,000, child of {age}", [A(24_000)], [K(age, 1000)], want)
    for w, want in ((43_279.80, 7_668), (43_280, 0), (43_280.20, 0)):
        add(f"wages ${w:,.2f}, child 3 (income limit $43,280 for two)", [A(w)], [K(3, 1000)], want)
    for total in (20_531.99, 20_532, 20_532.01):
        add(f"children 3 and 7, bill ${total:,.2f} (both rates are $20,532)", [P], [K(3, 1256), K(7, total / 12 - 1256)], min(total, 20_532) - 3_000)
    return out


def neighbours(year):
    A = lambda wages=0, **k: dict(age=33, wages=wages, **k)  # noqa: E731
    K = lambda age, cost, **k: dict(age=age, cost=cost, **k)  # noqa: E731
    return [
        home("bills per child", year, [A(24_000)], [K(4, 800), K(8, 200)], "child"),
        home("the county's finding", year, [A(unable=True, extra={"nc_scca_adult_incapacity": True})], [K(3, 900)]),
        home("couple with ids, both work", year, [A(18_000), A(15_000)], [K(1, 1100), K(9, 300)], ids=True),
        home("disability benefits and protective services", year, [A(other=9_000, source="social_security_disability", unable=True)], [K(2, 700, cps=True)]),
    ]


def all_homes():
    R.seed(10691202612)
    homes = [random_home(year) for year in (2026, 2025) for _ in range(500)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


if __name__ == "__main__":
    import collections

    homes = all_homes()
    print(len(homes), "homes,", sum(h["kind"] == "random" for h in homes), "random")
    for note, n in collections.Counter(h["note"] for h in homes if h["kind"] == "random").most_common():
        print(n, note)
    print(collections.Counter(h["bill"] for h in homes), sum(h["law"] > 0 for h in homes if h["kind"] == "random"))
    for h in homes:
        if h["kind"] != "random":
            print(h["law"], h["want"], h["kind"], "" if h["tells"] else "| bill can't tell")
