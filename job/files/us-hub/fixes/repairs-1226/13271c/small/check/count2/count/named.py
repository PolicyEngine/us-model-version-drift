"""Households worked out by hand: name, year, people, bill, law if the bill is owed, main by hand, now by hand."""


def spell(year, *parts):
    row = {f"{year}-{m:02}": 0 for m in range(1, 13)}
    for a, b, amount in parts:
        row.update({f"{year}-{m:02}": amount for m in range(a, b + 1)})
    return row


def ssi(year, age, *parts, **more):
    return {"age": {str(year): age}, "meets_ssi_disability_criteria": {str(year): True}, "ssi": spell(year, *parts), **{k: {str(year): v} for k, v in more.items()}}


def other(year, age, pay=None, **more):
    row = {"age": {str(year): age}, "ssi": spell(year), **{k: {str(year): v} for k, v in more.items()}}
    if pay is not None:
        row["employment_income"] = {str(year): pay}
    return row


def three(year, pay):
    return [ssi(year, 38, (5, 12, 900)), ssi(year, 41, (7, 12, 550)), other(year, 44, pay)]


def brother(first):
    return [ssi(2026, 45, (first, 12, 994)), other(2026, 50, 24000)]


def both_ssi(first):
    return [ssi(2026, 33, (1, 12, 211.5), employment_income=19800), ssi(2026, 36, (first, 12, 211.5), employment_income=19800)]


COOLING = [
    ("N1 Three siblings, $2,615 a month, SSI of $900 from May and $550 from July: July counts $3,415, the limit", 2026, three(2026, 31380), 1000, 365, 0, 365),
    ("N2 The same, $2,615.49 a month, rounded to $2,615", 2026, three(2026, 31385.88), 1000, 365, 0, 365),
    ("N3 The same, $2,615.50 a month, rounded to $2,616: $3,416", 2026, three(2026, 31386), 1000, 0, 0, 0),
    ("N4 Summer of 2025, $2,531 a month: July counts $3,331, the limit", 2025, three(2025, 30372), 1000, 365, 0, 365),
    ("N5 The same, $2,532 a month: $3,332", 2025, three(2025, 30384), 1000, 0, 0, 0),
    ("N6 Summer of 2024, $2,427 a month: July counts $3,227, the limit", 2024, three(2024, 29124), 1000, 600, 0, 600),
    ("N7 The same, $2,428 a month: $3,228", 2024, three(2024, 29136), 1000, 0, 0, 0),
    ("N8 Brother with SSI of $994 from June, sister earns $2,000 a month", 2026, brother(6), 1200, 365, 365, 365),
    ("N9 The same, SSI from July", 2026, brother(7), 1200, 365, 0, 365),
    ("N10 The same, SSI from August", 2026, brother(8), 1200, 365, 0, 0),
    ("N11 Two sisters who both work and get SSI, one from January, one from July: no limit", 2026, both_ssi(7), 1200, 365, 0, 365),
    ("N12 The same, the second from September", 2026, both_ssi(9), 1200, 0, 0, 0),
    ("N13 Woman aged 63, $1,900 a month, no SSI (must not move)", 2026, [other(2026, 63, 22800)], 1200, 365, 365, 365),
    ("N14 Couple and child of 8, $3,000 a month, nobody vulnerable (must not move)", 2026, [other(2026, 35, 12000), other(2026, 34, 24000), other(2026, 8)], 1200, 0, 0, 0),
    ("N15 Couple and child of 3, exactly $40,980 a year in cents, $3,415 a month", 2026, [other(2026, 35, 14700.36), other(2026, 34, 26279.64), other(2026, 3)], 900, 365, 0, 365),
    ("N16 The same, a cent less a year", 2026, [other(2026, 35, 14700.36), other(2026, 34, 26279.63), other(2026, 3)], 900, 365, 365, 365),
    ("N17 The same, a cent more a year", 2026, [other(2026, 35, 14700.36), other(2026, 34, 26279.65), other(2026, 3)], 900, 365, 0, 0),
    ("N18 SSI of $994 until June and $100 since, second SSI of $200 from July, $3,180 a month: only August's application passes", 2026, [ssi(2026, 38, (5, 6, 994), (7, 12, 100)), ssi(2026, 41, (7, 12, 200)), other(2026, 44, 38160)], 1000, 365, 0, 365),
    ("N19 Mother earns $2,000 a month, child of 10 with SSI of $994 from July", 2026, [other(2026, 40, 24000), ssi(2026, 10, (7, 12, 994))], 1200, 365, 0, 365),
    ("G1 Mother aged 62 earns $2,700 a month, daughter got SSI of $994 in January only", 2026, [other(2026, 62, 32400), ssi(2026, 38, (1, 1, 994))], 1200, 365, 0, 0),
    ("G2 Mother of a child of 4 earns $3,325 a month, her sister $50 a month and SSI of $994 in January only", 2026, [other(2026, 33, 39900), other(2026, 4), ssi(2026, 38, (1, 1, 994), employment_income=600)], 1200, 365, 0, 0),
    ("G3 The first home without the SSI in January", 2026, [other(2026, 62, 32400), other(2026, 38)], 1200, 365, 365, 365),
]


def situation(people, year, bill):
    names = [f"p{i}" for i in range(len(people))]; y = str(year)
    return {"people": dict(zip(names, people)), "marital_units": {f"m{n}": {"members": [n]} for n in names},
            "spm_units": {"s": {"members": names, "tanf": {y: 0}, "has_cooling_expense": {y: True}, "pre_subsidy_electricity_expense": {y: bill}}},
            "tax_units": {"t": {"members": names}}, "families": {"f": {"members": names}},
            "households": {"h": {"members": names, "state_code": {y: "VA"}, "county": {y: "FAIRFAX_COUNTY_VA"}}}}


# Fuel for 2026: SSI for last fall is the amount that the wages of that year give.
FUEL_ROW = ("F1 Aged 52, earned $800 a month and got SSI of $609.50 in 2025, earns $30,000 in 2026: 1,410 - 50 = $1,360, 69.5 percent of $1,956", 2026,
            [{"age": {"2025": 51, "2026": 52}, "meets_ssi_disability_criteria": {"2025": True, "2026": True}, "employment_income": {"2025": 9600, "2026": 30000},
              "ssi": {**spell(2025, (1, 12, 609.5)), **spell(2026)}}], 367.40, 0, 367.40)


def fuel_situation(people):
    s = situation(people, 2026, 1200); s["spm_units"]["s"].update({"tanf": {"2025": 0, "2026": 0}, "heating_type": {"2026": "NATURAL_GAS"}, "gas_expense": {"2026": 850}})
    s["households"]["h"]["state_code"] = {"2025": "VA", "2026": "VA"}
    return s
