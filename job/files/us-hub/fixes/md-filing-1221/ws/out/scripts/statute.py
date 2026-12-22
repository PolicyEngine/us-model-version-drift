"""Random Maryland households against a second reading of Tax-General 10-805 and 26 USC 6012, written without the formulas.

Amounts are in cents, taken from the inputs. The only model values used are taxable Social Security (to know whether the federal
test can be compared) and the results under test. Then: with the filing answer forced to true, a household that must file keeps
every Maryland amount, and one that need not has no State or county tax."""
import random
import sys

import numpy as np

from policyengine_us import Simulation

BASIC = {2021: (12550, 25100, 18800), 2022: (12950, 25900, 19400), 2023: (13850, 27700, 20800),
         2024: (14600, 29200, 21900), 2025: (15750, 31500, 23625), 2026: (16100, 32200, 24150)}
AGED = {2021: (1700, 1350), 2022: (1750, 1400), 2023: (1850, 1500), 2024: (1950, 1550), 2025: (2000, 1600), 2026: (2050, 1650)}
FLOOR = {2021: (1100, 350), 2022: (1150, 400), 2023: (1250, 400), 2024: (1300, 450), 2025: (1350, 450), 2026: (1350, 450)}
STATUS = ["SINGLE", "JOINT", "HEAD_OF_HOUSEHOLD", "SEPARATE", "SURVIVING_SPOUSE"]


def level(y, h):
    """The amount in 6012(a)(1)(A) and (B): basic standard deduction plus one age amount for each spouse 65 or over."""
    s = h["status"]
    if s == "SEPARATE":
        return 0
    base = BASIC[y][{"SINGLE": 0, "JOINT": 1, "SURVIVING_SPOUSE": 1, "HEAD_OF_HOUSEHOLD": 2}[s]]
    extra = AGED[y][0 if s in ("SINGLE", "HEAD_OF_HOUSEHOLD") else 1]
    return base + extra * ((h["age"] >= 65) + (s == "JOINT" and h["spouse_age"] >= 65))


def must_file(y, h):
    federal = h["wage"] + h["interest"]
    modified = federal + h["added"]
    amount = level(y, h)
    if h["claimed"] and h["status"] == "SINGLE":
        return modified > amount  # 10-805(b)
    if modified > amount:
        return True  # 10-805(a)(2)
    if h["status"] == "SEPARATE":
        return federal > 0 or y >= 2026  # 10-805(a)(1): no exception in 6012
    if h["claimed"]:  # a joint filer or head of household whom someone else can claim: the 63(c)(5) deduction
        cap = BASIC[y][{"JOINT": 1, "SURVIVING_SPOUSE": 1, "HEAD_OF_HOUSEHOLD": 2}[h["status"]]]
        limited = min(cap, max(FLOOR[y][0], h["wage"] + FLOOR[y][1]))
        extra = amount - cap
        if federal > limited + extra:
            return True
        # unearned income test: 6012(f)(2)(D) for couples to 2025, (a)(1)(C)(i)(I) otherwise, with the claimed person's own age amount
        own = AGED[y][0 if h["status"] == "HEAD_OF_HOUSEHOLD" else 1] * (h["age"] >= 65)
        if h["interest"] > FLOOR[y][0] + (0 if h["status"] == "JOINT" and y < 2026 else own):
            return True
        if y >= 2026 and h["status"] == "JOINT":
            return True  # the other spouse loses (iv), and no gross income is "less than" zero
        return y >= 2026 and federal >= limited + extra
    return y >= 2026 and federal >= amount  # 6012(a)(1)(A): "less than"


def household(rng, y):
    s = rng.choices(STATUS, [4, 3, 3, 3, 1])[0]
    h = dict(status=s, age=rng.choice([20, 40, 64, 65, 80]), spouse_age=rng.choice([30, 64, 65, 80]), claimed=rng.random() < 0.25)
    amount = level(y, h) or BASIC[y][0]
    total = rng.choice([0, 3_000, 9_000, amount - 1, amount, amount + 1, amount, rng.randrange(0, 60_000), rng.randrange(0, 60_000)])
    h["added"] = rng.choice([0, 0, 0, min(total, 500), min(total, 2_000)])
    h["interest"] = rng.choice([0, 0, min(total - h["added"], 1_000), min(total - h["added"], 1_400), min(total - h["added"], 5_000)])
    h["wage"] = total - h["added"] - h["interest"]
    h["ss"] = rng.choice([0, 0, 0, rng.randrange(1, 60_000)]) if h["age"] >= 64 else 0
    h["apart"] = rng.random() < 0.5
    return h


def situation(data, y, forced):
    s = {k: {} for k in ["people", "tax_units", "spm_units", "families", "marital_units", "households"]}
    for i, h in enumerate(data):
        who = [f"a{i}"]
        s["people"][who[0]] = {"age": {y: h["age"]}, "employment_income": {y: h["wage"]}, "taxable_interest_income": {y: h["interest"]},
                               "social_security": {y: h["ss"]}, "claimable_as_dependent_on_another_return": {y: h["claimed"]},
                               "is_tax_unit_head": {y: True}}
        s["marital_units"][f"m{i}"] = {"members": [who[0]]}
        if h["status"] == "JOINT":
            who.append(f"b{i}")
            s["people"][who[1]] = {"age": {y: h["spouse_age"]}, "is_tax_unit_spouse": {y: True}}
            s["marital_units"][f"m{i}"]["members"] = list(who)
        if h["status"] in ("HEAD_OF_HOUSEHOLD", "SURVIVING_SPOUSE"):
            who.append(f"c{i}")
            s["people"][who[1]] = {"age": {y: 9}, "is_tax_unit_dependent": {y: True}}
            s["marital_units"][f"n{i}"] = {"members": [who[1]]}
        unit = {"members": who, "filing_status": {y: h["status"]}, "md_other_additions": {y: h["added"]},
                "cohabitating_spouses": {y: h["status"] == "SEPARATE" and not h["apart"]}}
        if forced:
            unit["md_must_file"] = {y: True}
        s["tax_units"][f"t{i}"] = unit
        s["spm_units"][f"s{i}"] = {"members": who}
        s["families"][f"f{i}"] = {"members": who}
        s["households"][f"h{i}"] = {"members": who, "state_code": {y: "MD"}, "county": {y: "BALTIMORE_CITY_MD"}}
    return s


NAMES = ["md_income_tax_before_credits", "md_local_income_tax_before_credits", "md_income_tax", "md_refundable_eitc",
         "md_local_income_tax_before_refundable_credits"]
bad = 0
for y in sorted(BASIC):
    rng = random.Random(y)
    data = [household(rng, y) for _ in range(1500)]
    rule, plain = (Simulation(situation=situation(data, str(y), f)) for f in (False, True))
    got = np.asarray(rule.calculate("md_must_file", y)).astype(bool)
    want = np.array([must_file(y, h) for h in data])
    taxable = np.asarray(rule.calculate("taxable_social_security", y, map_to="tax_unit"))
    # With taxable Social Security the model compares the level only, so a filer the federal test alone would reach can differ:
    # someone who can be claimed (not single), or federal income exactly at the level from 2026. Those are counted, not failed.
    known = (taxable > 0) & (want & ~got)
    wrong = (got != want) & ~known
    r = {n: np.asarray(rule.calculate(n, y)).astype(float) for n in NAMES}
    p = {n: np.asarray(plain.calculate(n, y)).astype(float) for n in NAMES}
    kept = max(np.abs(r[n] - p[n])[got].max() for n in NAMES)
    zero = max(np.abs(r[n])[~got].max() for n in NAMES[:2])
    at = np.array([h["wage"] + h["interest"] + h["added"] == (level(y, h) or -1) for h in data])
    print(f"{y}: {len(data)} households, {int(want.sum())} must file, {int(at.sum())} exactly at the level, "
          f"{int(wrong.sum())} wrong, {int(known.sum())} known gaps, kept {kept:.4f}, zero {zero:.4f}")
    for i in list(np.flatnonzero(wrong)[:8]) + list(np.flatnonzero(known)[:4]):
        print("   ", "WRONG" if wrong[i] else "known", data[i], "want", want[i], "got", got[i], "gross",
              rule.calculate("md_gross_income", y)[i], "level", rule.calculate("md_minimum_filing_level", y)[i])
    bad += int(wrong.sum()) + (kept > 0.02) + (zero > 0)
print("failures:", bad)
sys.exit(bool(bad))
