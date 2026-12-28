"""Made-up South Carolina homes for 2025 and 2026 and the scholarship by hand from the state's printed papers. Imports nothing from the model."""
import random

# Printed fee scales: highest monthly income of each band ($0, $6, $11, $14, $17, $20 a week) by family size; the last one is also the 85% limit.
SCALE = {
    2024: {1: [1883, 2230, 2577, 2924, 3271, 3616], 2: [2555, 2990, 3425, 3860, 4295, 4729], 3: [3228, 3751, 4274, 4797, 5320, 5841],
           4: [3900, 4511, 5122, 5733, 6344, 6954], 5: [4573, 5272, 5971, 6670, 7369, 8066], 6: [5245, 6032, 6819, 7606, 8393, 9179]},
    2025: {1: [1956, 2321, 2685, 3049, 3413, 3777], 2: [2644, 3103, 3562, 4021, 4480, 4939], 3: [3331, 3885, 4439, 4993, 5547, 6101],
           4: [4019, 4668, 5317, 5966, 6615, 7263], 5: [4706, 5450, 6194, 6938, 7682, 8426], 6: [5394, 6233, 7072, 7911, 8750, 9588]},
    2026: {1: [1995, 2380, 2766, 3151, 3537, 3922], 2: [2705, 3190, 3675, 4160, 4644, 5129], 3: [3415, 3999, 4583, 5167, 5751, 6335],
           4: [4125, 4809, 5493, 6176, 6860, 7543], 5: [4835, 5618, 6400, 7183, 7965, 8748], 6: [5545, 6427, 7309, 8191, 9073, 9955]},
}
FEES = [0, 6, 11, 14, 17, 20]
ENTER = {1: 30450, 2: 39820, 3: 49189, 4: 58559, 5: 67928, 6: 77297}  # from October 2026, a year
LEAVE = {1: 47060, 2: 61540, 3: 76020, 4: 90500, 5: 104979, 6: 119459}
WAGES, BUSINESS = ["employment_income"], ["self_employment_income", "farm_operations_income"]
OTHER = ["child_support_received", "social_security", "pension_income", "veterans_benefits"]


def cents(person, applicants, name):
    get = lambda v: round(person.get(v, 0) * 100)
    minor = person["age"] < 18 or (person.get("is_in_secondary_school") and person["age"] < 21)
    earned = sum(map(get, WAGES)) + max(0, sum(map(get, BUSINESS)))
    if minor and name not in applicants:
        earned = 0  # the pay of a child in the family is left out
    return earned + sum(map(get, OTHER))


def law(home):
    if "by_hand" in home:
        return float(home["by_hand"])
    people, facts, year = home["people"], home["facts"], home["year"]
    applicants, family = facts["applicants"], facts["family"]
    income = max(0, sum(cents(people[n], applicants, n) for n in family))
    works = all(people[n].get("weekly_hours_worked", 0) >= 15 or people[n].get("is_full_time_student") or people[n].get("is_disabled") for n in applicants)
    foster, category = facts.get("foster"), facts.get("category")
    tested, size = (cents(people[foster], applicants, foster), 1) if foster else (income, len(family))
    bill, total = home["bill"] / 12, 0.0
    for month in range(1, 13):
        scale = SCALE[year if month >= 10 else year - 1]
        if (year, month) >= (2026, 10):
            passes = tested <= 100 * (ENTER if home.get("new") and month >= 10 else LEAVE)[size]
        else:
            passes = tested <= 100 * 12 * scale[size][5]
        if category == "NO_INCOME_TEST":
            passes = True
        if not passes or not (works or foster or category):
            continue
        fee = 0.0
        if not (foster or category):
            band = sum(income > 1200 * top for top in scale[len(family)][:5])
            fee = min(FEES[band] * len(facts["in_care"]) * 52 / 12, 0.02 * income / 1200)
        total += max(0.0, bill - fee)
    return round(total, 2)


def base_home(year, kind, bill):
    return {"year": year, "kind": kind, "bill": bill, "people": {}, "tax_units": [], "facts": {}}


def money(r, low, high):  # whole $10 a month, so that no income stands between two printed bands
    return 120 * r.randint(low // 120, high // 120)


def children(r, home, care=None, older=None):
    people, in_care = home["people"], []
    for i in range(care or r.choice([1, 1, 1, 2, 2])):
        people[f"kid{i}"] = {"age": r.randint(0, 12), "is_tax_unit_dependent": True, "childcare_hours_per_week": 40}
        in_care.append(f"kid{i}")
    for i in range(r.choice([0, 0, 0, 1, 2]) if older is None else older):
        people[f"older{i}"] = {"age": r.randint(6, 15), "is_tax_unit_dependent": True}
    home["bill"] = 12 * 10 * r.randint(20, 50) * len(in_care)
    return in_care


def parents(r, home, couple=None, low=0, high=84000):
    couple = r.random() < 0.45 if couple is None else couple
    total, names = money(r, low, high), ["parent"] + ["second"] * couple
    share = r.choice([0, 0.25, 0.5]) if couple else 0
    second = 120 * int(total * share // 120)
    for name, pay in zip(names, [total - second, second]):
        hours = r.choice([40, 40, 40, 40, 30, 20, 15, 14, 0]) if pay else r.choice([0, 0, 20])
        home["people"][name] = {"age": r.randint(23, 50), "employment_income": pay, "weekly_hours_worked": hours, "own_children_in_household": 1}
    return names


def ordinary(r, year):
    home = base_home(year, "ordinary", 0)
    names = parents(r, home)
    care = children(r, home)
    first = home["people"]["parent"]
    if r.random() < 0.2:
        first["child_support_received"] = money(r, 600, 7200)
    if r.random() < 0.08:
        first["social_security"] = money(r, 2400, 18000)
    if r.random() < 0.1:
        first["self_employment_income"] = money(r, 600, 24000)
    home["tax_units"] = [list(home["people"])]
    home["facts"] = {"applicants": names, "family": list(home["people"]), "in_care": care}
    return home


def new_family(r, year):
    home = ordinary(r, year)
    home.update(kind="new since October", new=True)
    return home


def minor_pay(r, year):
    home = ordinary(r, year)
    pupil = r.random() < 0.3
    home["kind"] = "pupil of 18 to 20 with pay" if pupil else "child under 18 with pay"
    teen = {"age": r.randint(18, 20) if pupil else r.randint(14, 17), "is_tax_unit_dependent": True, "employment_income": money(r, 600, 9000), "weekly_hours_worked": 12}
    if pupil:
        teen["is_in_secondary_school"] = True
    home["people"]["teen"] = teen
    home["tax_units"][0].append("teen")
    home["facts"]["family"].append("teen")
    return home


def loss(r, year):
    home = ordinary(r, year)
    home["kind"] = "business loss"
    home["people"]["parent"][r.choice(BUSINESS)] = -money(r, 1200, 24000)
    return home


def other_adult(r, year):
    home = ordinary(r, year)
    entered = r.random() < 0.6
    home["kind"] = "adult outside the family, " + ("entered" if entered else "not entered")
    home["people"]["adult"] = {"age": r.choice([18, 19, 20, 21, 30, 48, 60]), "employment_income": money(r, 0, 42000), "weekly_hours_worked": r.choice([0, 20, 40])}
    if entered:
        home["people"]["adult"]["sc_ccap_is_outside_family"] = True
    home["tax_units"].append(["adult"])
    return home


def claimed(r, year):
    """A parent of 18 to 23 on the return of a grandparent (sometimes two), who isn't in the family."""
    home = base_home(year, "", 0)
    entered, people = r.random() < 0.65, home["people"]
    home["kind"] = "young parent on a grandparent's return, " + ("entered" if entered else "not entered")
    elders = ["grandparent"] + ["second_grandparent"] * (r.random() < 0.35)
    for i, name in enumerate(elders):
        people[name] = {"age": r.randint(38, 62), "employment_income": money(r, 0, 48000), "weekly_hours_worked": r.choice([40, 40, 40, 20, 0])}
        if entered:
            people[name]["sc_ccap_is_outside_family"] = True
    pupil = r.random() < 0.5
    age = r.randint(18, 20) if pupil else r.randint(18, 23)
    people["parent"] = {"age": age, "is_tax_unit_dependent": True, "employment_income": money(r, 0, 24000), "weekly_hours_worked": r.choice([0, 10, 14, 15, 20, 40]),
                        "own_children_in_household": 1, "is_full_time_student": pupil, "is_in_secondary_school": pupil and age < 20}
    care = children(r, home, older=0)
    home["tax_units"] = [list(people)]
    home["facts"] = {"applicants": ["parent"], "family": ["parent", *care], "in_care": care}
    return home


def foster(r, year):
    home = base_home(year, "foster child", 0)
    names = parents(r, home, high=96000)
    care = children(r, home, care=1, older=0)
    kid = home["people"]["kid0"]
    kid["is_in_foster_care"] = "all year"
    if r.random() < 0.6:
        kid[r.choice(["social_security", "pension_income", "veterans_benefits"])] = money(r, 2400, 54000)
        home["kind"] = "foster child with an income"
    home["new"] = r.random() < 0.3
    home["tax_units"] = [list(home["people"])]
    home["facts"] = {"applicants": names, "family": list(home["people"]), "in_care": care, "foster": "kid0"}
    return home


def protective(r, year):
    home = ordinary(r, year)
    category = r.choice(["INCOME_TESTED", "NO_INCOME_TEST"])
    home.update(kind=f"protective services, {category}", new=r.random() < 0.5, category=category)
    home["people"]["kid0"]["receives_or_needs_protective_services"] = True
    home["facts"]["category"] = category
    return home


MIX = [(ordinary, 40), (new_family, 10), (minor_pay, 9), (loss, 6), (other_adult, 11), (claimed, 11), (foster, 8), (protective, 5)]


def drawn(count, seed):
    r = random.Random(seed)
    makers, weights = zip(*MIX)
    homes = []
    for i in range(count):
        home = r.choices(makers, weights)[0](r, 2025 + i % 2)
        if len(home["facts"]["family"]) <= 6 and len(home["people"]) <= 8:
            homes.append(home)
    return homes


def named():
    """Homes at a limit and one step on either side, and the homes that the texts name."""
    homes = []

    def one(label, year, people, tax, facts, new=False, category=None, bill=6000):
        home = {"year": year, "kind": label, "bill": bill, "people": people, "tax_units": tax, "facts": facts, "new": new}
        if category:
            home["category"] = category
        homes.append(home)

    adult = lambda pay, hours=40, age=35, **more: {"age": age, "employment_income": pay, "weekly_hours_worked": hours, "own_children_in_household": 1, **more}
    kid = lambda age=4, **more: {"age": age, "is_tax_unit_dependent": True, "childcare_hours_per_week": 40, **more}

    def two(label, year, parent, child=None, **more):
        child = child or kid()
        facts = {"applicants": ["parent"], "family": ["parent", "kid0"], "in_care": ["kid0"]}
        if child.get("is_in_foster_care"):
            facts["foster"] = "kid0"
        if more.get("category"):
            facts["category"] = more["category"]
        one(label, year, {"parent": parent, "kid0": child}, [["parent", "kid0"]], facts, **more)

    for amount in (43391, 43392, 43392.02, 43392.03, 43393, 43404, 45323, 45323.55, 45323.56, 45323.57, 45324, 45336):
        for year in (2025, 2026):
            two(f"foster child, pension {amount:,.2f}, caregiver $12,000 and 20 hours", year, adult(12000, 20), kid(is_in_foster_care="all year", pension_income=amount))
    for new, amounts in ((False, (47060, 47060.01)), (True, (30450, 30450.01))):
        for amount in amounts:
            two(f"foster child, pension {amount:,.2f}, {'new' if new else 'continuing'}", 2026, adult(12000, 20), kid(is_in_foster_care="all year", pension_income=amount), new=new)

    def grand(label, year, age, pay, hours, student, entered, elder_pay, elder_age, elder_hours=40, tax=None, **extra):
        people = {"grandparent": {"age": elder_age, "employment_income": elder_pay, "weekly_hours_worked": elder_hours, **({"sc_ccap_is_outside_family": True} if entered else {})},
                  "parent": adult(pay, hours, age, is_tax_unit_dependent=True, is_full_time_student=student, is_in_secondary_school=student and age < 20, **extra), "kid0": kid(1)}
        one(label + (", entered" if entered else ", not entered"), year, people, [list(people)], {"applicants": ["parent"], "family": ["parent", "kid0"], "in_care": ["kid0"]})

    for entered in (True, False):
        for year in (2025, 2026):
            grand("pupil of 18, $3,800 and 10 hours, grandparent of 40 with $25,000", year, 18, 3800, 10, True, entered, 25000, 40)
            grand("student of 19, $8,000, grandmother with $30,000", year, 19, 8000, 10, True, entered, 30000, 45)
            for hours in (14, 14.99, 15, 16):
                grand(f"parent of 19, $8,000 and {hours} hours, no student", year, 19, 8000, hours, False, entered, 30000, 45)
            grand("parent of 23, $18,000 and 40 hours", year, 23, 18000, 40, False, entered, 30000, 50)
            grand("disabled parent of 25 without work", year, 25, 0, 0, False, entered, 30000, 50, is_disabled=True)
    for age in (17, 18):
        for year in (2025, 2026):
            two(f"parent $72,000 with a teenager of {age} who earns $3,000", year, adult(72000))
            home = homes[-1]
            home["people"]["teen"] = {"age": age, "is_tax_unit_dependent": True, "employment_income": 3000, "weekly_hours_worked": 10}
            home["tax_units"][0].append("teen"); home["facts"]["family"].append("teen")
    for age in (20, 21):
        two(f"parent $72,000 with a pupil of {age} who earns $3,000", 2026, adult(72000))
        home = homes[-1]
        home["people"]["teen"] = {"age": age, "is_tax_unit_dependent": True, "employment_income": 3000, "weekly_hours_worked": 10, "is_in_secondary_school": True}
        home["tax_units"][0].append("teen"); home["facts"]["family"].append("teen")
    for amount in (40000, 60000, 61540, 61540.01):
        two(f"parent {amount:,.2f}, continuing", 2026, adult(amount))
    for amount in (39820, 39820.01, 60000):
        two(f"parent {amount:,.2f}, new", 2026, adult(amount), new=True)
    two("wages 37,820 and support 2,000, new", 2026, adult(37820, child_support_received=2000), new=True)
    for pay in (68000, 62000, 50000):
        two(f"wages {pay:,}, business loss 8,000", 2026, adult(pay, self_employment_income=-8000))
    two("wages 50,000, profit 8,000", 2026, adult(50000, self_employment_income=8000))
    for amount in (56736, 56748, 59268, 59280):
        for year in (2025, 2026):
            two(f"parent {amount:,}, at the 85% limit by the month", year, adult(amount))
    two("foster child without income, caregiver 75,000", 2026, adult(75000), kid(is_in_foster_care="all year"))
    two("open treatment case, parent 75,000", 2026, adult(75000), kid(receives_or_needs_protective_services=True), category="NO_INCOME_TEST", new=True)
    two("special needs, parent 60,000, new", 2026, adult(60000), kid(receives_or_needs_protective_services=True), category="INCOME_TESTED", new=True)
    for entered in (True, False):
        for label, pay, other, other_age in (("grown child of 20 with 26,000, parent 34,000", 34000, 26000, 20), ("mother of 20 with 28,000, her mother with 30,000", 28000, 30000, 48)):
            people = {"parent": adult(pay, age=20 if other_age == 48 else 35), "kid0": kid(), "adult": {"age": other_age, "employment_income": other, "weekly_hours_worked": 40, **({"sc_ccap_is_outside_family": True} if entered else {})}}
            one(label + (", entered, new" if entered else ", not entered, new"), 2026, people, [["parent", "kid0"], ["adult"]], {"applicants": ["parent"], "family": ["parent", "kid0"], "in_care": ["kid0"]}, new=True)
    for amount in (119459, 119459.01):
        people = {"parent": adult(amount), "kid0": kid(), **{f"older{i}": {"age": 13 + i, "is_tax_unit_dependent": True} for i in range(4)}}
        one(f"six people, {amount:,.2f}", 2026, people, [list(people)], {"applicants": ["parent"], "family": list(people), "in_care": ["kid0"]})
    # Homes whose lawful amount is worked out in the texts, because the entries don't settle it.
    def hand(label, by_hand, people, care, **more):
        one(label, 2026, people, [list(people)], {"applicants": ["parent"], "family": list(people), "in_care": care}, **more)
        homes[-1]["by_hand"] = by_hand

    for counted in (0, 1):
        mother = {"age": 16, "is_tax_unit_dependent": True, "employment_income": 6000, "weekly_hours_worked": 10, "own_children_in_household": counted}
        hand(f"mother of 16 with 6,000, her mother with 72,000, own children entered: {counted}", 0, {"parent": adult(72000), "teen": mother, "kid0": kid(1)}, ["kid0"])
    pupil = {"age": 20, "is_tax_unit_dependent": True, "employment_income": 5000, "weekly_hours_worked": 6, "is_in_secondary_school": True}
    hand("pupil of 20 with 5,000 beside an adult with 71,800; law for a sibling", 4960, {"parent": adult(71800, age=38), "teen": pupil, "kid0": kid(2)}, ["kid0"])
    for tested in (True, False):
        first = kid(4, is_in_foster_care="all year", **({"receives_or_needs_protective_services": True} if tested else {}))
        people = {"parent": adult(50000), "kid0": first, "kid1": kid(6)}
        hand("foster child and another child in care, 50,000, new" + (", INCOME_TESTED; law if joint" if tested else ""), 4500 if tested else 6000, people, ["kid0", "kid1"], new=True, category="INCOME_TESTED" if tested else None)
    hand("foster child from October with a pension of 35,000, new, caregiver 25,000", 0, {"parent": adult(25000), "kid0": kid(is_in_foster_care="from October", pension_income=35000)}, ["kid0"], new=True)
    return homes


def elsewhere(homes):
    """Some of the drawn homes again, placed in other states, so that every simulation holds more than one state."""
    copies = []
    for number, home in enumerate(homes[:240]):
        if number % 3 == 0:
            copy = {**home, "state": ("GA", "NC", "CA", "TX", "NY")[number // 3 % 5], "kind": "another state"}
            copies.append(copy)
    return copies

if __name__ == "__main__":
    for home in named():
        print(f"{law(home):9.2f}  {home['year']}  {home['kind']}")
    some = drawn(1400, 281226)
    print(len(some), "drawn")
