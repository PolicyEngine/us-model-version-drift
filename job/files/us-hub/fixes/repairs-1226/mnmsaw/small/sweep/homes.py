"""Invented Minnesota households with somebody aged, blind or disabled. Prints each household's yearly aid."""

import json
import random

YEARS = range(2011, 2028)
TYPES = {
    "alone": 35,
    "couple": 35,
    "ineligible spouse": 10,
    "adult child": 22,
    "minor child": 12,
    "couple, adult child": 16,
    "couple, minor child": 6,
    "roommate": 16,
    "roommate, own lease": 12,
    "another's home": 12,
    "waiver, adult child": 8,
    "facility": 4,
    "facility, spouse at home": 6,
    "facility, spouse and child at home": 4,
    "blind child": 6,
}
ENTRY = {
    "alone": "INDIVIDUAL_LIVING_ALONE",
    "couple": "COUPLE_LIVING_ALONE",
    "adult child": "INDIVIDUAL_LIVING_WITH_OTHERS",
    "couple, adult child": "COUPLE_LIVING_WITH_OTHERS",
}


def draw(rng, kind):
    """People of one household: (role, facts). Money is a month, savings are a stock."""

    def older(**more):
        way = rng.random()
        person = (
            {"age": rng.randint(65, 90)}
            if way < 0.7
            else {
                "age": rng.randint(22, 64),
                "is_ssi_disabled" if way < 0.95 else "is_blind": True,
            }
        )
        person["ss"] = 0 if rng.random() < 0.35 else rng.randint(100, 1900)
        person["wages"] = rng.randint(100, 1200) if rng.random() < 0.12 else 0
        person["savings"] = rng.choices([0, 5000, 9000, 12000], [50, 30, 15, 5])[0]
        return {**person, **more}

    def pair(first=None, second=None):
        a, b = older(**(first or {})), older(**(second or {}))
        a["savings"], b["savings"] = a["savings"] / 2, a["savings"] / 2
        a["ss"], b["ss"] = a["ss"] * 3 // 4, b["ss"] * 3 // 4
        return [("claimant", a), ("spouse", b)]

    grown = lambda: (
        "grown",
        {"age": rng.randint(19, 60), "wages": rng.choice([0, 1500, 4000])},
    )
    minor = lambda: ("minor", {"age": rng.randint(1, 17)})
    facility = {"facility": True, "age": 80, "ss": 0, "wages": 0}
    if kind in ("alone",):
        return [("claimant", older())]
    if kind == "couple":
        return pair()
    if kind == "ineligible spouse":
        return [("claimant", older()), ("spouse", {"age": 60})]
    if kind in ("adult child", "waiver, adult child"):
        return [
            (
                "claimant",
                older(
                    age=rng.randint(65, 90),
                    **({"waiver": True} if "waiver" in kind else {}),
                ),
            ),
            grown(),
        ]
    if kind == "minor child":
        return [("claimant", older()), minor()]
    if kind == "couple, adult child":
        return [*pair({"age": 72}, {"age": 70}), grown()]
    if kind == "couple, minor child":
        return [*pair(), minor()]
    if kind.startswith("roommate"):
        return [
            ("claimant", older()),
            (
                "roommate",
                {"age": rng.randint(25, 60), "wages": rng.choice([0, 1500, 3000])},
            ),
        ]
    if kind == "another's home":
        return [("claimant", older(another=True, age=rng.randint(65, 90))), grown()]
    if kind == "facility":
        return [("claimant", older(**facility))]
    if kind == "facility, spouse at home":
        return pair(facility)
    if kind == "facility, spouse and child at home":
        return [*pair(facility, {"age": 72}), grown()]
    if kind == "blind child":
        return [
            ("grown", {"age": 40}),
            ("minor", {"age": rng.randint(3, 17), "is_blind": True}),
        ]
    raise ValueError(kind)


def households(year, entered):
    rng = random.Random(f"13212 {year} {entered}")
    kinds = (
        [k for k in ENTRY for _ in range(5)]
        if entered
        else [k for k, n in TYPES.items() for _ in range(n)]
    )
    return [(kind, draw(rng, kind)) for kind in kinds]


ONE = dict(
    zip(
        YEARS,
        (
            674,
            698,
            710,
            721,
            733,
            733,
            735,
            750,
            771,
            783,
            794,
            841,
            914,
            943,
            967,
            994,
            1029,
        ),
    )
)
TWO = dict(
    zip(
        YEARS,
        (
            1011,
            1048,
            1066,
            1082,
            1100,
            1100,
            1103,
            1125,
            1157,
            1175,
            1191,
            1261,
            1371,
            1415,
            1450,
            1491,
            1544,
        ),
    )
)
MORE = {
    "small: alone": 14,
    "small: alone, wages": 8,
    "small: couple": 14,
    "small: another's home": 10,
    "small: couple in another's home": 8,
    "small: spouse of 60 with wages": 14,
    "small: spouse of 60 with a pension": 8,
    "small: facility": 8,
    "small: facility, spouse at home": 6,
    "small: adult child": 6,
    "small: couple, adult child": 4,
    "small: waiver, adult child": 6,
    "small: payee": 8,
    "small: guardian": 8,
    "small: couple, payee": 6,
}
MORE_ENTRY = {
    "small: couple before 1994": "COUPLE_LIVING_ALONE_PRE_1994",
    "small: couple before 1994, adult child": "COUPLE_LIVING_WITH_OTHERS_PRE_1994",
}


def more_households(year, entered):
    """People who mostly get SSI and have some income of their own."""
    rng = random.Random(f"13212 more {year} {entered}")
    one, two = ONE[year], TWO[year]
    old = lambda ss, **more: {"age": rng.randint(65, 90), "ss": ss, **more}
    grown = lambda: (
        "grown",
        {"age": rng.randint(19, 60), "wages": rng.choice([0, 1500, 4000])},
    )

    def split(limit, **more):
        total = rng.randint(1, limit)
        first = rng.randint(0, total)
        return [
            ("claimant", old(first, **more)),
            ("spouse", old(total - first, **more)),
        ]

    def home(kind):
        name = kind.replace("small: ", "")
        if name == "alone":
            return [("claimant", old(rng.randint(1, one + 25)))]
        if name == "alone, wages":
            return [("claimant", old(rng.randint(0, 300), wages=rng.randint(50, 2000)))]
        if name == "couple":
            return split(two + 25)
        if name == "another's home":
            limit = one * 2 // 3 + 25
            return [("claimant", old(rng.randint(1, limit), another=True)), grown()]
        if name == "couple in another's home":
            return [*split(two * 2 // 3 + 25, another=True), grown()]
        if name == "spouse of 60 with wages":
            own = rng.choice([0, 0, rng.randint(1, 600)])
            spouse = {"age": 60, "wages": rng.randint(100, 3000)}
            return [("claimant", old(own)), ("spouse", spouse)]
        if name == "spouse of 60 with a pension":
            spouse = {"age": 60, "pension": rng.randint(100, 1500)}
            return [("claimant", old(0)), ("spouse", spouse)]
        if name == "facility":
            return [("claimant", old(rng.randint(1, 60), facility=True))]
        if name == "facility, spouse at home":
            return [
                ("claimant", old(rng.randint(1, 60), facility=True)),
                ("spouse", old(rng.randint(1, one + 25))),
            ]
        if name == "adult child":
            return [("claimant", old(rng.randint(1, one + 25))), grown()]
        if name == "couple, adult child":
            return [*split(two + 25), grown()]
        if name == "waiver, adult child":
            return [("claimant", old(rng.randint(1, one + 25), waiver=True)), grown()]
        if name in ("payee", "guardian"):
            return [("claimant", old(rng.randint(1, one + 25), **{name: True}))]
        if name == "couple, payee":
            people = split(two + 25)
            people[0][1]["payee"] = True
            return people
        if name == "couple before 1994":
            return split(two + 25)
        if name == "couple before 1994, adult child":
            return [*split(two + 25), grown()]
        raise ValueError(kind)

    kinds = (
        [k for k in MORE_ENTRY for _ in range(6)]
        if entered
        else [k for k, n in MORE.items() for _ in range(n)]
    )
    return [(kind, home(kind)) for kind in kinds]


SHARED = {
    "shared: roommate": 24,
    "shared: roommate, own lease": 24,
    "shared: roommate, one SPM unit": 12,
    "shared: couple, roommate": 10,
    "shared: couple, roommate, own lease": 10,
    "shared: couple, roommate, one SPM unit": 5,
    "shared: roommate, payee": 6,
    "shared: roommate, payee, own lease": 6,
    "shared: two older people": 8,
    "shared: two older people, own lease": 8,
    "shared: spouse of 60 with wages, roommate": 6,
    "shared: spouse of 60 with wages, roommate, own lease": 6,
    "shared: waiver, roommate": 4,
    "shared: another's home, host in a unit of their own": 4,
    "shared: minor child, roommate": 4,
    "shared: homeless, minor child": 6,
    "shared: homeless, roommate": 4,
    "shared: facility, spouse at home, roommate": 3,
}
SHARED_ENTRY = {
    "shared: roommate, own lease": "INDIVIDUAL_LIVING_ALONE",
    "shared: roommate": "INDIVIDUAL_LIVING_WITH_OTHERS",
    "shared: couple, roommate, own lease": "COUPLE_LIVING_ALONE",
    "shared: couple, roommate": "COUPLE_LIVING_WITH_OTHERS",
}


def shared_households(year, entered):
    """People who share a home with somebody outside their family."""
    rng = random.Random(f"13212 shared {year} {entered}")
    one = ONE[year]

    def older(**more):
        """Half of them mostly get SSI, half have more income or savings."""
        poor = rng.random() < 0.5
        ss = rng.choice([0, rng.randint(1, one)]) if poor else rng.randint(100, 1600)
        savings = 0 if poor else rng.choice([0, 5000, 9000])
        wages = rng.randint(100, 1200) if rng.random() < 0.1 else 0
        age = rng.randint(65, 90)
        return {"age": age, "ss": ss, "wages": wages, "savings": savings, **more}

    def home(kind):
        name = kind.replace("shared: ", "")
        mate = (
            "roommate",
            {"age": rng.randint(25, 60), "wages": rng.choice([0, 1500, 3000])},
        )
        minor = ("minor", {"age": rng.randint(1, 17)})
        if name.startswith("couple"):
            a, b = older(), older()
            a["savings"] = b["savings"] = a["savings"] / 2
            a["ss"], b["ss"] = a["ss"] * 3 // 4, b["ss"] * 3 // 4
            return [("claimant", a), ("spouse", b), mate]
        if name.startswith("two older people"):
            return [("claimant", older()), ("mate", older())]
        if name.startswith("spouse of 60"):
            spouse = {"age": 60, "wages": rng.randint(100, 2000)}
            return [("claimant", older(savings=0, wages=0)), ("spouse", spouse), mate]
        if name.startswith("facility"):
            away = {"age": 80, "ss": rng.randint(0, 40), "facility": True}
            return [("claimant", away), ("spouse", older(savings=0)), mate]
        flags = {
            "roommate, payee": {"payee": True},
            "waiver": {"waiver": True},
            "another": {"another": True, "savings": 0, "wages": 0},
            "homeless": {"homeless": True},
        }
        more = next((f for k, f in flags.items() if name.startswith(k)), {})
        people = [("claimant", older(**more))]
        if "minor child" in name:
            people.append(minor)
        if name != "homeless, minor child":
            people.append(mate)
        return people

    kinds = (
        [k for k in SHARED_ENTRY for _ in range(4)]
        if entered
        else [k for k, n in SHARED.items() for _ in range(n)]
    )
    return [(kind, home(kind)) for kind in kinds]


LATE = {
    "late: homeless, spouse in a facility, adult child": 16,
    "late: homeless, spouse in a facility": 4,
    "late: homeless couple, adult child": 10,
    "late: homeless couple in another's home, adult child": 4,
    "late: homeless, spouse of 60, adult child": 6,
    "late: homeless, adult child": 8,
    "late: homeless blind child, parent": 4,
    "late: housed, spouse in a facility, adult child": 8,
}
TWINS = {
    "twin: couple in another's home, joined later": 14,
    "twin: couple in another's home, before 1994": 14,
    "twin: guest, no disaster": 10,
    "twin: guest, disaster": 10,
    "twin: couple as guests, no disaster": 10,
    "twin: couple as guests, disaster": 10,
}
LATE_ENTRY = {
    "late: couple in another's home, joined later": "COUPLE_LIVING_WITH_OTHERS",
    "late: couple in another's home, before 1994": "COUPLE_LIVING_WITH_OTHERS_PRE_1994",
    "late: couple alone, before 1994": "COUPLE_LIVING_ALONE_PRE_1994",
    "late: guest, disaster": "INDIVIDUAL_LIVING_ALONE",
    "late: couple as guests, disaster": "COUPLE_LIVING_ALONE",
}


def late_households(year, group):
    """Groups 6 (nothing entered), 7 (entered) and 8 (twins: same entries, other facts)."""
    one, two = ONE[year], TWO[year]
    grown = lambda rng: (
        "grown",
        {"age": rng.randint(19, 60), "wages": rng.choice([0, 1500, 4000])},
    )

    def own(rng, near=False):
        """Nothing, some Social Security, an amount around SSI's end, or more."""
        ss = rng.choice(
            [0, rng.randint(1, one), one + rng.randint(-10, 150), rng.randint(one, 1600)]
        )
        savings = rng.choice([0, 0, 0, 5000])
        return {"age": rng.randint(65, 90), "ss": ss, "savings": savings}

    def pair(rng, limit, **more):
        total = rng.randint(0, limit)
        first = rng.randint(0, total)
        if rng.random() < 0.4:
            first = total // 2
        ages = rng.randint(65, 90), rng.randint(65, 90)
        return [
            ("claimant", {"age": ages[0], "ss": first, **more}),
            ("spouse", {"age": ages[1], "ss": total - first, **more}),
        ]

    def home(kind, rng):
        name = kind.split(": ", 1)[1]
        if "facility" in name:
            flag = {"homeless": name.startswith("homeless")}
            away = {"age": 78, "ss": rng.choice([0, 0, rng.randint(1, 40)])}
            people = [
                ("claimant", {**away, "facility": True, **flag}),
                ("spouse", {**own(rng), "savings": 0, **flag}),
            ]
            return people + ([grown(rng)] if "adult child" in name else [])
        if name == "homeless couple, adult child":
            return [*pair(rng, two + 200, homeless=True), grown(rng)]
        if name == "homeless couple in another's home, adult child":
            return [
                *pair(rng, two * 2 // 3 + 25, homeless=True, another=True),
                grown(rng),
            ]
        if name == "homeless, spouse of 60, adult child":
            spouse = {"age": 60, "wages": rng.choice([0, rng.randint(100, 2500)])}
            claimant = {**own(rng), "savings": 0, "homeless": True}
            return [("claimant", claimant), ("spouse", spouse), grown(rng)]
        if name == "homeless, adult child":
            return [("claimant", {**own(rng), "homeless": True}), grown(rng)]
        if name == "homeless blind child, parent":
            child = {"age": rng.randint(3, 17), "is_blind": True, "homeless": True}
            parent = {"age": 40, "homeless": True, "children": 1}
            return [("grown", parent), ("minor", child)]
        if name.startswith("couple in another's home"):
            return [*pair(rng, two * 2 // 3 + 25, another=True), grown(rng)]
        if name.startswith("couple alone"):
            return pair(rng, two + 25)
        fees = {"payee": rng.random() < 0.5, "guardian": rng.random() < 0.2}
        if name.startswith("guest"):
            ss = rng.choice([0, 0, rng.randint(1, one)])
            guest = {"age": rng.randint(65, 90), "ss": ss, **fees}
            return [("claimant", guest), grown(rng)]
        if name.startswith("couple as guests"):
            return [*pair(rng, two + 15, **fees), grown(rng)]
        raise ValueError(kind)

    if group == 8:  # the same draw for both of a pair, so that only the facts differ
        kinds = [(k, n) for k, count in TWINS.items() for n in range(count)]
        if year < 2019:
            kinds = [(k, n) for k, n in kinds if "disaster" not in k]
        draw = lambda k, n: random.Random(
            f"13212 twin {year} {k.split(',')[0]} {n}"
        )
        return [(k, home(k, draw(k, n))) for k, n in kinds]
    rng = random.Random(f"13212 late {year} {group}")
    if group == 7:
        kinds = [k for k in LATE_ENTRY for _ in range(8)]
        if year < 2024:
            kinds = [k for k in kinds if "1994" not in k]
        if year < 2019:
            kinds = [k for k in kinds if "disaster" not in k]
    else:
        kinds = [k for k, n in LATE.items() for _ in range(n)]
    return [(k, home(k, rng)) for k in kinds]


def situation(homes, year, entered):
    months = lambda value: {f"{year}-{m:02d}": value for m in range(1, 13)}
    out = {
        k: {}
        for k in (
            "people",
            "marital_units",
            "tax_units",
            "families",
            "spm_units",
            "households",
        )
    }
    for number, (kind, people) in enumerate(homes):
        names = []
        for place, (role, f) in enumerate(people):
            name = f"h{number}p{place}"
            names.append(name)
            p = {
                "age": {year: f["age"]},
                "ssi_countable_resources": {year: f.get("savings", 0)},
            }
            for flag in ("is_blind", "is_ssi_disabled"):
                p[flag] = {year: bool(f.get(flag))}
            p["social_security_retirement"] = {year: 12 * f.get("ss", 0)}
            p["employment_income"] = {year: 12 * f.get("wages", 0)}
            if f.get("pension"):
                p["taxable_pension_income"] = {year: 12 * f["pension"]}
            if f.get("children"):
                p["own_children_in_household"] = {year: f["children"]}
            if f.get("facility"):
                p["ssi_lives_in_medical_treatment_facility"] = months(True)
                p["ssi_medicaid_pays_majority_of_care"] = months(True)
            if f.get("another"):
                for flag in (
                    "ssi_lives_in_another_persons_household",
                    "ssi_receives_shelter_from_others_in_household",
                    "ssi_others_pay_all_meals",
                ):
                    p[flag] = months(True)
            if f.get("waiver"):
                p["mn_msa_hcbs_waiver_eligible"] = months(True)
            if f.get("payee"):
                p["mn_msa_uses_representative_payee"] = months(True)
            if f.get("guardian"):
                p["mn_msa_has_guardian"] = months(True)
            if entered and role in ("claimant", "spouse"):
                p["mn_msa_living_arrangement"] = months(
                    {**ENTRY, **MORE_ENTRY, **SHARED_ENTRY, **LATE_ENTRY}[kind]
                )
            elif entered:
                p["mn_msa_living_arrangement"] = months("INDIVIDUAL_LIVING_WITH_OTHERS")
            out["people"][name] = p
        roles = dict(zip(names, (role for role, _ in people)))
        couple = [n for n in names if roles[n] in ("claimant", "spouse")]
        minors = [n for n in names if roles[n] == "minor"]
        rest = [n for n in names if roles[n] in ("grown", "roommate", "mate")]
        core = couple + minors if couple else rest + minors
        others = rest if couple else []
        for i, unit in enumerate(
            [couple] * bool(couple) + [[n] for n in minors + rest]
        ):
            out["marital_units"][f"h{number}m{i}"] = {"members": unit}
        for i, unit in enumerate([core] + [[n] for n in others]):
            out["tax_units"][f"h{number}t{i}"] = {"members": unit}
        apart = kind.startswith(("roommate", "shared: ")) and (
            "one SPM unit" not in kind
        )
        for i, unit in enumerate([core] + [[n] for n in others] if apart else [names]):
            out["families"][f"h{number}f{i}"] = {"members": unit}
            out["spm_units"][f"h{number}s{i}"] = {"members": unit}
        out["households"][f"h{number}"] = {
            "members": names,
            "state_code": {year: "MN"},
            "is_homeless": {year: bool(people[0][1].get("homeless"))},
        }
    return out


def one(year, people, groups=None, **household):
    """A named household. ``groups`` splits it into marital, tax and SPM units."""
    names = [f"p{i}" for i in range(len(people))]
    groups = groups or {}
    s = {
        "people": {
            n: {k: {year: v} for k, v in p.items()} for n, p in zip(names, people)
        }
    }
    for unit in ("marital_units", "tax_units", "families", "spm_units"):
        s[unit] = {
            f"{unit}{i}": {"members": [names[j] for j in g]}
            for i, g in enumerate(groups.get(unit, [range(len(names))]))
        }
    s["households"] = {
        "home": {
            "members": names,
            "state_code": {year: "MN"},
            **{k: {year: v} for k, v in household.items()},
        }
    }
    return s


APART = {"marital_units": [[0], [1]], "tax_units": [[0], [1]]}
PARENT_CHILD = {"marital_units": [[0], [1]]}
MATES = {k: [[0], [1]] for k in ("marital_units", "tax_units", "families", "spm_units")}
COUPLE_CHILD = {"marital_units": [[0, 1], [2]], "tax_units": [[0, 1], [2]]}
FEDERAL = (
    "ssi_lives_in_another_persons_household",
    "ssi_receives_shelter_from_others_in_household",
    "ssi_others_pay_all_meals",
)

