"""Made-up itemizing homes for policyengine-us#11146. Seed fixed, so both versions get the same homes."""
import random

STATES = ["VA"] * 45 + ["CO", "MD", "MO", "MT", "OR", "UT", "NE"] * 7 + ["IA", "HI", "ID", "NM", "SC", "ME"]
NAMES = {"VA": "VIRGINIA"}


def draw(seed, count, states, low, high):
    r = random.Random(seed)
    homes = []
    for number in range(count):
        state = r.choice(states)
        top = high if state == "VA" or low == "IA" else min(high, 420_000)
        status = r.choice(["SINGLE", "SINGLE", "JOINT", "JOINT", "HEAD_OF_HOUSEHOLD"])
        wages = r.choice([r.randrange(40_000, 200_000, 100), r.randrange(40_000, 200_000, 100), r.randrange(200_000, top, 100)])
        homes.append({
            "id": number, "state": state, "status": status, "wages": wages,
            "second": r.choice([0, r.randrange(10_000, 90_000, 100)]) if status == "JOINT" else 0,
            "age": r.choice([28, 35, 42, 51, 60, 67, 73]),
            "gifts": round(wages * r.choice([0.06, 0.12, 0.2, 0.3]) + r.choice([4_000, 9_000, 15_000]), 0),
            "medical": round(wages * r.choice([0, 0, 0, 0.05, 0.085, 0.12, 0.2]), 0),
            "real": r.choice([0, 2_500, 5_000, 8_000, 12_000, 20_000]),
            "personal": r.choice([0, 0, 0, 400, 1_500, 3_000]),
            "elect": r.choice(["", "", "", "", "INCOME_TAX", "SALES_TAX"]),
            "add": r.choice([0] * 8 + [5_000, 20_000]) if state == "VA" else 0,
            "sub": r.choice([0] * 8 + [5_000, 20_000]) if state == "VA" else 0,
            # Only for the runs that enter the taxes.
            "income_tax": round(wages * r.choice([0, 0.02, 0.035, 0.05, 0.06]), 0),
            "local_tax": round(wages * 0.01, 0) if state in ("MO", "MD", "OR") and r.random() < 0.5 else 0,
            "sales_tax": r.choice([700, 1_500, 3_200, 6_000, 9_000, 14_000]),
        })
    return homes


# name, homes, years, whether the homes enter the three tax amounts (calculated variables, so a run of their own)
def groups():
    nonfederal = ["IA"]
    return [
        ("plain", draw(11146, 800, STATES, "", 900_000), [2024, 2025, 2026], False),
        ("taxes entered", draw(11147, 800, STATES, "", 900_000), [2024, 2025, 2026], True),
        ("Iowa plain", draw(11148, 150, nonfederal, "IA", 420_000), [2017, 2018, 2019, 2020, 2021, 2022], False),
        ("Iowa taxes entered", draw(11149, 150, nonfederal, "IA", 420_000), [2017, 2018, 2019, 2020, 2021, 2022], True),
        # The two measured cases that ended further from the law.
        ("named", [
            {"id": 0, "state": "VA", "status": "SINGLE", "wages": 400_000, "second": 0, "age": 35, "gifts": 0, "medical": 60_000, "real": 24_000, "personal": 0, "elect": "", "add": 0, "sub": 0, "income_tax": 5_000, "local_tax": 0, "sales_tax": 11_000},
            {"id": 1, "state": "VA", "status": "SINGLE", "wages": 100_000, "second": 0, "age": 42, "gifts": 19_000, "medical": 15_000, "real": 0, "personal": 2_500, "elect": "", "add": 0, "sub": 0, "income_tax": 3_000, "local_tax": 0, "sales_tax": 0},
        ], [2024, 2025, 2026], True),
        ("named Iowa", [
            {"id": 0, "state": "IA", "status": "SINGLE", "wages": 98_000, "second": 0, "age": 38, "gifts": 12_000, "medical": 31_000, "real": 6_000, "personal": 0, "elect": "", "add": 0, "sub": 0, "income_tax": 0, "local_tax": 0, "sales_tax": 1_800},
        ], [2017, 2018, 2019, 2020], True),
    ]
