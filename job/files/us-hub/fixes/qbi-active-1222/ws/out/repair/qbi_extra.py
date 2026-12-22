"""The made-up tax units of qbi_units, plus estate income that qualifies and may be passive."""
import numpy as np
import qbi_units


def units(year):
    rng = np.random.default_rng([2212, year])
    out = qbi_units.units(year)
    for unit in out:
        for _, v in unit["members"]:
            v["estate_income_would_be_qualified"] = bool(rng.random() < 0.7)
            v["passive_estate_income"] = 0.0
            if v["estate_income"] and rng.random() < 0.6:
                v["passive_estate_income"] = qbi_units.cents(rng.choice([v["estate_income"], rng.uniform(-3000, 3000), 500, -500]))
            if rng.random() < 0.5:
                v["passive_partnership_s_corp_income"] = 0.0
    return out
