"""Made-up Oklahoma homes for 2025 and 2026: ordinary ones first, then homes with a rare entry, then homes with a name. No survey data."""
import random

from ok_law import law

WAGES, SELF, PREM = "employment_income_before_lsr", "self_employment_income_before_lsr", "pre_tax_health_insurance_premiums"
OTHER = ["social_security_survivors", "unemployment_compensation", "veterans_benefits", "workers_compensation", "alimony_income"]
ID = {"parent": 1, "parent2": 2, "claimant": 3, "claimant2": 4, "sibling": 5, "sibling2": 6, "granny": 7}


def home(kind, note, year, facts, parents, child_age=9, ages=(11, 6), alone=0, tanf=None, granny=False, unsure=False):
    """One home. parents: a list of the model's entries for each parent (or for the disabled adult and the spouse)."""
    people = {}
    for name, entries in zip(("parent", "parent2"), parents):
        people[name] = {"age": 41 if name == "parent" else 39, "person_id": ID[name], **entries}
    link = {"parent_1_id": 1, **({"parent_2_id": 2} if len(parents) == 2 else {})}
    if facts["who"] in ("child", "alone"):
        for name in ("claimant", "claimant2")[: facts.get("disabled", 1)]:
            people[name] = {"age": child_age, "person_id": ID[name], "meets_ssi_disability_criteria": True, **link}
    for name, age in zip(("sibling", "sibling2"), ages[: facts.get("siblings", 0) + facts.get("plain_children", 0)]):
        people[name] = {"age": age, "person_id": ID[name], **link}
    if granny:
        people["granny"] = {"age": 70, "person_id": 7, "social_security_retirement": granny}
    h = {"kind": kind, "note": note, "year": year, "facts": facts, "people": people, "couple": len(parents) == 2, "alone": ["sibling", "sibling2"][:alone], "tanf": tanf, "unsure": unsure}
    h["law"] = law(h)
    return h


def parent(wages=0, own=0, other=(), support=0, premiums=0):
    """The model's entries and the facts of one parent."""
    e = {}
    if wages: e[WAGES] = wages
    if own: e[SELF] = own
    if premiums: e[PREM] = premiums
    if support: e["child_support_expense"] = support
    for name, amount in other: e[name] = amount
    return e, {"wages": wages, "self": own, "other": [a for _, a in other], "support": support, "premiums": premiums}


def draw(r, i):
    year = 2025 if i % 4 == 3 else 2026
    kind = r.choices(["wages", "one source", "two sources", "two parents, wages", "two parents, a source", "support", "adult", "no disabled child", "grandmother"], [22, 22, 8, 14, 12, 6, 7, 4, 5])[0]
    amount = lambda lo, hi: r.randrange(lo, hi) if r.random() < 0.6 else 12 * r.randrange(lo // 12, hi // 12)  # noqa: E731
    wages = lambda: amount(9_000, 47_000)  # noqa: E731
    prem = lambda: amount(300, 4_000) if r.random() < 0.2 else 0  # noqa: E731
    source = lambda n: [(name, amount(300, 12_000)) for name in r.sample(OTHER, n)]  # noqa: E731
    if kind == "wages" or kind == "grandmother":
        ps = [parent(wages(), premiums=prem())]
    elif kind == "one source":
        ps = [parent(wages(), own=amount(300, 14_000), premiums=prem())] if r.random() < 0.45 else [parent(wages(), other=source(1), premiums=prem())]
    elif kind == "two sources":
        ps = [parent(wages(), own=amount(300, 9_000), other=source(1))] if r.random() < 0.5 else [parent(wages(), other=source(2))]
    elif kind == "two parents, wages":
        ps = [parent(wages(), premiums=prem()), parent(amount(3_000, 30_000))]
    elif kind == "two parents, a source":
        ps = [parent(wages(), premiums=prem()), parent(0, other=source(1)) if r.random() < 0.6 else parent(0, own=amount(1_000, 25_000))]
    elif kind == "support":
        ps = [parent(wages(), other=source(1) if r.random() < 0.5 else (), support=amount(600, 9_000))]
    elif kind == "adult":
        ps = [parent(), parent(wages(), premiums=prem(), other=source(1) if r.random() < 0.3 else ())]
    else:
        ps = [parent(wages(), own=amount(300, 9_000))]
    siblings = r.choice([0, 0, 0, 1, 1, 2]) if year == 2026 else 0
    who = {"adult": "adult", "no disabled child": "none"}.get(kind, "child")
    facts = {"who": who, "people": [f for _, f in ps][1 if who == "adult" else 0:], "siblings": siblings}
    if who == "none":
        facts.update(siblings=0, plain_children=1 + r.randrange(2))
    elif who == "child" and r.random() < 0.08:
        facts["disabled"] = 2
    entries = [e for e, _ in ps]
    if who == "adult":
        entries[0] = {"meets_ssi_disability_criteria": True}
    return home("random", kind, year, facts, entries, child_age=r.randrange(1, 18), ages=(r.randrange(1, 18), r.randrange(1, 18)), granny=amount(6_000, 20_000) if kind == "grandmother" else False)


def rare(r, i):
    """Homes with an entry of a calculated variable: SSI's own totals by month, or a sibling's TANF."""
    year = 2026
    sort = ["premiums", "unrounded", "rising", "one month", "unearned", "unearned one month", "january", "year", "tanf year", "tanf months"][i % 10]
    w = 12 * r.randrange(1_900, 3_300)
    late = lambda values: {f"{year}-{m + 1:02d}": values[m] for m in range(1, 12)}  # noqa: E731
    if sort == "premiums":
        p = 12 * r.randrange(20, 300)
        e, f = parent(w, premiums=p)
        e["ssi_earned_income"] = late([(w - p) // 12] * 12)
    elif sort == "unrounded":
        w += r.choice([3, 6, 9])
        e, f = parent(w)
        e["ssi_earned_income"] = late([w / 12] * 12)
    elif sort in ("rising", "one month"):
        step = r.randrange(5, 60)
        months = [w // 12 + step * (2 * m - 11) for m in range(12)] if sort == "rising" else [w // 12] * 12
        if sort == "one month":
            k = r.randrange(1, 12)
            months[k] += r.randrange(-400, 400)
            w = sum(months)
        e, f = parent(w)
        f["by_month"] = months
        e["ssi_earned_income"] = {f"{year}-{m + 1:02d}": months[m] for m in (range(12) if sort == "rising" else [k])}
    elif sort in ("unearned", "unearned one month"):
        s = r.randrange(1_200, 12_000)
        e, f = parent(w, other=[("social_security_survivors", s)])
        if sort == "unearned":
            e["ssi_unearned_income"] = late([s / 12] * 12)
        else:
            e["ssi_unearned_income"] = {f"{year}-07": s / 12}
    elif sort in ("january", "year"):
        e, f = parent(w)
        e["ssi_earned_income"] = {f"{year}-01": w} if sort == "january" else w
    else:
        e, f = parent(w)
        months = range(1, 13) if sort == "tanf year" else sorted(r.sample(range(1, 13), r.randrange(1, 12)))
        tanf = 12 * r.randrange(50, 300) if sort == "tanf year" else {f"{year}-{m:02d}": 150 if m in months else 0 for m in range(1, 13)}
        return home("rare", sort, year, {"who": "child", "people": [f], "siblings": 1, "on_tanf": 1, "tanf_months": list(months)}, [e], alone=1, tanf=tanf, ages=(r.randrange(1, 18), 3))
    return home("rare", sort, year, {"who": "child", "people": [f], "siblings": 0}, [e])


def named():
    out = []

    def add(name, parents, year=2026, **k):
        extra = {x: k.pop(x) for x in ("siblings", "on_tanf", "tanf_months", "disabled") if x in k}
        who = k.pop("who", "child")
        entries = [{**e, **k.get("enter", {})} if n == 0 else e for n, (e, _) in enumerate(parents)]
        facts = [dict(f) for _, f in parents]
        facts[0].update(k.pop("truth", {}))
        k.pop("enter", None)
        if who == "adult":
            entries, facts = [{"meets_ssi_disability_criteria": True}, *entries], facts
        out.append(home(name, "named", year, {"who": who, "people": facts, **extra}, entries, **k))

    ss = lambda x: [("social_security_survivors", x)]  # noqa: E731
    late = lambda x: {"ssi_earned_income": {f"2026-{m:02d}": x for m in range(2, 13)}}  # noqa: E731
    rising = [2_300 + 75 * m for m in range(12)]
    add("premiums 960, 2,620 entered for February to December", [parent(32_400, premiums=960)], enter=late(2_620))
    add("wages 32,406, 2,700.50 entered for February to December", [parent(32_406)], enter=late(2_700.5))
    add("wages 32,550, each month entered, 2,300 to 3,125", [parent(32_550)], enter={"ssi_earned_income": {f"2026-{m + 1:02d}": x for m, x in enumerate(rising)}}, truth={"by_month": rising})
    add("wages 32,400 entered for the year, 2,600 for July and 2,800 for August", [parent(32_400)], enter={"ssi_earned_income": {"2026": 32_400, "2026-07": 2_600, "2026-08": 2_800}}, truth={"by_month": [2_700] * 6 + [2_600, 2_800] + [2_700] * 4})
    add("Social Security 7,206, 600.25 entered for July", [parent(24_000, other=ss(7_206))], enter={"ssi_unearned_income": {"2026-07": 600.25}}, truth={"other_by_month": [600.5] * 6 + [600.25] + [600.5] * 5}, unsure=True)
    add("wages 33,600", [parent(33_600)])
    add("wages 28,800, self-employment 5,000", [parent(28_800, own=5_000)])
    add("wages 28,800, Social Security 7,206", [parent(28_800, other=ss(7_206))])
    add("the same, support paid 6,960", [parent(28_800, other=ss(7_206), support=6_960)])
    add("two parents, wages 30,000, unemployment benefits 9,500", [parent(30_000), parent(other=[("unemployment_compensation", 9_500)])])
    add("wages 45,600, self-employment 4,000", [parent(45_600, own=4_000)])
    add("wages 31,200, sibling of 17 alone in a unit, TANF 1,200", [parent(31_200)], siblings=1, on_tanf=1, alone=1, tanf=1_200, ages=(17, 3))
    add("disabled adult, spouse 19,200, child alone in a unit, TANF 1,200", [parent(19_200)], who="adult", siblings=1, on_tanf=1, alone=1, tanf=1_200)
    add("wages 32,412, sibling of 4 alone, TANF 104 for the year, paid in July only", [parent(32_412)], siblings=1, on_tanf=1, alone=1, tanf=104, tanf_months=[7], ages=(4, 3), unsure=True)
    for own in (1_205.88, 1_206, 1_206.12):
        add(f"limit: wages 33,600, self-employment {own:,}", [parent(33_600, own=own)])
    for x in (7_205.88, 7_206, 7_206.12):
        add(f"limit: wages 28,800, Social Security {x:,}", [parent(28_800, other=ss(x))])
        add(f"limit: the same, support paid 6,960, {x:,}", [parent(28_800, other=ss(x), support=6_960)])
    for pay in (0, 0.01, 100):
        add(f"limit: wages 31,200, sibling alone, TANF {pay} each month", [parent(31_200)], siblings=1, on_tanf=int(pay > 0), alone=1, tanf={f"2026-{m:02d}": pay for m in range(1, 13)})
    add("wages 33,600, claimant of 17", [parent(33_600)], child_age=17)
    add("wages 33,600, claimant of 18", [parent(33_600)], who="alone", child_age=18)
    add("wages 33,600, business loss 1,206", [parent(33_600, own=-1_206)], unsure=True)
    add("two disabled children, wages 45,600, self-employment 5,000", [parent(45_600, own=5_000)], disabled=2)
    add("wages 38,400, self-employment 5,000, one well sibling", [parent(38_400, own=5_000)], siblings=1)
    return out


def neighbours(year):
    ok = home("ok neighbour", "", year, {"who": "child", "people": [{}]}, [{WAGES: 26_406, "social_security_survivors": 4_206}])
    tx = home("tx neighbour", "", year, {"who": "child", "people": [{}, {}]}, [{WAGES: 30_606}, {SELF: 7_001}])
    tx["state"] = "TX"
    return [ok, tx]


def all_homes():
    r = random.Random(13162)
    homes = [draw(r, i) for i in range(800)] + [rare(r, i) for i in range(120)] + named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes


if __name__ == "__main__":
    for h in all_homes():
        if h["kind"] not in ("random", "rare"):
            print(f"{h['kind']:80s} SSI {h['law'][0]:9.2f} supplement {h['law'][1]:7.2f}")
