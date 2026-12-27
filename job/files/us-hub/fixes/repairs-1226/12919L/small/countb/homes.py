"""Made-up New Mexico returns with two spouses under 18 and their lawful amounts, worked out apart from the model. The same draw as in the count before."""

import random

STD = {
    2023: {"SINGLE": 13850, "JOINT": 27700},
    2024: {"SINGLE": 14600, "JOINT": 29200},
    2025: {"SINGLE": 15750, "JOINT": 31500},
    2026: {"SINGLE": 16100, "JOINT": 32200},
}
OLD, NEW = (
    (0.017, 0.032, 0.047, 0.049, 0.059),
    (0.015, 0.032, 0.043, 0.047, 0.049, 0.059),
)
RATES = {
    ("SINGLE", 0): (OLD, (0, 5500, 11000, 16000, 210000)),
    ("JOINT", 0): (OLD, (0, 8000, 16000, 24000, 315000)),
    ("SEPARATE", 0): (OLD, (0, 4000, 8000, 12000, 157500)),
    ("SINGLE", 1): (NEW, (0, 5500, 16500, 33500, 66500, 210000)),
    ("JOINT", 1): (NEW, (0, 8000, 25000, 50000, 100000, 315000)),
    ("SEPARATE", 1): (NEW, (0, 4000, 12500, 25000, 50000, 157500)),
}
CREDIT = {
    2023: (600, 400, 200, 100, 75, 50, 25),
    2024: (622, 414, 207, 103, 77, 51, 25),
    2025: (637, 424, 212, 106, 79, 53, 26),
    2026: (656, 437, 218, 109, 82, 54, 27),
}
RELATIVE = {2023: 4700, 2024: 5050, 2025: 5200, 2026: 5300}


def gains_deduction(year, gains):
    gains = max(gains, 0)
    return max(min(gains, 1000), 0.4 * gains) if year < 2025 else min(gains, 2500)


def tax(year, status, agi, deduction, dependents=0, children=0):
    std = STD[year]["JOINT" if status == "JOINT" else "SINGLE"]
    more = 4000 * max(dependents - 1, 0) if status == "JOINT" else 0
    income = max(agi - std - more - deduction, 0)
    rates, starts = RATES[status, int(year >= 2025)]
    ends = (*starts[1:], float("inf"))
    owed = sum(r * max(min(income, e) - s, 0) for r, s, e in zip(rates, starts, ends))
    limits = (25000, 50000, 75000, 100000, 200000, 350000)
    return owed - CREDIT[year][sum(agi > x for x in limits)] * children


def member(age, wages=0, gains=0, **more):
    return {
        "age": age,
        "employment_income": wages,
        "long_term_capital_gains": gains,
        **more,
    }


def household(
    kind, year, people, couples, law, status=None, agi=None, units=None, **more
):
    """law: (deduction, state tax) for each return, None where it isn't worked out."""
    return dict(
        kind=kind,
        year=year,
        people=people,
        couples=couples,
        law=law,
        status=status,
        agi=agi,
        units=units or [list(range(len(people)))],
        more=more,
    )


def draw():
    rng = random.Random(1325)
    pick = lambda low, high, step=100: rng.randrange(low, high, step)
    out = []
    for i in range(112):
        year = (2023, 2024, 2025, 2026)[i % 4]
        old = rng.choice((17, 17, 17, 16, 15))
        young = rng.randint(14, old)
        wages, one, two = (
            pick(60000, 160000),
            pick(0, 40000),
            rng.choice((0, pick(0, 20000))),
        )
        income, both = wages + one + two, one + two
        full = gains_deduction(year, both)
        pair = [member(old, wages, one), member(young, 0, two)]
        joint = (full, tax(year, "JOINT", income, full))
        for status in (
            "JOINT",
            None,
            "SINGLE",
            "HEAD_OF_HOUSEHOLD",
            "SURVIVING_SPOUSE",
        ):
            out.append(
                household(
                    f"couple alone, status {status}",
                    year,
                    pair,
                    [[0, 1]],
                    [joint],
                    status,
                    [income],
                )
            )
        half = (full / 2, tax(year, "SEPARATE", income, full / 2))
        out.append(
            household(
                "couple alone on one separate return",
                year,
                pair,
                [[0, 1]],
                [half],
                "SEPARATE",
                [income],
            )
        )
        out.append(
            household(
                "couple alone, AGI and status left out",
                year,
                pair,
                [[0, 1]],
                [(full, None)],
            )
        )
        first, second = wages + one, 60000 + two
        out.append(
            household(
                "couple on two separate returns",
                year,
                [member(old, wages, one), member(young, 60000, two)],
                [[0, 1]],
                [
                    (full / 2, tax(year, "SEPARATE", first, full / 2)),
                    (full / 2, tax(year, "SEPARATE", second, full / 2)),
                ],
                "SEPARATE",
                [first, second],
                [[0], [1]],
            )
        )
        child = (full, tax(year, "JOINT", income, full, 1, 1))
        baby = member(rng.randint(0, 2))
        out.append(
            household(
                "couple and baby, joint",
                year,
                [*pair, baby],
                [[0, 1]],
                [child],
                "JOINT",
                [income],
            )
        )
        out.append(
            household(
                "couple and baby with interest, joint",
                year,
                [
                    *pair,
                    {**baby, "taxable_interest_income": rng.choice((0.01, 5, 300))},
                ],
                [[0, 1]],
                [child],
                "JOINT",
                [income],
            )
        )
        out.append(
            household(
                "couple and baby, status left out",
                year,
                [*pair, baby],
                [[0, 1]],
                [child],
                None,
                [income],
            )
        )
        out.append(
            household(
                "couple and younger sibling, joint",
                year,
                [*pair, member(rng.randint(5, young - 1))],
                [[0, 1]],
                [child],
                "JOINT",
                [income],
            )
        )
        # A filer whose spouse died in the year claims a married couple who are not younger.
        filer = rng.randint(13, 17)
        a, b = 17, rng.randint(filer, 17)
        own = rng.choice((0, pick(0, 40000)))
        theirs = rng.choice((0, 0, pick(0, RELATIVE[year])))
        mine = gains_deduction(year, own)
        law = (mine, tax(year, "JOINT", wages + own, mine, 2))
        rest = [member(a, 0, theirs), member(b)]
        out.append(
            household(
                "filer under 18, spouse died, married dependents of 17",
                year,
                [member(filer, wages, own), *rest],
                [[1, 2]],
                [law],
                "JOINT",
                [wages + own],
            )
        )
        out.append(
            household(
                "the same, married dependents of 19 and 17",
                year,
                [member(filer, wages, own), member(19, 0, theirs), member(17)],
                [[1, 2]],
                [law],
                "JOINT",
                [wages + own],
            )
        )
        gone = (0, None)
        out.append(
            household(
                "the same as the first, filer's own income zero",
                year,
                [member(filer), *rest],
                [[1, 2]],
                [gone],
                "JOINT",
                [wages],
            )
        )
        single = (mine, tax(year, "SINGLE", wages + own, mine))
        rest = [{**p, "is_related_to_head_or_spouse": False} for p in rest]
        for status in ("SINGLE", None):
            out.append(
                household(
                    f"filer under 18, married dependents of 17, status {status}",
                    year,
                    [member(filer, wages, own), *rest],
                    [[1, 2]],
                    [single],
                    status,
                    [wages + own],
                    head_of_household_eligible=False,
                )
            )
        # Two couples: the first files, the other is claimed. The credit isn't worked out.
        other = pick(1000, RELATIVE[year])
        out.append(
            household(
                "two couples under 18, joint",
                year,
                [
                    member(17, wages, one),
                    member(16, 0, two),
                    member(17, 0, other),
                    member(rng.randint(14, 16)),
                ],
                [[0, 1], [2, 3]],
                [(full, None)],
                "JOINT",
                [income],
            )
        )
        adult = [member(rng.randint(18, 25), wages, one), member(old, 0, two)]
        out.append(
            household(
                "adult and spouse under 18, joint",
                year,
                adult,
                [[0, 1]],
                [joint],
                "JOINT",
                [income],
            )
        )
        out.append(
            household(
                "adult, spouse under 18 and sibling with wages, joint",
                year,
                [*adult, member(rng.randint(5, old - 1), pick(100, 4000))],
                [[0, 1]],
                [child],
                "JOINT",
                [income],
            )
        )
        out.append(
            household(
                "adult, spouse under 18 and baby, joint",
                year,
                [*adult, baby],
                [[0, 1]],
                [child],
                "JOINT",
                [income],
            )
        )
        out.append(
            household(
                "two adults and children of 17 and 16, joint",
                year,
                [
                    member(40, wages, one),
                    member(38, 0, two),
                    member(17, 0, other),
                    member(16),
                ],
                [[0, 1]],
                [(full, tax(year, "JOINT", income, full, 2, 2))],
                "JOINT",
                [income],
            )
        )
    return out


def named():
    """Each is a list of calculations; each calculation is a list of households."""
    pair = lambda o=17, y=16, w=80000, g=10000: [member(o, w, g), member(y)]
    h = (
        lambda label,
        people,
        couples,
        status,
        agi,
        year=2024,
        law=None,
        **more: household(label, year, people, couples, law, status, agi, **more)
    )
    out = {}
    for status in (
        "JOINT",
        None,
        "SINGLE",
        "HEAD_OF_HOUSEHOLD",
        "SURVIVING_SPOUSE",
        "SEPARATE",
    ):
        out[f"A 17+16 alone, AGI 90,000, gains 10,000, {status}"] = [
            h("", pair(), [[0, 1]], status, [90000])
        ]
    out["A2 the same, SEPARATE, gains 100,000, AGI 180,000"] = [
        h("", pair(g=100000), [[0, 1]], "SEPARATE", [180000])
    ]
    out["A3 the same as A, SEPARATE, 2025, gains 2,000"] = [
        h("", pair(g=2000), [[0, 1]], "SEPARATE", [82000], 2025)
    ]
    out["A4 adults 30+29 on one return, SEPARATE"] = [
        h("", pair(30, 29), [[0, 1]], "SEPARATE", [90000])
    ]
    out["A5 17+16 on one return, SEPARATE, no AGI"] = [
        h("", pair(), [[0, 1]], "SEPARATE", None)
    ]
    for year in (2018, 2019, 2025):
        out[f"A6 17+16 alone, no status, {year}"] = [
            h("", pair(), [[0, 1]], None, [90000], year)
        ]
    two = [member(17, 100000), member(16), member(17, 0, 50000), member(15)]
    small = [member(17, 100000), member(16), member(17, 0, 4500), member(15)]
    out["B2 two couples, joint, gains of the second 4,500"] = [
        h("", small, [[0, 1], [2, 3]], "JOINT", [100000])
    ]
    out["D4 filer 17, nothing of their own, couple's gains 4,500"] = [
        h(
            "",
            [member(17), member(17, 0, 4500), member(17)],
            [[1, 2]],
            "JOINT",
            [90000],
        )
    ]
    out[
        "C2 filer 16 with 75,000 + 15,000, couple 19+17, premiums 2,000 of the filer"
    ] = [
        h(
            "",
            [
                member(
                    16, 75000, 15000, medical_expense_health_insurance_premiums=2000
                ),
                member(19),
                member(17),
            ],
            [[1, 2]],
            "JOINT",
            [90000],
        )
    ]
    out["B two couples, joint, gains of the second"] = [
        h("", two, [[0, 1], [2, 3]], "JOINT", [100000])
    ]
    rows = {
        "row 1 filer 17": [member(17, 75000, 15000), member(17), member(17)],
        "row 2 premiums": [
            member(17, 90000, 0, medical_expense_health_insurance_premiums=2000),
            member(17),
            member(17),
        ],
        "row 3 filer 16": [member(16, 75000, 15000), member(17), member(17)],
        "row 4 filer 16, couple 19+17": [
            member(16, 75000, 15000),
            member(19),
            member(17),
        ],
        "row 5 filer 15, no wages": [member(15, 0, 15000), member(17), member(17)],
        "D filer 17, nothing of their own, couple's gains 30,000": [
            member(17),
            member(17, 0, 30000),
            member(17),
        ],
        "D2 filer 17, loss only, couple's gains 30,000": [
            member(17, 0, 0, self_employment_income=-5000),
            member(17, 0, 30000),
            member(17),
        ],
        "D3 filer 17, Social Security only, couple's gains 30,000": [
            member(17, 0, 0, social_security_survivors=12000),
            member(17, 0, 30000),
            member(17),
        ],
    }
    for label, people in rows.items():
        out[label] = [h("", people, [[1, 2]], "JOINT", [90000])]
    lone = dict(is_related_to_head_or_spouse=False)
    out["row 6 filer 16, couple's gains 4,500, no status, no AGI"] = [
        h(
            "",
            [member(16, 72000), member(17, 0, 4500, **lone), member(17, **lone)],
            [[1, 2]],
            None,
            None,
        )
    ]
    first = lambda status=None: h(
        "",
        [member(16, 72000), member(17, 0, 4800, **lone), member(17, **lone)],
        [[1, 2]],
        status,
        [72000],
        head_of_household_eligible=False,
    )
    family = lambda status=None: h(
        "",
        [member(17, 72000, 12000), member(16), member(1)],
        [[0, 1]],
        status,
        [84000],
        head_of_household_eligible=False,
    )
    out["R1 reader's filer alone"] = [first()]
    out["R1 with another return entering SINGLE"] = [first(), first("SINGLE")]
    out["R2 reader's couple and baby alone"] = [family()]
    out["R2 with another return entering SINGLE"] = [family(), first("SINGLE")]
    for cents in (0, 0.01, 5):
        out[f"I 17+16 and baby with {cents} of interest, joint"] = [
            h(
                "",
                [*pair(), member(1, taxable_interest_income=cents)],
                [[0, 1]],
                "JOINT",
                [90000],
            )
        ]
    out["J 17+16 with a loss, joint"] = [
        h(
            "",
            [
                member(17, 80000, 0, short_term_capital_gains=-3000),
                member(16, 0, 10000),
            ],
            [[0, 1]],
            "JOINT",
            [87000],
        )
    ]
    return out


WORKER = r"""
import json, sys
from policyengine_us import Simulation
jobs = json.load(open(sys.argv[1])); done = []
for job in jobs:
    s = {k: {} for k in ("people", "tax_units", "marital_units", "households", "families", "spm_units")}
    for n, x in enumerate(job):
        y = x["year"]; names = [f"p{n}_{i}" for i in range(len(x["people"]))]
        for name, p in zip(names, x["people"]):
            s["people"][name] = {k: {y: v} for k, v in p.items()}
        paired = {i for c in x["couples"] for i in c}
        for g, c in enumerate(x["couples"] + [[i] for i in range(len(names)) if i not in paired]):
            s["marital_units"][f"m{n}_{g}"] = {"members": [names[i] for i in c]}
        for g, u in enumerate(x["units"]):
            t = {"members": [names[i] for i in u], **{k: {y: v} for k, v in x["more"].items()}}
            if x["status"]: t["filing_status"] = {y: x["status"]}
            if x["agi"]: t["adjusted_gross_income"] = {y: x["agi"][g]}
            s["tax_units"][f"t{n}_{g}"] = t
        s["households"][f"h{n}"] = {"members": names, "state_code": {y: "NM"}}
        s["families"][f"f{n}"] = {"members": names}; s["spm_units"][f"s{n}"] = {"members": names}
    sim = Simulation(situation=s)
    done.append([[round(float(v), 4) for v in sim.calculate(k, y)] for k in ("nm_net_capital_gains_deduction", "nm_income_tax")])
json.dump(done, open(sys.argv[2], "w"))
"""
