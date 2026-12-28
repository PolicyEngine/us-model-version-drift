"""Made-up Pennsylvania homes: what is true, what is entered, and the lawful answer. Nothing here reads the model."""
import random

import pa_law

R = random.Random(20261228_13571)
PENSION, SS, WAGE = "taxable_private_pension_income", "social_security_retirement", "employment_income"
SAVE, COST, CARE = "bank_account_assets", "other_medical_expenses", "pa_ssp_care_home"
NAME = {"PC": "PERSONAL_CARE", "DC": "DOMICILIARY_CARE", "home": "NONE"}
EXPENSES = "medicaid_medically_needy_medical_expenses"


def fact(unearned=0, wage=0, savings=0, costs=0, owes_other=False, older=True):
    return dict(unearned=unearned, wage=wage, savings=savings, costs=costs, owes_other=owes_other, older=older)


def places(kind, since):
    """13 places. since: 0 = lived there before the December, 1 = moved in January, ..., 12."""
    return ["home" if kind == "home" or m < since else kind for m in range(13)]


def care_entry(kind, since, entered, year):
    """What somebody enters: only the months in the home, and the month before if `entered`."""
    if kind == "home":
        return None
    before = f"{year - 1}-12" if since <= 1 else f"{year}-{since - 1:02d}"
    if since <= 1:
        return {str(year): NAME[kind], **({before: NAME[kind] if since == 0 else "NONE"} if entered else {})}
    return {**({before: "NONE"} if entered else {}), **{f"{year}-{m:02d}": NAME[kind] for m in range(since, 13)}}


def entries(p, age, style, care, year):
    e = {"age": age}
    if style == "ss":
        first = min(p["unearned"], p.get("ss", p["unearned"]))
        e[SS] = round(first * 12, 2)
        if p["unearned"] > first:
            e[PENSION] = round((p["unearned"] - first) * 12, 2)
    elif p["unearned"]:
        e[PENSION] = round(p["unearned"] * 12, 2)
    if style == "wage":
        e[WAGE] = round(p["wage"] * 12, 2)
    if p["savings"]:
        e[SAVE] = p["savings"]
    if p["costs"]:
        e[COST] = round(p["costs"] * 12, 2)
    if care is not None:
        e[CARE] = care
    return e


def home(kind, note, year, people, facts=None, moves=None, state="PA", law=None, unsure=False, **more):
    couple = len(people) == 2 and more.pop("married", True)
    h = dict(kind=kind, note=note, year=year, people=people, couple=couple, state=state, unsure=unsure, facts=facts, law=law, **more)
    if law is None and facts is not None:
        h["law"] = pa_law.year_answer(facts, [places(*m) for m in moves], year)
    return h


def income():
    """Up to $3,000 a month: most between nothing and $2,000."""
    return R.choices((R.randrange(0, 301), R.randrange(0, 200) * 10, R.randrange(60, 201) * 10, R.randrange(200, 301) * 10), (6, 52, 24, 18))[0]


def person(style):
    p = fact(unearned=income())
    if style == "wage" and R.random() < 0.6:
        p["wage"] = R.randrange(10, 201) * 10
        p["unearned"] = min(p["unearned"], 3000 - p["wage"])
    if style == "ss":
        p["ss"] = round(p["unearned"] * R.choice((1, 1, 0.5)), 2)
    p["savings"] = R.randrange(0, 31) * 50 if R.random() < 0.8 else R.randrange(20, 71) * 50
    return p


def alternatives(facts, moves, entered):
    """Every other story that would lead to the same entries: when the person moved in, and who owes the other spouse's costs."""
    dates = [moves]
    # a spouse of 60 at home: such homes are drawn only with a move before the year, and the other date isn't tried for them
    if not entered and any(k != "home" for k, _ in moves) and all(f["older"] for f in facts):
        late = max(s for k, s in moves if k != "home")
        dates = [moves, [(k, 0 if s == late or s <= 1 else s) for k, s in moves], [(k, 1 if s <= 1 else s) for k, s in moves]]
    owes = [facts]
    if len(facts) == 2 and any(f["costs"] for f in facts):
        owes = [[{**f, "owes_other": o} for f in facts] for o in (False, True)]
    return [(f, d) for f in owes for d in dates]


def random_couple(number, year):
    care = R.choices(("one in personal care", "both in personal care", "one in domiciliary care", "both in domiciliary care", "one in each", "no care home"), (33, 19, 22, 8, 5, 13))[0]
    kinds = {"one in personal care": ("PC", "home"), "both in personal care": ("PC", "PC"), "one in domiciliary care": ("DC", "home"), "both in domiciliary care": ("DC", "DC"), "one in each": ("PC", "DC"), "no care home": ("home", "home")}[care]
    style = R.choices(("pension", "ss", "wage"), (55, 33, 12))[0]
    facts = [person(style), person(style)]
    since = R.choices((0, 1, R.choice((3, 6, 10))), (50, 20, 30))[0]
    entered = R.random() < 0.5
    moves = [(k, since) for k in kinds]
    if kinds[0] != "home" and kinds[1] != "home" and since and R.random() < 0.2:
        moves[1] = (kinds[1], 0)  # the second spouse lived there first
        care += ", the second one lived there first"
    ages = [R.randrange(65, 91), R.randrange(65, 91)]
    if kinds[1] == "home" and kinds[0] != "home" and since == 0 and R.random() < 0.2:
        ages[1], facts[1]["older"], facts[1]["savings"] = 60, False, 0
        care += ", spouse of 60 at home"
    if R.random() < 0.15 and facts[1]["older"]:
        i = R.randrange(2)
        facts[i]["costs"] = R.randrange(1, 27) * 100
        facts[1 - i]["owes_other"] = R.random() < 0.5
    people = {n: entries(f, a, style, care_entry(k, s, entered, year), year) for n, f, a, (k, s) in zip(("first", "second"), facts, ages, moves)}
    when = "no move" if care == "no care home" else "before the year" if since == 0 else "January" if since == 1 else "mid-year"
    h = home("couple", care, year, people, facts, moves, when=when, entered=entered, style=style, costs=any(f["costs"] for f in facts))
    answers = [pa_law.year_answer(f, [places(*m) for m in d], year) for f, d in alternatives(facts, moves, entered)]
    h["unsure"] = [len({a[i] for a in answers}) > 1 for i in range(2)]
    # the same home with everything that is true entered
    true = {n: dict(e) for n, e in people.items()}
    for n, (k, s) in zip(true, moves):
        if k != "home":
            true[n][CARE] = care_entry(k, s, True, year)
    if h["costs"] and since == 0:
        for i, (n, f) in enumerate(zip(true, facts)):
            other = facts[1 - i]
            c = pa_law.countable(f["unearned"], f["wage"])
            premium = pa_law.PREMIUM[year] if c >= pa_law.PREMIUM_HELP[year][0] else 0
            true[n][EXPENSES] = round((f["costs"] + (other["costs"] if f["owes_other"] else 0) + premium) * 12, 2)
    h["true"] = true
    return h


def random_single(number, year):
    style = R.choices(("pension", "ss", "wage"), (55, 33, 12))[0]
    f, k = person(style), R.choice(("PC", "DC", "home"))
    since, entered = R.choice((0, 0, 1, 6)), R.random() < 0.5
    if R.random() < 0.15:
        f["costs"] = R.randrange(1, 27) * 100
    when = "no move" if k == "home" else "before the year" if since == 0 else "January" if since == 1 else "mid-year"
    return home("single", {"PC": "alone in personal care", "DC": "alone in domiciliary care", "home": "alone at home"}[k], year, {"first": entries(f, R.randrange(65, 91), style, care_entry(k, since, entered, year), year)}, [f], [(k, since)], when=when, entered=entered, style=style, costs=bool(f["costs"]))


def random_other(number, year):
    """Ordinary homes without a care home: no result may move."""
    state = R.choice(("PA", "PA", "PA", "OH", "NY", "NJ"))
    what = R.choice(("family", "parent", "young couple", "older couple"))
    people = {"first": {"age": R.randrange(25, 55), WAGE: R.randrange(0, 60) * 1000}}
    if what != "parent":
        people["second"] = {"age": R.randrange(25, 55), WAGE: R.choice((0, 0, 12000, 30000))}
    if what == "older couple":
        people = {n: {"age": R.randrange(65, 90), WAGE: 0, PENSION: income() * 12} for n in ("first", "second")}
    if what in ("family", "parent"):
        people["child"] = {"age": R.randrange(1, 17), WAGE: 0}
    return home("other", f"{what} in {'Pennsylvania' if state == 'PA' else 'another state'}", year, people, state=state, married=what != "parent" and "child" not in people, adults=2 if what != "parent" else 1)


def named():
    P, D = "PERSONAL_CARE", "DOMICILIARY_CARE"
    out = []

    def two(note, a, b, law, year=2026, unsure=False, **more):
        people = {}
        for n, (pension, care, extra) in zip(("first", "second"), (a, b)):
            e = {"age": 70, PENSION: round(pension * 12, 2)}
            if care:
                e[CARE] = care
            e.update(extra)
            people[n] = {k: v for k, v in e.items() if v is not None}
        out.append(home("named", note, year, people, law=law, unsure=unsure, **more))

    x = {}
    from_june = {f"2026-{m:02d}": P for m in range(6, 13)}
    january, june, stays = {"2025-12": "NONE", "2026": P}, {"2026-05": "NONE", **from_june}, {"2025-12": P, "2026": P}
    # the table of the description
    two("T1 both PC, 1,700 and 1,100", (1700, P, x), (1100, P, x), [0, 1])
    two("T2 both PC, 1,600 each", (1600, P, x), (1600, P, x), [1, 1])
    two("T3 PC 700, home 1,400", (700, P, x), (1400, None, x), [1, 0])
    two("T4 PC 900, home 1,200", (900, P, x), (1200, None, x), [1, 1])
    two("T5 DC 1,100, home 1,700", (1100, D, x), (1700, None, x), [1, 0])
    two("T6 PC 1,200, home spouse of 60 with wages of 4,000", (1200, P, {WAGE: 0}), (0, None, {"age": 60, WAGE: 48000}), [1, 0])
    two("T7 both PC, 1,000 with 2,500 saved, 1,100", (1000, P, {SAVE: 2500}), (1100, P, x), [0, 1])
    two("T8 both PC, 1,000 and 1,100, 1,900 saved each", (1000, P, {SAVE: 1900}), (1100, P, {SAVE: 1900}), [1, 1])
    two("T9 PC 400 with 2,300 saved, home 1,300", (400, P, {SAVE: 2300}), (1300, None, x), [1, 1])
    two("T10 both PC, 1,750 with own costs of 1,500, 1,000", (1750, P, {COST: 18000}), (1000, P, x), [1, 1])
    two("T11 PC 1,400, home 700 with help for the rent", (1400, P, x), (700, None, {"ssi_receives_outside_shelter_support": True}), [1, 1])
    two("T12 both DC, 1,700 and 1,100", (1700, D, x), (1100, D, x), [1, 1])
    # candidates for the table: what today's main still has wrong
    two("C1 PC 400, home 1,400", (400, P, x), (1400, None, x), [1, 0])
    two("C2 PC 1,000, home 1,250", (1000, P, x), (1250, None, x), [1, 1])
    two("C3 DC 1,500, home 900", (1500, D, x), (900, None, x), [1, 1])
    two("C4 DC 1,700, home 600", (1700, D, x), (600, None, x), [0, 1])
    two("C5 PC 300 with 2,300 saved, home 1,500 with 1,500 saved", (300, P, {SAVE: 2300}), (1500, None, {SAVE: 1500}), [1, 0])
    two("C6 PC 1,800 with own costs of 1,400, home 1,000", (1800, P, {COST: 16800}), (1000, None, x), [1, 1])
    two("C7 DC 1,600, PC 1,700", (1600, D, x), (1700, P, x), [1, 0])
    # moves
    two("M1 both into PC in January, December entered, 1,700 and 1,100", (1700, january, x), (1100, january, x), [1, 1])
    two("M2 the same, December not entered", (1700, P, x), (1100, P, x), [1, 1], unsure=True)
    two("M3 one into PC in January, December entered, 700, home 1,400", (700, january, x), (1400, None, x), [1, 0])
    two("M4 the same, December not entered", (700, P, x), (1400, None, x), [1, 0])
    two("M5 one into PC in January, December entered, 400, home 1,400", (400, january, x), (1400, None, x), [1, 1])
    two("M6 the same, December not entered", (400, P, x), (1400, None, x), [1, 1], unsure=True)
    two("M7 lived in PC before, December entered, 400, home 1,400", (400, stays, x), (1400, None, x), [1, 0])
    two("M8 one into DC in January, December entered, 1,700, home 700", (1700, {"2025-12": "NONE", "2026": D}, x), (700, None, x), [1, 1])
    two("M9 the same, December not entered", (1700, D, x), (700, None, x), [1, 1], unsure=True)
    two("M10 both into PC in June, May entered, 1,700 and 1,100", (1700, june, x), (1100, june, x), [1, 1])
    two("M11 the same, May not entered", (1700, from_june, x), (1100, from_june, x), [1, 1], unsure=True)
    two("M12 one into PC in June, May entered, 700, home 1,400", (700, june, x), (1400, None, x), [1, 0])
    two("M13 one into PC in June, May entered, 400, home 1,400", (400, june, x), (1400, None, x), [1, 1])
    two("M14 one into PC in June, May not entered, 1,100, home 1,300", (1100, from_june, x), (1300, None, x), [1, 1])
    # limits and a cent beside them
    for cents, yes in ((19839.59, 1), (19839.60, 0), (19839.61, 0)):
        two(f"L1 PC {cents:,.2f} a year", (0, P, {PENSION: cents}), (1700, None, x), [yes, 0])
    for cents, yes in ((19779.59, 1), (19779.60, 0), (19779.61, 0)):
        two(f"L2 DC {cents:,.2f} a year", (0, D, {PENSION: cents}), (1700, None, x), [yes, 0])
    for cents, yes in ((16199.99, 1), (16200.00, 1), (16200.01, 0)):
        two(f"L3 home {cents:,.2f} a year", (700, P, x), (0, None, {PENSION: cents}), [1, yes])
    for cents, yes in ((15899.99, 1), (15900.00, 1), (15900.01, 0)):
        two(f"L4 home {cents:,.2f} a year, 2025", (700, P, x), (0, None, {PENSION: cents}), [1, yes], year=2025)
    for cents, yes in ((19515.59, 1), (19515.60, 0), (19515.61, 0)):
        two(f"L5 PC {cents:,.2f} a year, 2025", (0, P, {PENSION: cents}), (1700, None, x), [yes, 0], year=2025)
    for saved, yes in ((1999.99, 1), (2000.00, 1), (2000.01, 0)):
        two(f"L6 PC 1,000 with {saved:,.2f} saved", (1000, P, {SAVE: saved}), (1700, None, x), [yes, 0])
    for saved, yes in ((2399.99, 1), (2400.00, 1), (2400.01, 0)):
        two(f"L7 PC 400 with {saved:,.2f} saved", (400, P, {SAVE: saved}), (1700, None, x), [yes, 0])
    for cents, yes in ((5339.99, 1), (5340.00, 1), (5340.01, 0)):
        two(f"L8 PC {cents:,.2f} a year with 2,300 saved", (0, P, {PENSION: cents, SAVE: 2300}), (1700, None, x), [yes, 0])
    for costs, yes in ((15660.01, 1), (15660.00, 1), (15659.99, 0)):
        two(f"L9 PC 21,000 a year with own costs of {costs:,.2f}", (1750, P, {COST: costs}), (1700, None, x), [yes, 0])
    for wages, yes in ((35783.88, 1), (35784.00, 1), (35784.12, 0)):
        two(f"L10 PC with wages of {wages:,.2f} a year", (0, P, {WAGE: wages}), (1700, None, {WAGE: 0}), [yes, 0])
    # costs and who owes them
    two("K1 PC 900 with costs of 3,000, home 1,400, who owes not entered", (900, P, {COST: 36000}), (1400, None, x), [1, 0], unsure=True)
    two("K2 the same, only the patient owes, entered", (900, P, {COST: 36000, EXPENSES: 36000}), (1400, None, {EXPENSES: 0}), [1, 0])
    two("K3 the same, both owe, entered", (900, P, {COST: 36000, EXPENSES: 36000}), (1400, None, {EXPENSES: 36000}), [1, 1])
    two("K4 both PC, 1,800, and 300 with costs of 1,400, who owes not entered", (1800, P, x), (300, P, {COST: 16800}), [0, 1], unsure=True)
    two("K5 the same, only the patient owes, entered", (1800, P, {EXPENSES: 0}), (300, P, {COST: 16800, EXPENSES: 16800}), [0, 1])
    two("K6 the same, both owe, entered", (1800, P, {EXPENSES: 16800}), (300, P, {COST: 16800, EXPENSES: 16800}), [1, 1])
    two("K7 DC 1,800, home 300 with costs of 1,400, who owes not entered", (1800, D, x), (300, None, {COST: 16800}), [0, 1], unsure=True)
    two("K8 both PC, 1,850 with costs of 1,450 that only the other owes, not entered, 1,100", (1850, P, {COST: 17400}), (1100, P, x), [0, 1], unsure=True)
    two("K9 the same, entered", (1850, P, {COST: 17400, EXPENSES: 0}), (1100, P, {EXPENSES: 17400}), [0, 1])
    # help with shelter
    two("H1 PC 700 with help for the rent, home 1,340", (700, P, {"ssi_receives_outside_shelter_support": True}), (1340, None, x), [1, 1])
    two("H2 PC, wages of 2,900 and help of 100, home 1,700", (0, P, {WAGE: 34800, "ssi_receives_outside_shelter_support": True, "ssi_shelter_support_value": 100}), (1700, None, {WAGE: 0}), [0, 0], unsure=True)
    two("H3 both at home, 800 with help and 600", (800, None, {"ssi_receives_outside_shelter_support": True}), (600, None, x), [1, 1])
    # other people and places
    two("O1 two blind spouses of 50, PC, 1,700 and 1,100", (1700, P, {"age": 50, "is_blind": True}), (1100, P, {"age": 50, "is_blind": True}), [0, 1])
    two("O2 T1 in 2022 with 1,350 and 900", (1350, P, x), (900, P, x), [0, 1], year=2022)
    two("O3 T1 without a care home in Ohio", (1700, None, x), (1100, None, x), None, state="OH")
    two("O4 T1 without a care home in New York", (1700, None, x), (1100, None, x), None, state="NY")
    two("O5 T1 without a care home", (1700, None, x), (1100, None, x), [0, 0])
    return out


def all_homes():
    R.seed(20261228_13571)
    homes = [random_couple(n, 2025 + n % 2) for n in range(1200)]
    homes += [random_single(n, 2025 + n % 2) for n in range(200)] + [random_other(n, 2025 + n % 2) for n in range(200)]
    homes += named()
    for n, h in enumerate(homes):
        h["id"] = n
    return homes


def neighbours(year):
    """Homes that stand before another one: with an entry for December, for single months, for the whole year, and in another state. Plain entries only."""
    P = "PERSONAL_CARE"
    return [
        home("n", "a couple that moved into personal care in January", year, {"first": {"age": 72, PENSION: 20400, CARE: {f"{year - 1}-12": "NONE", str(year): P}}, "second": {"age": 71, PENSION: 13200, CARE: {f"{year - 1}-12": "NONE", str(year): P}}}),
        home("n", "a couple of whom one moved into domiciliary care in July", year, {"first": {"age": 80, PENSION: 9600, CARE: {f"{year}-06": "NONE", **{f"{year}-{m:02d}": "DOMICILIARY_CARE" for m in range(7, 13)}}}, "second": {"age": 78, PENSION: 18000, SAVE: 2500}}),
        home("n", "a couple living in personal care", year, {"first": {"age": 80, PENSION: 4800, SAVE: 2300, COST: 30000, CARE: {f"{year - 1}-12": P, str(year): P}}, "second": {"age": 78, PENSION: 16800}}),
        home("n", "somebody alone in Ohio", year, {"first": {"age": 45, "is_blind": True, "ssi_receives_outside_shelter_support": True}}, state="OH"),
    ]


if __name__ == "__main__":
    import collections

    homes = all_homes()
    print(len(homes), collections.Counter(h["kind"] for h in homes))
    couples = [h for h in homes if h["kind"] == "couple"]
    print(collections.Counter((h["note"], h["when"]) for h in couples).most_common(40))
    print("yes by law", [sum(h["law"][i] for h in couples) for i in (0, 1)], "unsure persons", sum(sum(h["unsure"]) for h in couples))
    # the hand rule against answers written down by hand for the named homes that it can take
    bad = 0
    for h in homes:
        if h["kind"] != "named" or h["state"] != "PA" or h["year"] == 2022 or h["note"][:2] in ("H1", "H2", "H3", "O1") or h["note"][:3] == "T11":
            continue
        facts, moves = [], []
        for e in h["people"].values():
            care = e.get(CARE)
            k, s = "home", 0
            if isinstance(care, str):
                k = {v: k for k, v in NAME.items()}[care]
                s = 1 if "not entered" in h["note"] and h["note"][0] == "M" else 0
            elif care:
                k = "DC" if "DOMICILIARY_CARE" in care.values() else "PC"
                s = 6 if "2026-06" in care else 1 if care.get("2025-12") == "NONE" else 0
            facts.append(fact(e.get(PENSION, 0) / 12, e.get(WAGE, 0) / 12, e.get(SAVE, 0), e.get(COST, 0) / 12, False, e["age"] >= 65))
            moves.append((k, s))
        if h["note"][:2] in ("K3", "K6"):
            for f in facts:
                f["owes_other"] = True
        if h["note"][:2] in ("K8", "K9"):
            facts[0]["costs"] = 0
        got = [int(v) for v in pa_law.year_answer(facts, [places(*m) for m in moves], h["year"])]
        if got != h["law"]:
            bad += 1
            print("DIFFERENT", h["note"], "by hand", h["law"], "rule", got)
    print("named homes where the rule and the answer by hand differ:", bad)
