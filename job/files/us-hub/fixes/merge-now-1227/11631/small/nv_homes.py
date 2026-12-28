"""Made-up Nevada homes for cash aid (TANF), with facts, entries and the lawful amount of each. Nothing here reads the model.

Facts and entries are kept apart: a citizen family can enter the citizenship flag for the parent only, and a pregnancy can be entered without its month.
"""

import random

import nv_law

R = random.Random(116312026)
WAGE, OTHER, BANK = "employment_income_before_lsr", "social_security_survivors", "bank_account_assets"
FLAG, STATUS, LISTED = "is_citizen_or_legal_immigrant", "immigration_status_str", "immigration_status"
MONTH = "current_pregnancy_month"
MONTHS = range(1, 13)
OUT = ("UNDOCUMENTED", "UNDOCUMENTED", "UNDOCUMENTED", "DACA", "TPS")


def home(kind, note, year, people, law, returns=None, couples=(), state="NV", flags=None):
    """people: {name: entries}. law: the lawful amount for the year."""
    flags = any(FLAG in p for p in people.values()) if flags is None else flags
    return dict(kind=kind, note=note, year=year, people=people, law=law, returns=returns or [list(people)], couples=[list(c) for c in couples], state=state, flags=flags)


def wages():
    x = R.random()
    return 0 if x < 0.4 else R.randrange(50, 701, 10) if x < 0.8 else R.randrange(700, 3001, 50)


def family(two, kids, note_of_wages=True):
    """Parents and children with ages, wages and savings: entries and the facts for the law."""
    people, facts = {}, []
    for i in range(1 + two):
        people[f"adult{i}"] = {"age": R.randrange(24, 51)}
        wage = wages() if i == 0 or R.random() < 0.5 else 0
        if wage:
            people[f"adult{i}"][WAGE] = wage * 12
        facts.append({"ok": True, "wage": wage})
    if R.random() < 0.08:
        other = R.randrange(100, 501, 10)
        people["adult0"][OTHER], facts[0]["other"] = other * 12, other
    bank = 0 if R.random() < 0.8 else R.randrange(100, 9001, 100) if R.random() < 0.85 else R.randrange(11000, 30001, 1000)
    if bank:
        people["adult0"][BANK] = bank
    top = min(17, min(p["age"] for p in people.values()) - 17)
    for i in range(kids):
        people[f"kid{i}"] = {"age": R.randrange(0, top + 1)}
    return people, facts, bank


def ordinary(year):
    """Citizens and qualified residents."""
    two = R.random() < 0.4
    people, facts, bank = family(two, R.choices((1, 2, 3), (45, 38, 17))[0])
    adults, kids = [n for n in people if n.startswith("adult")], [n for n in people if n.startswith("kid")]
    how = R.choices(("nothing", "status", "parents true", "all true", "one child true"), (84, 6, 5, 3, 2))[0]
    note = {
        "nothing": "citizens, no entry",
        "status": "a parent with a status that qualifies",
        "parents true": "citizens, true entered for the parents only",
        "all true": "citizens, true entered for everybody",
        "one child true": "citizens, true entered for one child only",
    }[how]
    if how == "status":
        people["adult0"][STATUS] = R.choice(("LEGAL_PERMANENT_RESIDENT", "REFUGEE", "ASYLEE", "COFA_RESIDENT"))
    for n in {"parents true": adults, "all true": adults + kids, "one child true": kids[:1]}.get(how, []):
        people[n][FLAG] = True
    law = nv_law.year(parents=facts, kids=[True] * len(kids), bank=bank)
    return home("random", note, year, people, law, couples=[("adult0", "adult1")] if two else [])


def mixed(year):
    """At least one parent or child without a qualifying status, and at least one citizen child."""
    two = R.random() < 0.55
    people, facts, bank = family(two, R.choices((1, 2, 3), (45, 38, 17))[0])
    kids = [n for n in people if n.startswith("kid")]
    left_out = ["adult0"] if not two else R.choice((["adult0"], ["adult1"], ["adult0", "adult1"]))
    if len(kids) > 1 and R.random() < 0.15:
        left_out = [*left_out, kids[-1]] if R.random() < 0.6 else [kids[-1]]
    how = R.choices(("status", "listed", "flags", "flags and status"), (80, 8, 6, 6))[0]
    for n in people:
        out = n in left_out
        if n.startswith("adult"):
            facts[int(n[-1])]["ok"] = not out
        if "flags" in how:
            people[n][FLAG] = not out
        if out and how != "flags":
            people[n][LISTED if how == "listed" else STATUS] = R.choice(OUT)
    note = "a member doesn't qualify, " + {"status": "status entered", "listed": "status entered in the calculated form", "flags": "true and false entered, no status", "flags and status": "true, false and status entered"}[how]
    law = nv_law.year(parents=facts, kids=[k not in left_out for k in kids], bank=bank)
    return home("random", note, year, people, law, couples=[("adult0", "adult1")] if two else [])


def pregnant(year):
    first = R.randrange(-4, 10)  # the month of the pregnancy in January; 0 and less start later in the year
    calendar = [v if 1 <= v <= 9 else 0 for v in (first + m - 1 for m in MONTHS)]
    woman = {"age": R.randrange(19, 40), "is_pregnant": True}
    how = R.choices(("none", "all", "one"), (60, 30, 10))[0]
    if how == "all":
        woman[MONTH] = {f"{year}-{m:02d}": calendar[m - 1] for m in MONTHS}
    elif how == "one":
        m = next(m for m in MONTHS if calendar[m - 1])
        woman[MONTH] = {f"{year}-{m:02d}": calendar[m - 1]}
    people, kids, couples = {"adult0": woman}, [], []
    shape = R.choices(("alone", "with a child", "with a husband"), (50, 35, 15))[0]
    if shape == "with a child":
        people["kid0"], kids = {"age": R.randrange(0, max(1, woman["age"] - 18))}, [True]
    elif shape == "with a husband":
        people["adult1"], couples = {"age": woman["age"] + 2}, [("adult0", "adult1")]
    law = nv_law.year(parents=[{"ok": True}], kids=kids, pregnant=calendar)
    if kids:
        law = nv_law.year(parents=[{"ok": True}], kids=kids)
    note = f"pregnant {shape}, " + {"none": "no month entered", "all": "every month entered", "one": "one month entered"}[how]
    return home("random", note, year, people, law, couples=couples)


def grandmother(year):
    people, facts, bank = family(False, 1)
    wage = 0 if R.random() < 0.5 else R.randrange(100, 501, 20)
    people["other"] = {"age": R.randrange(52, 70), STATUS: "UNDOCUMENTED", **({WAGE: wage * 12} if wage else {})}
    law = nv_law.year(parents=facts, kids=[True], bank=bank)
    return home("random", "undocumented grandmother beside mother and child, " + ("with wages" if wage else "without wages"), year, people, law, returns=[[n for n in people if n != "other"], ["other"]])


def random_home(year):
    return R.choices((ordinary, mixed, pregnant, grandmother), (75, 15, 7, 3))[0](year)


def named():
    y, L = 2026, nv_law.year
    yes, no = {"ok": True}, {"ok": False}
    parent = lambda **k: {"age": 32, **k}  # noqa: E731
    child = lambda age=7, **k: {"age": age, **k}  # noqa: E731
    out = {STATUS: "UNDOCUMENTED"}
    cofa = {STATUS: "COFA_RESIDENT"}
    late = [False] * 2 + [True] * 10
    pair = [("adult0", "adult1")]
    calendar = lambda first: {MONTH: {f"{y}-{m:02d}": (first + m - 1 if 1 <= first + m - 1 <= 9 else 0) for m in MONTHS}}  # noqa: E731
    two = L(parents=[yes], kids=[True])
    return [
        home("named", "1 citizen parent, child, nothing entered", y, {"adult0": parent(), "kid0": child()}, two),
        home("named", "2 citizen parent entered as true, citizen child blank", y, {"adult0": parent(**{FLAG: True}), "kid0": child()}, two),
        home("named", "3 citizen parent blank, citizen child entered as true", y, {"adult0": parent(), "kid0": child(**{FLAG: True})}, two),
        home("named", "4 citizen couple entered as true, two citizen children blank", y, {"adult0": parent(**{FLAG: True}), "adult1": parent(**{FLAG: True}), "kid0": child(4), "kid1": child(9)}, L(parents=[yes, yes], kids=[True] * 2), couples=pair),
        home("named", "5 citizen couple, one of them entered as true, the rest blank", y, {"adult0": parent(**{FLAG: True}), "adult1": parent(), "kid0": child(4), "kid1": child(9)}, L(parents=[yes, yes], kids=[True] * 2), couples=pair),
        home("named", "6 undocumented parent by status, citizen child", y, {"adult0": parent(**out), "kid0": child()}, L(parents=[no], kids=[True])),
        home("named", "7 the same with the status in the calculated form", y, {"adult0": parent(**{LISTED: "UNDOCUMENTED"}), "kid0": child()}, L(parents=[no], kids=[True])),
        home("named", "8 undocumented parent by status, child entered as true", y, {"adult0": parent(**out), "kid0": child(**{FLAG: True})}, L(parents=[no], kids=[True])),
        home("named", "9 undocumented parent by status and entered as false, child true", y, {"adult0": parent(**out, **{FLAG: False}), "kid0": child(**{FLAG: True})}, L(parents=[no], kids=[True])),
        home("named", "10 undocumented parent entered as false only, child true (the same entries as 3 for the engine)", y, {"adult0": parent(**{FLAG: False}), "kid0": child(**{FLAG: True})}, L(parents=[no], kids=[True])),
        home("named", "11 both entered as false", y, {"adult0": parent(**{FLAG: False}), "kid0": child(**{FLAG: False})}, 0),
        home("named", "12 both undocumented by status", y, {"adult0": parent(**out), "kid0": child(**out)}, 0),
        home("named", "13 undocumented parent with $300 of wages a month, citizen child", y, {"adult0": parent(**out, **{WAGE: 3600}), "kid0": child()}, 0),
        home("named", "14 citizen parent entered as true with $300 of wages a month, child blank", y, {"adult0": parent(**{FLAG: True, WAGE: 3600}), "kid0": child()}, L(parents=[{"ok": True, "wage": 300}], kids=[True])),
        home("named", "15 couple, both undocumented, two citizen children", y, {"adult0": parent(**out), "adult1": parent(**out), "kid0": child(4), "kid1": child(9)}, L(parents=[no, no], kids=[True] * 2), couples=pair),
        home("named", "16 citizen parent, citizen child, undocumented child", y, {"adult0": parent(), "kid0": child(5), "kid1": child(8, **out)}, L(parents=[yes], kids=[True, False])),
        home("named", "17 ten members, one undocumented parent", y, {"adult0": {"age": 45, **out}, **{f"kid{i}": child(i + 3) for i in range(9)}}, L(parents=[no], kids=[True] * 9)),
        *[home("named", f"18 parent from a Compact state, citizen child, {when}", when, {"adult0": parent(**cofa), "kid0": child()}, L(parents=[{"ok": who}], kids=[True])) for when, who in ((2023, False), (2024, late), (2025, True), (2026, True))],
        home("named", "19 couple from a Compact state, two citizen children, 2024", 2024, {"adult0": parent(**cofa), "adult1": parent(**cofa), "kid0": child(4), "kid1": child(9)}, L(parents=[{"ok": late}] * 2, kids=[True] * 2), couples=pair),
        home("named", "20 parent and child both from a Compact state, 2024", 2024, {"adult0": parent(**cofa), "kid0": child(**cofa)}, L(parents=[{"ok": late}], kids=[late])),
        home("named", "21 parent from a Compact state in 2024, child entered as true", 2024, {"adult0": parent(**cofa), "kid0": child(**{FLAG: True})}, L(parents=[{"ok": late}], kids=[True])),
        *[home("named", f"22 undocumented parent, citizen child, {when}", when, {"adult0": parent(**out), "kid0": child()}, right) for when, right in ((2015, 4 * 318 + 8 * 253), (2016, 12 * 253), (2018, 3 * 253 + 9 * 254), (2021, 3048), (2024, 3048))],
        *[home("named", f"23 citizen parent entered as true, child blank, {when}", when, {"adult0": parent(**{FLAG: True}), "kid0": child()}, right) for when, right in ((2015, 12 * 318), (2024, 3840), (2027, 3840))],
        home("named", "24 undocumented grandmother with $300 of wages, citizen mother and child", y, {"adult0": parent(), "kid0": child(5), "other": {"age": 58, **out, WAGE: 3600}}, two, returns=[["adult0", "kid0"], ["other"]]),
        home("named", "25 undocumented grandmother without income, citizen mother and child", y, {"adult0": parent(), "kid0": child(5), "other": {"age": 58, **out}}, two, returns=[["adult0", "kid0"], ["other"]]),
        home("named", "26 undocumented grandmother alone with a citizen grandchild", y, {"other": {"age": 58, **out}, "kid0": child(5)}, 12 * 418),
        home("named", "27 pregnant alone, month 1 to 9 from January, every month entered", y, {"adult0": {"age": 25, "is_pregnant": True, **calendar(1)}}, 1016),
        home("named", "28 pregnant alone, no month entered (month 1 in January)", y, {"adult0": {"age": 25, "is_pregnant": True}}, 1016),
        home("named", "29 pregnant in month 3 in January, child of 5", y, {"adult0": {"age": 25, "is_pregnant": True, **calendar(3)}, "kid0": child(5)}, two),
        home("named", "30 citizen parent and child, savings of $11,000", y, {"adult0": parent(**{BANK: 11000}), "kid0": child()}, 0),
    ]


def neighbours(year, how):
    """Another household before each home: ordinary ones without a calculated entry, one that enters true for everybody, one that enters the status in its calculated form."""
    couple = {"adult0": {"age": 35, WAGE: 24000}, "adult1": {"age": 34}, "kid0": {"age": 4}, "kid1": {"age": 9}}
    if how == "flag":
        return [home("true for everybody", "", year, {n: {**p, FLAG: True} for n, p in couple.items()}, 0, couples=[("adult0", "adult1")])]
    if how == "listed":
        return [home("status in the calculated form", "", year, {n: {**p, LISTED: "CITIZEN"} for n, p in couple.items()}, 0, couples=[("adult0", "adult1")])]
    return [
        home("citizen couple", "", year, couple, 0, couples=[("adult0", "adult1")]),
        home("undocumented parent", "", year, {"adult0": {"age": 41, STATUS: "UNDOCUMENTED"}, "kid0": {"age": 12}}, 0),
        home("in California", "", year, {"adult0": {"age": 30}, "kid0": {"age": 2}}, 0, state="CA"),
        home("pregnant, no month", "", year, {"adult0": {"age": 22, "is_pregnant": True}}, 0),
    ]


def all_homes():
    R.seed(116312026)
    homes = [random_home(year) for year in (2026, 2025) for _ in range(600)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes
