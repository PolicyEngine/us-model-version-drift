"""Made-up New Hampshire families and the payment that He-C 6910 gives them. Imports nothing from the model.

Rules: He-C 6910.07(j) family, .07(m), (n), (p), (q) and .16(a) hours, .16(e) and .03(z) school age, .17(e) payment,
.18(a), (e), (f) cost share. Rates: licensed center, Form 2533. Guidelines: HHS, 2025 and 2026."""
import math, random

FPG = {2025: (15650, 5500), 2026: (15960, 5680)}
RATE = {2: (317.26, 245.62, 122.81), 4: (280.0, 216.78, 108.39), 9: (236.25, 182.90, 91.45)}
fpg = lambda size, year: FPG[year][0] + FPG[year][1] * (size - 1)
level = lambda hours: 0 if hours > 30 else 1 if hours > 15 else 2


def law(income, size, hours, kids):
    """Yearly payment. income: countable, a year; hours: a week, all that count; kids: (age, weekly bill)."""
    cents, total = round(income * 100), 0.0
    for month in range(1, 13):
        g = fpg(size, 2025 if month < 7 else 2026) * 100
        share = 0.0 if cents <= g else 5.0 if cents * 100 <= g * 138 else cents / 100 / 12 * 0.07 / 4.33
        for age, bill in kids:
            step = level(hours)
            if age == 9 and step == 0 and month not in (7, 8):
                step = 1
            total += max(min(bill, RATE[age][step]) - share / len(kids), 0) * 52 / 12
    return total


def draw(seed):
    r = random.Random(seed)
    homes = []

    def kids():
        return [(r.choice((2, 4, 4, 9)), r.choice((150, 200, 250, 300, 340))) for _ in range(r.choice((1, 1, 2, 3)))]

    def income(size):
        if r.random() < 0.5:
            limit = fpg(size, r.choice((2025, 2026))) * r.choice((1, 1.38))
            return round(limit + r.uniform(-600, 600), 2)
        return round(r.uniform(9000, 68000), 2)

    def add(kind, people, k, law_income, law_size, law_hours, entered=None):
        homes.append(dict(kind=kind, people=people, kids=k, entered=entered, law=law(law_income, law_size, law_hours, k)))

    def one_dependent(kind, gap, dep_age, own=None, entry=None, partner=False, stepfather=False):
        k, mother = kids(), dep_age + gap
        size = 1 + stepfather + 1 + len(k)
        total = income(size if not partner or r.random() < 0.5 else size - 1)
        s = round(r.uniform(0.1, 0.5) * total, 2)
        if partner and r.random() < 0.5:
            wages, total = total, round(total + s, 2)
        else:
            wages = round(total - s, 2)
        dep = dict(age=dep_age, ss=s, role="dependent")
        if own is not None:
            dep["parent"] = own
        if entry:
            dep[entry[0]] = entry[1]
        people = [dict(age=mother, wages=wages, hours=r.randint(31, 50), role="head")]
        if stepfather:
            w2 = round(wages * r.uniform(0.1, 0.6), 2)
            people[0]["wages"] = round(wages - w2, 2)
            people.append(dict(age=max(19, mother + r.randint(-18, 12)), wages=w2, hours=r.randint(31, 50), role="spouse"))
        people.append(dep)
        add(kind, people, k, wages if partner else round(wages + s, 2), size - 1 if partner else size, 40)

    n = lambda count: range(count)
    for _ in n(860):
        a = r.randint(20, 50); one_dependent("1 partner, gap under 13", r.randint(max(-8, 20 - a), 12), a, partner=True)
    for _ in n(860):
        one_dependent("2 partner, gap 13 to 22", r.randint(13, 22), r.randint(18, 35), partner=True)
    for _ in n(430):
        one_dependent("3a grown child, gap 13 to 22, no own id", r.randint(13, 22), r.randint(18, 30))
    for _ in n(430):
        one_dependent("3b grown child, gap 23 to 40, no own id", r.randint(23, 40), r.randint(18, 25))
    for _ in n(430):
        one_dependent("4a grown child with stepfather, no own id", r.randint(13, 40), r.randint(18, 25), stepfather=True)
    for _ in n(430):
        one_dependent("4b grown child with stepfather, own id", r.randint(13, 40), r.randint(18, 25), own="mother", stepfather=True)

    def workers(kind, extra, entered=False, count=0):
        for _ in n(count):
            k, two = kids(), r.random() < 0.4
            total = income(1 + two + len(k))
            w = r.choice((r.randint(1, 45), r.randint(1, 45), r.randint(1, 44) + 0.5))
            more, flags = extra(w)
            people = [dict(age=r.randint(24, 45), wages=total, hours=w, role="head", **flags)]
            if two:
                w2 = round(total * r.uniform(0.2, 0.7), 2)
                people[0]["wages"] = round(total - w2, 2)
                people.append(dict(age=r.randint(24, 45), wages=w2, hours=r.randint(46, 60), role="spouse"))
            hours = min(math.ceil(w) + more, 45 if two else 200)
            add(kind, people, k, total, 1 + two + len(k), hours, entered=hours if entered else None)

    def train(w):
        t = r.randint(3, 25)
        return t, ({"student": True} if t >= 12 and r.random() < 0.5 else {})

    workers("5 work", lambda w: (0, {}), count=860)
    workers("6 training", train, count=850)
    workers("7 commute", lambda w: (r.randint(1, r.randint(3, 7)), {}), count=850)
    assert len(homes) == 6000
    # Further kinds, not part of the 6,000.
    for _ in n(400):
        one_dependent("8 grown child, gap 13 to 40, own id", r.randint(13, 40), r.randint(18, 25), own="mother")
    for _ in n(400):
        one_dependent("9 partner, gap 23 to 35, no entry", r.randint(23, 35), r.randint(18, 30), partner=True)
    for _ in n(400):
        one_dependent("10 partner with an entry, gap 13 to 35", r.randint(13, 35), r.randint(18, 30), partner=True,
                      **r.choice((dict(own="elsewhere"), dict(entry=("partner", True)), dict(entry=("related", False)))))
    workers("11 night work with as much rest", lambda w: (min(math.ceil(w), 60), {}), count=400)
    workers("12 looking for work or housing", lambda w: (r.randint(3, 25), {}), count=400)
    workers("13 entered hours: work, training, commute", lambda w: r.choice(((0, {}), train(w), (r.randint(1, 5), {}))), entered=True, count=800)
    return homes


def situation(homes):
    s = {name: {} for name in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    for i, home in enumerate(homes, 1):
        names, filers, base = [], [], i * 10
        for j, person in enumerate(home["people"]):
            name = f"p{i}_{j}"
            out = dict(age={2026: person["age"]}, person_id={2026: base + 1 + j}, employment_income={2026: person.get("wages", 0)},
                       weekly_hours_worked_before_lsr={2026: person.get("hours", 0)}, social_security={2026: person.get("ss", 0)},
                       is_tax_unit_dependent={2026: person["role"] == "dependent"}, is_tax_unit_head={2026: person["role"] == "head"},
                       is_tax_unit_spouse={2026: person["role"] == "spouse"}, is_full_time_student={2026: person.get("student", False)},
                       parent_1_id={2026: {"mother": base + 1, "elsewhere": base + 8}.get(person.get("parent"), 0)},
                       is_unmarried_partner_of_household_head={2026: person.get("partner", False)}, is_related_to_head_or_spouse={2026: person.get("related", True)})
            s["people"][name] = out
            names.append(name)
            if person["role"] == "dependent":
                s["marital_units"][f"m{name}"] = {"members": [name]}
            else:
                filers.append(name)
        s["marital_units"][f"m{i}"] = {"members": filers}
        both = len(filers) == 2 and len(home["people"]) == 2  # two parents; a stepfather isn't named
        for j, (age, bill) in enumerate(home["kids"]):
            name = f"k{i}_{j}"
            s["people"][name] = dict(age={2026: age}, person_id={2026: base + 5 + j if j < 3 else 0}, is_tax_unit_dependent={2026: True}, is_tax_unit_head={2026: False},
                                     is_tax_unit_spouse={2026: False}, employment_income={2026: 0}, weekly_hours_worked_before_lsr={2026: 0},
                                     pre_subsidy_childcare_expenses={2026: bill * 52}, parent_1_id={2026: base + 1}, parent_2_id={2026: base + 2 if both else base + 9})
            s["marital_units"][f"m{name}"] = {"members": [name]}
            names.append(name)
        spm = {"members": names}
        if home["entered"] is not None:
            spm["nh_ccap_authorized_activity_hours"] = {f"2026-{m:02d}": home["entered"] for m in range(1, 13)}
        s["tax_units"][f"t{i}"], s["families"][f"f{i}"], s["spm_units"][f"s{i}"] = {"members": names}, {"members": names}, spm
        s["households"][f"h{i}"] = {"members": names, "state_code": {2026: "NH"}}
    return s
