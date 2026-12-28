"""A second reader's homes and law for Pennsylvania couples. Written without reading the model's amounts.

Law, a month. Alone: SSI, the supplement (income below both together, gross at most three federal rates), the poverty line group, the medically needy group. A couple counts together up to and with the month in which a care home splits it.
Amounts are typed here for each year from the published tables."""
import random

R = random.Random(771302)
FBR = {2019: (771, 1157), 2020: (783, 1175), 2021: (794, 1191), 2022: (841, 1261), 2023: (914, 1371), 2024: (943, 1415), 2025: (967, 1450), 2026: (994, 1491)}
LINE = {2019: (12490, 16910), 2020: (12760, 17240), 2021: (12880, 17420), 2022: (13590, 18310), 2023: (14580, 19720), 2024: (15060, 20440), 2025: (15650, 21150), 2026: (15960, 21640)}
PARTB = {2019: 135.50, 2020: 144.60, 2021: 148.50, 2022: 170.10, 2023: 164.90, 2024: 174.70, 2025: 185.00, 2026: 202.90}
PENSION, SS, WAGE, SAVE, COST, CARE = "taxable_private_pension_income", "social_security_retirement", "employment_income", "bank_account_assets", "other_medical_expenses", "pa_ssp_care_home"
VET, INT, HELP, INNER, WORTH = "veterans_benefits", "taxable_interest_income", "ssi_receives_outside_shelter_support", "ssi_receives_shelter_from_others_in_household", "ssi_shelter_support_value"
FULL = {"PC": "PERSONAL_CARE", "DC": "DOMICILIARY_CARE"}


def up(x):
    whole = int(round(x, 2))
    return whole if abs(round(x, 2) - whole) < 1e-9 else whole + 1


def extra(place, year):
    late = year >= 2023
    return {"PC": (639.30, 1357.40) if late else (439.30, 957.40), "DC": (634.30, 1347.40) if late else (434.30, 947.40), "home": (22.10, 33.30)}[place]


def count(unearned, earned):
    a, left = max(unearned - 20, 0), max(20 - unearned, 0)
    return a + max(earned - 65 - left, 0) / 2


def in_kind(p, year):
    if not p.get("help"):
        return 0
    top = round(FBR[year][0] / 3 + 20, 2)
    return min(top, p["worth"]) if p.get("worth") else top


def alone(p, year, place, other_costs=0):
    c = round(count(p["un"] + in_kind(p, year), p["earn"]), 3)
    one = FBR[year][0]
    if p["save"] <= 2000:
        if c < one or c <= up(LINE[year][0] / 12):
            return True
        if c < round(one + extra(place, year)[0], 2) and p["un"] + p["earn"] + p.get("interest", 0) <= 3 * one:
            return True
    premium = PARTB[year] if p["medicare"] and c >= up(1.35 * LINE[year][0] / 12) else 0
    return p["save"] <= 2400 and round(c - p["cost"] - other_costs - premium, 3) <= 425


def pair(p, q, year, places, whole):
    """The couple's month for the first. whole: the two halves of the couple's rates are compared together; else each half with the spouse's own arrangement."""
    help_one = in_kind(p, year) or in_kind(q, year)
    ism = round(FBR[year][1] / 3 + 20, 2) if help_one else 0
    if help_one and (p.get("worth") or q.get("worth")):
        ism = min(ism, max(p.get("worth") or 0, q.get("worth") or 0))
    c = round(count(p["un"] + q["un"] + ism, p["earn"] + q["earn"]), 3)
    both, save = FBR[year][1], p["save"] + q["save"]
    halves = [extra(a, year)[1] / 2 for a in places]
    if save <= 3000:
        if c < both or c <= up(LINE[year][1] / 12):
            return True
        limit = both + sum(halves) if whole else 2 * (both / 2 + halves[0])
        if c < round(limit, 2) and p["un"] + p["earn"] + p.get("interest", 0) <= 3 * FBR[year][0]:
            return True
    premium = sum(PARTB[year] for x in (p, q) if x["medicare"]) if c >= up(1.35 * LINE[year][1] / 12) else 0
    return save <= 3200 and round(c - p["cost"] - q["cost"] - premium, 3) <= 442


def split(a, b):
    return "PC" in (a, b) or (a == "DC") != (b == "DC")


def law(facts, stories, year):
    """The set of lawful answers over the stories that fit the entries: when they moved, who owes the other's costs, how the month of a move into domiciliary care works."""
    out = [set(), set()]
    for kinds, since in stories:
        rows = [["home" if m < s or k == "home" else k for m in range(13)] for k, s in zip(kinds, since)]
        costs = any(f["cost"] for f in facts)
        for owes in (False, True) if costs else (False,):
            for whole in (False, True):
                for i in (0, 1):
                    p, q, yes = facts[i], facts[1 - i], False
                    if not p["group"]:
                        continue
                    for m in range(1, 13):
                        now, was = (rows[i][m], rows[1 - i][m]), (rows[i][m - 1], rows[1 - i][m - 1])
                        if split(*now) and split(*was):
                            yes |= alone(p, year, now[0], q["cost"] if owes else 0)
                        elif q["group"]:
                            # in the month of a move into personal care SSA gives each half of the own arrangement
                            yes |= pair(p, q, year, now, whole and "PC" not in now)
                        else:
                            return None
                    out[i].add(yes)
    return [sorted(s) for s in out]


def money():
    return R.choice((R.randrange(0, 40) * 10, R.randrange(30, 150) * 10, R.randrange(80, 200) * 10, R.randrange(80, 200) * 10, R.randrange(180, 280) * 10)) + R.choice((0, 0, 0, 0.5, 7.25))


def draw(n):
    year = R.choice((2026, 2026, 2026, 2025, 2025, 2024, 2023, 2022, 2021, 2019))
    kinds = R.choice((("PC", "home"),) * 6 + (("DC", "home"),) * 6 + (("PC", "PC"),) * 3 + (("DC", "DC"),) * 2 + (("PC", "DC"),) + (("home", "home"),) * 2)
    style = R.choice(("pension", "pension", "ss", "vet", "wage"))
    facts, people = [], {}
    since = R.choice((0, 0, 0, 1, R.randrange(2, 13)))
    for i, name in enumerate(("a", "b")):
        group = not (i == 1 and since == 0 and kinds == ("DC", "home") and R.random() < 0.2 or i == 1 and since == 0 and kinds == ("PC", "home") and R.random() < 0.2)
        f = dict(un=money() if group else R.choice((0, 0, 900)), earn=0, save=R.choice((0, 0, 300, 1000, 1400, 1500, 1900, 2000, 2200, 2400, 2600)), cost=0, medicare=True, group=group, interest=0)
        young = group and R.random() < 0.12
        e = {"age": R.randrange(65, 92)}
        if young:
            e = {"age": R.randrange(30, 64), "is_blind": True}
            f["young"], f["medicare"] = True, False
        if not group:
            e = {"age": R.randrange(45, 64)}
            f["save"] = 0
        if style == "wage":
            f["earn"] = R.choice((0, 400, 900, 1500, 2000, 2500)) if i or R.random() < 0.3 else 0
            f["un"] = min(f["un"], 900) if f["earn"] else f["un"]
            e[WAGE] = f["earn"] * 12
        key = {"ss": SS, "vet": VET}.get(style, PENSION)
        e[key] = round(f["un"] * 12, 2)
        if R.random() < 0.12:
            f["interest"] = R.choice((20, 150))
            e[INT] = f["interest"] * 12
        if f["save"]:
            e[SAVE] = f["save"]
        if group and R.random() < 0.12:
            f["cost"] = R.choice((150, 400, 900, 1300, 1700))
            e[COST] = f["cost"] * 12
        if group and kinds[i] != "PC" and R.random() < 0.1:
            f["help"] = True
            if R.random() < 0.5:
                f["worth"] = R.choice((60, 200, 500))
                e[WORTH] = f["worth"]
            e[R.choice((HELP, INNER))] = True
        facts.append(f)
        people[name] = e
    entered = R.random() < 0.5
    for i, name in enumerate(("a", "b")):
        k = kinds[i]
        if k == "home":
            continue
        if since <= 1:
            care = {str(year): FULL[k]}
            if entered:
                care[f"{year - 1}-12"] = "NONE" if since else FULL[k]
        else:
            care = {f"{year}-{m:02d}": FULL[k] for m in range(since, 13)}
            if entered:
                care[f"{year}-{since - 1:02d}"] = "NONE"
        people[name][CARE] = care
    if R.random() < 0.15:
        people["c"] = {"age": R.randrange(3, 17)}
    stories = [(kinds, (since, since))] if entered or kinds == ("home", "home") else [(kinds, (s, s)) for s in {since, 0 if since <= 1 else since, 1 if since <= 1 else since}]
    if any(not f["group"] for f in facts):
        stories = [(kinds, (0, 0))]
    young = [bool(f.get("young")) or not f["group"] for f in facts]
    return dict(kind="random", note=f"{kinds[0]}/{kinds[1]} since {since} {'entered' if entered else 'not entered'} {style}", year=year, people=people, law=law(facts, stories, year), young=young, unusual=bool(since) or style == "wage" or any(f["cost"] or f.get("help") or f.get("young") or not f["group"] for f in facts))


def by_hand():
    P, D = "PERSONAL_CARE", "DOMICILIARY_CARE"
    out = []

    def add(note, a, b, want, year=2026, more=None):
        people = {}
        for name, (pension, care, rest) in zip(("a", "b"), (a, b)):
            e = {"age": 70, PENSION: round(pension * 12, 2), **rest}
            if care:
                e[CARE] = {str(year): care} if isinstance(care, str) else care
            people[name] = e
        people.update(more or {})
        out.append(dict(kind="hand", note=note, year=year, people=people, law=[[bool(w)] if w is not None else [False, True] for w in want], young=[False, False], unusual=False))

    n = {}
    add("1 PC 850, home 1,150", (850, P, n), (1150, None, n), (1, 1))
    add("2 DC 1,200, home 1,000", (1200, D, n), (1000, None, n), (1, 1))
    add("3 DC 1,300, home 1,000", (1300, D, n), (1000, None, n), (1, 1))
    add("4 PC 1,660, home 100: the resident alone is above 1,633.30", (1660, P, n), (100, None, n), (0, 1))
    add("5 PC 700 with 2,000 saved, home 1,350 with 1,000 saved", (700, P, {SAVE: 2000}), (1350, None, {SAVE: 1000}), (1, 1))
    add("6 DC 1,400, home 66 with wages of 2,000", (1400, D, {WAGE: 0}), (0, None, {"age": 66, WAGE: 24000}), (1, 1))
    add("7 PC 500, home 1,330 with interest of 300", (500, P, n), (1330, None, {INT: 3600}), (1, 1))
    add("8 DC blind 45 with 1,200, home 44 with wages of 2,500, not disabled", (1200, D, {"age": 45, "is_blind": True, WAGE: 0}), (0, None, {"age": 44, WAGE: 30000}), (1, 0))
    add("9 DC 70 with 1,200, home 60 with a pension of 2,000", (1200, D, n), (2000, None, {"age": 60}), (1, 0))
    add("10 both DC 1,700 and 1,100", (1700, D, n), (1100, D, n), (1, 1))
    add("11 both PC 1,640 each", (1640, P, n), (1640, P, n), (1, 1))
    add("12 DC 1,500, home 900, blind son of 40 with 500", (1500, D, n), (900, None, n), (1, 1), more={"c": {"age": 40, "is_blind": True, PENSION: 6000}})
    add("13 PC 900, home 1,200, two households named apart is not tried; child of 12", (900, P, n), (1200, None, n), (1, 1), more={"c": {"age": 12}})
    add("14 DC 0, home 1,450: SSI as a couple stays", (0, D, n), (1450, None, n), (1, 0))
    add("15 DC in April, March entered, 900, home 1,250", (900, {"2026-03": "NONE", **{f"2026-{m:02d}": D for m in range(4, 13)}}, n), (1250, None, n), (1, 1))
    add("16 PC left in July: PC until June 1,300, home 900", (1300, {f"2026-{m:02d}": P for m in range(1, 7)}, n), (900, None, n), (1, 1))
    add("17 DC until June, then PC, 1,300, home 900", (1300, {**{f"2026-{m:02d}": D for m in range(1, 7)}, **{f"2026-{m:02d}": P for m in range(7, 13)}}, n), (900, None, n), (1, 1))
    # wages, the ceiling on gross income in domiciliary care: 2,982 a month
    for wages, yes in ((35783.88, 1), (35784.00, 1), (35784.12, 0)):
        add(f"18 DC wages of {wages:,.2f}", (0, D, {WAGE: wages}), (1700, None, {WAGE: 0}), (yes, 0))
    # 135% of the line
    for pension, yes in ((1816.00, 1), (1815.99, 0), (1815.50, None), (1815.49, 0), (1814.99, 1)):
        add(f"19 PC {pension:,.2f} with costs of 1,370, home 300", (pension, P, {COST: 16440}), (300, None, n), (yes, 1))
    # savings and incomes a cent beside
    for saved, yes in ((1999.99, 1), (2000.00, 1), (2000.01, 0)):
        add(f"20 DC 1,000 with {saved:,.2f} saved, home 1,700", (1000, D, {SAVE: saved}), (1700, None, n), (yes, 0))
    for saved, yes in ((1999.99, 1), (2000.00, 1), (2000.01, 0)):
        add(f"21 home 1,200 with {saved:,.2f} saved, PC 500", (500, P, n), (1200, None, {SAVE: saved}), (1, yes))
    for year, one, dc, pc in ((2025, 15900.00, 19455.60, 19515.60), (2024, 15300.00, 19167.60, 19227.60), (2023, 14820.00, 18819.60, 18879.60), (2022, 13836.00, 15543.60, 15603.60)):
        for cents in (-0.01, 0, 0.01):
            add(f"22 home {one + cents:,.2f}", (500, P, n), (0, None, {PENSION: round(one + cents, 2)}), (1, cents <= 0), year=year)
            add(f"23 DC {dc + cents:,.2f}", (0, D, {PENSION: round(dc + cents, 2)}), (1700, None, n), (cents < 0, 0), year=year)
            add(f"24 PC {pc + cents:,.2f}", (0, P, {PENSION: round(pc + cents, 2)}), (1700, None, n), (cents < 0, 0), year=year)
    return out


def years():
    """The same few couples in every year from 2011: does it stop, and which way does it move?"""
    P, D = "PERSONAL_CARE", "DOMICILIARY_CARE"
    out = []
    for year in range(2011, 2028):
        for note, a, b in (("PC 650, home 950", (650, P), (950, None)), ("DC 950, home 700", (950, D), (700, None)), ("both PC, 1,150 and 800 with costs", (1150, P), (800, P)), ("PC 300, home 1,100", (300, P), (1100, None)), ("home 700 and 600", (700, None), (600, None))):
            people = {}
            for name, (pension, care) in zip(("a", "b"), (a, b)):
                people[name] = {"age": 70, PENSION: pension * 12, **({CARE: {str(year): care}} if care else {}), **({COST: 6000} if "costs" in note and name == "a" else {})}
            out.append(dict(kind="year", note=note, year=year, people=people, law=None, young=[False, False], unusual=False, own_run=True))
    return out


def all_homes():
    R.seed(771302)
    homes = by_hand() + years() + [draw(n) for n in range(1500)]
    for n, h in enumerate(homes):
        h["id"] = n
    return homes


if __name__ == "__main__":
    import collections
    homes = all_homes()
    print(len(homes), collections.Counter(h["kind"] for h in homes), "without law", sum(h["law"] is None for h in homes if h["kind"] == "random"))
