"""Made-up tax units, the same on every call: 3,000 units, fixed seed."""
import numpy as np

SEED = 1222
N = 3000
ACTIVE_SOURCES = ["self_employment_income", "s_corp_income", "partnership_income", "sstb_self_employment_income",
                  "farm_rent_income", "farm_operations_income", "rental_income", "estate_income"]
MONEY = ACTIVE_SOURCES + ["passive_partnership_s_corp_income", "employment_income", "w2_wages_from_qualified_business",
                          "unadjusted_basis_qualified_property", "qualified_reit_and_ptp_income", "long_term_capital_gains",
                          "self_employed_health_insurance_ald_person", "self_employed_pension_contribution_ald_person"]
FLAGS = ["partnership_s_corp_income_would_be_qualified", "business_is_qualified", "business_is_sstb",
         "sstb_self_employment_income_would_be_qualified"]


def cents(x):
    return round(float(x), 2)


def person(rng, year, joint, filer):
    p = {name: 0.0 for name in MONEY}
    p.update({FLAGS[0]: bool(rng.random() > 0.1), FLAGS[1]: bool(rng.random() > 0.06), FLAGS[2]: bool(rng.random() < 0.12), FLAGS[3]: bool(rng.random() > 0.04)})
    size = rng.choice(["near", "small", "large", "none"], p=[0.45, 0.3, 0.15, 0.1])
    base = 1030 if year == 2027 else 1000
    if size == "near":
        total = base * (0.5 if joint and rng.random() < 0.5 else 1) + rng.choice([0, 0.01, -0.01, 0.5, -0.5, 1, -1, 30, -30, 75, 150])
    elif size == "small":
        total = rng.uniform(-3000, 4000)
    elif size == "large":
        total = rng.uniform(-60_000, 400_000)
    else:
        total = 0.0
    if size != "none":
        k = int(rng.integers(1, 4))
        names = rng.choice(ACTIVE_SOURCES, size=k, replace=False)
        parts = [cents(rng.uniform(-1, 2) * total / k) for _ in range(k - 1)]
        parts.append(cents(total - sum(parts)))
        for name, part in zip(names, parts):
            p[name] += part
    if rng.random() < 0.6:  # passive income is part of partnership and S corporation income
        kind = rng.choice(["small", "round", "large"], p=[0.55, 0.25, 0.2])
        passive = {"small": lambda: rng.uniform(-3000, 3000), "round": lambda: rng.choice([-1000, -500, 1, 100, 500, 1000, 5000]),
                   "large": lambda: rng.uniform(-150_000, 250_000)}[kind]()
        p["passive_partnership_s_corp_income"] = cents(passive)
    if filer:
        low, high = ((330_000, 640_000) if joint else (170_000, 330_000)) if rng.random() < 0.55 else (0, 150_000)
        p["employment_income"] = cents(rng.uniform(low, high) / (2 if joint else 1))
    if rng.random() < 0.35:
        p["w2_wages_from_qualified_business"] = cents(rng.uniform(0, 100_000))
    if rng.random() < 0.2:
        p["unadjusted_basis_qualified_property"] = cents(rng.uniform(0, 200_000))
    if rng.random() < 0.08:
        p["qualified_reit_and_ptp_income"] = cents(rng.uniform(1, 3000))
    if rng.random() < 0.08:
        p["long_term_capital_gains"] = cents(rng.uniform(1, 90_000))
    if rng.random() < 0.15:
        p["self_employed_health_insurance_ald_person"] = cents(rng.uniform(0, 900))
    if rng.random() < 0.1:
        p["self_employed_pension_contribution_ald_person"] = cents(rng.uniform(0, 900))
    return p


def units(year):
    rng = np.random.default_rng([SEED, year])
    out = []
    for _ in range(N):
        kind = str(rng.choice(["SINGLE", "JOINT", "SEPARATE", "HEAD_OF_HOUSEHOLD", "JOINT+D"], p=[0.35, 0.3, 0.08, 0.12, 0.15]))
        joint = kind.startswith("JOINT")
        members = [("head", person(rng, year, joint, True))]
        if joint:
            members.append(("spouse", person(rng, year, joint, True)))
        if kind in ("HEAD_OF_HOUSEHOLD", "JOINT+D"):
            members.append(("dependent", person(rng, year, joint, False)))
        out.append({"status": kind.split("+")[0], "state": str(rng.choice(["TX", "MO", "IA", "CO"], p=[0.7, 0.1, 0.1, 0.1])), "members": members})
    return out
