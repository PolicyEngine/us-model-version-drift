"""Random households with shapes a hand-written test rarely has: tax units and marriages that cross households,
person ids used again in another household, ids that clash, parents who name each other, losses, support paid,
and inputs given by month."""
import collections
import sys

import numpy as np
from policyengine_us import CountryTaxBenefitSystem

sys.setrecursionlimit(20_000)
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
_SYSTEM = None


def system():
    global _SYSTEM
    if _SYSTEM is None:
        _SYSTEM = CountryTaxBenefitSystem()
    return _SYSTEM


def by_month(rng, year, first, second):
    cut = int(rng.integers(1, 13))
    return {f"{year}-{m:02d}": (first if m < cut else second) for m in range(1, 13)}


def person_inputs(rng, year, age, state, flags, role=None):
    x = {"age": age}
    if rng.random() < 0.3:
        x["is_blind"] = True
    if rng.random() < 0.3:
        x["is_disabled"] = True
        x["is_ssi_disabled"] = bool(rng.random() < 0.7)
    if age < 27 and rng.random() < 0.6:
        x["is_full_time_student"] = True
    # Zero, negative and missing income.
    kind = rng.integers(0, 6)
    if kind == 0:
        x["employment_income"] = 0.0
    elif kind in (1, 2):
        x["employment_income"] = float(np.round(rng.uniform(1, 38_000), 2))
    elif kind == 3:
        x["self_employment_income"] = float(np.round(rng.uniform(-15_000, 15_000), 2))
    elif kind == 4:
        x["employment_income"] = float(np.round(rng.uniform(1, 12_000), 2))
        x["self_employment_income"] = float(np.round(rng.uniform(-9_000, 0), 2))
    if rng.random() < 0.3:
        x[str(rng.choice(["veterans_benefits", "alimony_income", "child_support_received", "rental_income", "unemployment_compensation"]))] = float(np.round(rng.uniform(0, 9_000), 2))
    if rng.random() < 0.25:
        x["child_support_expense"] = float(np.round(rng.uniform(0, 7_000), 2))
    if rng.random() < 0.1:
        x["alimony_expense"] = float(np.round(rng.uniform(0, 5_000), 2))
    if age >= 60 or rng.random() < 0.1:
        x["social_security_retirement" if age >= 62 else "social_security_disability"] = float(np.round(rng.uniform(0, 14_000), 2))
    x["immigration_status"] = str(rng.choice(["CITIZEN"] * 6 + ["LEGAL_PERMANENT_RESIDENT", "UNDOCUMENTED", "REFUGEE"]))
    if rng.random() < 0.3:
        x["own_children_in_household"] = int(rng.integers(0, 4))
    if rng.random() < 0.15:
        x["receives_ssi"] = by_month(rng, year, True, False)
    if rng.random() < 0.15:
        x["ssi_receives_public_income_maintenance"] = True
    if rng.random() < 0.08:
        x["ssi_resource_deeming_waiver"] = by_month(rng, year, False, True)
    if "facility" in flags and rng.random() < 0.5:
        x["ssi_lives_in_medical_treatment_facility"] = by_month(rng, year, True, bool(rng.random() < 0.5))
        x["ssi_medicaid_pays_majority_of_care"] = by_month(rng, year, True, bool(rng.random() < 0.7))
        if state == "IN":
            x["in_resides_in_licensed_residential_facility"] = by_month(rng, year, bool(rng.random() < 0.5), True)
        if state == "OH":
            x["oh_rss_certified"] = by_month(rng, year, True, False)
    x["takes_up_ssi_if_eligible"] = bool(rng.random() < 0.9)
    x["takes_up_medicaid_if_eligible"] = bool(rng.random() < 0.9)
    if role == "parent":
        for name in ("employment_income", "self_employment_income"):
            x.pop(name, None)
        if rng.random() < 0.75:
            x["employment_income"] = float(np.round(rng.uniform(4_000, 70_000), 2))
        x["is_blind"] = bool(rng.random() < 0.2)
        x["is_disabled"] = x["is_ssi_disabled"] = False
        x["is_full_time_student"] = bool(age < 22 and rng.random() < 0.8)
    if role == "child":
        x["is_blind"] = bool(rng.random() < 0.55)
        if rng.random() < 0.6:
            for name in ("self_employment_income", "social_security_disability", "social_security_retirement"):
                x.pop(name, None)
            x["employment_income"] = float(rng.integers(0, 40_000)) if age >= 14 and rng.random() < 0.7 else 0.0
    if "facility" in flags and rng.random() < 0.6:  # Someone poor enough for SSI at the facility rate.
        for name in ("employment_income", "self_employment_income", "veterans_benefits", "alimony_income", "child_support_received", "rental_income", "unemployment_compensation", "social_security_retirement", "social_security_disability"):
            x.pop(name, None)
        x["is_blind"] = True
        if rng.random() < 0.4:
            x["social_security_disability"] = float(rng.integers(11_000, 18_000))
    if "resources" in flags:
        x["ssi_countable_resources"] = float(rng.integers(0, 5_000))
    if "caretaker" in flags and state == "MO" and age >= 18:
        x["mo_tanf_is_non_parent_caretaker"] = bool(rng.random() < 0.5)
    if "roles" in flags:
        x["is_tax_unit_dependent"] = bool(age < 18 or rng.random() < 0.25)
    if "earned_months" in flags:
        x["ssi_earned_income"] = {f"{year}-{m:02d}": float(np.round(rng.uniform(-500, 4_000), 2)) for m in range(1, 13)}
    if "eligible_months" in flags:
        x["is_ssi_eligible"] = by_month(rng, year, bool(rng.random() < 0.5), True)
    if "child_allocation_year" in flags:
        x["ssi_ineligible_child_allocation"] = float(rng.integers(0, 6_000))
    if "child_allocation_months" in flags:
        x["ssi_ineligible_child_allocation_monthly"] = by_month(rng, year, float(rng.integers(0, 600)), float(rng.integers(0, 600)))
    if "parent_allocation" in flags:
        x["ssi_ineligible_parent_allocation"] = float(rng.integers(0, 15_000))
    if "ineligible_parent" in flags:
        x["is_ssi_ineligible_parent"] = bool(age >= 18 and rng.random() < 0.6)
    if "student_exclusion_months" in flags:
        x["ssi_blind_or_disabled_working_student_exclusion_monthly"] = {f"{year}-{m:02d}": float(rng.integers(0, 2_500)) for m in range(1, 6)}
    if "enrolled" in flags:
        x["medicaid_enrolled"] = bool(rng.random() < 0.5)
    if "supplement_enrolled" in flags:
        x["medicaid_enrolled_for_ssi_state_supplement"] = bool(rng.random() < 0.5)
    if "parent_flag" in flags:
        x["is_parent"] = bool(rng.random() < 0.4)
    # Relationship inputs given by month, though the variables are annual.
    if "monthly_dependent" in flags:
        x["is_tax_unit_dependent"] = by_month(rng, year, bool(age < 18), bool(rng.random() < 0.5))
    if "monthly_parent_flag" in flags:
        x["is_parent"] = by_month(rng, year, bool(age >= 18), bool(rng.random() < 0.5))
    return x


def batch(seed, year, groups, states, flags=(), omit=(), ids="mixed", big=False):
    """One situation. ``omit`` names entities left out of it."""
    rng = np.random.default_rng(seed)
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    serial = 0
    for g in range(groups):
        n_house = 1 if big else int(rng.choice([1, 1, 2, 3]))
        people = []  # (name, household, age)
        family = {}  # Household: how many parents stand first in it.
        for h in range(n_house):
            size = int(rng.integers(12, 23)) if big else int(rng.choice([1, 2, 3, 3, 4, 5, 6, 8]))
            state = str(rng.choice(states))
            names = [f"g{g}h{h}p{i}" for i in range(size)]
            house = {"members": names}
            if "monthly_state" in flags:
                house["state_code"] = by_month(rng, year, state, str(rng.choice(states)))
            else:
                house["state_code"] = {year: state}
            s["households"][f"g{g}h{h}"] = house
            if size >= 2 and rng.random() < 0.5:
                family[h] = 2 if size >= 3 and rng.random() < 0.7 else 1
            for i, name in enumerate(names):
                age = int(rng.choice([rng.integers(0, 18), rng.integers(0, 22), rng.integers(18, 50), rng.integers(50, 90)]))
                if h in family:
                    age = int(rng.integers(17, 23) if rng.random() < 0.25 else rng.integers(23, 60)) if i < family[h] else int(rng.integers(0, 22))
                people.append((name, h, age, state, i))
        style = str(rng.choice(["unique", "again", "clash"])) if ids == "mixed" else ids
        number = {}
        for name, h, age, state, i in people:
            serial += 1
            if style == "again":
                number[name] = i + 1  # The next household starts at 1 again.
            elif style == "clash":
                number[name] = 500_000 + g * 100 + int(rng.integers(0, max(2, len(people) - 1)))
            else:
                number[name] = 10_000 + serial
        for name, h, age, state, i in people:
            role = None if h not in family else "parent" if i < family[h] else "child"
            values = person_inputs(rng, year, age, state, flags, role)
            if ids != "none":
                values["person_id"] = number[name]
                if rng.random() < 0.7:
                    everyone = [q for q in people if q[0] != name]
                    home = [q for q in everyone if q[1] == h]
                    older = [q for q in home if q[2] > age + 12]
                    pool = older if older and rng.random() < 0.7 else home if home and rng.random() < 0.6 else everyone
                    slots = []
                    for _ in range(2):
                        draw = rng.random()
                        if draw < 0.62 and pool:
                            slots.append(number[pool[int(rng.integers(0, len(pool)))][0]])
                        elif draw < 0.70:
                            slots.append(int(rng.choice([-5, -17, 7_777_777])))  # Someone not in the simulation.
                        elif draw < 0.73:
                            slots.append(number[name])  # Names oneself.
                        else:
                            slots.append(0)
                    if role == "child" and rng.random() < 0.9:
                        first = [q for q in people if q[1] == h][: family[h]]
                        slots = [number[q[0]] for q in first] + [0] * (2 - family[h])
                        rng.shuffle(slots)
                        slots = [int(v) for v in slots]
                    if role == "parent" and rng.random() < 0.8:
                        slots = [0, 0]
                    values["parent_1_id"], values["parent_2_id"] = slots
                    if "monthly_parent" in flags:
                        values["parent_1_id"] = by_month(rng, year, slots[0], slots[1])
            s["people"][name] = {k: v if isinstance(v, dict) else {year: v} for k, v in values.items()}

        def split(kind, chance_across, most):
            units = collections.OrderedDict()
            for name, h, age, state, i in people:
                key = (h, int(rng.integers(0, most)))
                if n_house > 1 and rng.random() < chance_across:
                    key = (int(rng.integers(0, n_house)), 0)
                units.setdefault(key, []).append(name)
            for number_, members in enumerate(units.values()):
                s[kind][f"g{g}{kind}{number_}"] = {"members": members}

        split("tax_units", 0.0 if style == "again" else 0.12, int(rng.integers(1, 4)))
        split("spm_units", 0.0, int(rng.integers(1, 3)))
        split("families", 0.0, int(rng.integers(1, 3)))
        # Couples at home, couples who live apart, and units of three.
        left = [q for q in people if q[2] >= 15]
        rng.shuffle(left)
        taken, number_ = set(), 0
        for h, count in family.items():
            pair = [q for q in people if q[1] == h][:2]
            if count == 2 and rng.random() < 0.8 and all(q in left for q in pair):
                s["marital_units"][f"g{g}m{number_}"] = {"members": [q[0] for q in pair]}
                taken |= {q[0] for q in pair}
                left = [q for q in left if q not in pair]
                number_ += 1
        while left:
            size = int(rng.choice([1, 2, 2, 2, 3], p=[0.25, 0.25, 0.25, 0.2, 0.05]))
            first = left.pop()
            mates = [q for q in left if q[1] == first[1]] if rng.random() < 0.85 else list(left)
            members = [first] + mates[: size - 1]
            left = [q for q in left if q not in members]
            s["marital_units"][f"g{g}m{number_}"] = {"members": [str(q[0]) for q in members]}
            taken |= {str(q[0]) for q in members}
            number_ += 1
        for name, *_ in people:
            if name not in taken:
                s["marital_units"][f"g{g}m{number_}"] = {"members": [name]}
                number_ += 1
    for kind in omit:
        del s[kind]
    return s


ALL = STATES
SUPPLEMENT = "KS UT IN OH".split()
PLAIN = [s for s in STATES if s not in ("CO", "VA", "MO")]
# (name, seed, year, groups, states, flags, omit, ids, big)
CASES = []
_flags = [(), ("resources",), ("roles",), ("earned_months",), ("eligible_months",), ("child_allocation_year",), ("child_allocation_months",),
          ("parent_allocation",), ("ineligible_parent",), ("student_exclusion_months",), ("parent_flag",), ("facility",), ("facility", "enrolled"),
          ("facility", "supplement_enrolled"), ("earned_months", "eligible_months", "resources")]
for k, flags in enumerate(_flags):
    CASES.append((f"plain{k}", 71_000 + k, 2027 if k % 3 else 2026, 9, PLAIN if k % 2 else ALL, flags, (), "mixed", False))
for k in range(24):
    CASES.append((f"supplement{k}", 72_000 + k, (2026, 2027)[k % 2], 6, SUPPLEMENT, ("facility",) + ((), ("roles",), ("resources",), ("eligible_months",))[k % 4], (), "mixed", False))
for k in range(4):
    CASES.append((f"hard{k}", 73_000 + k, 2027, 5, ["VA", "MO", "CO", "UT"], ("caretaker",) if k % 2 else (), (), "mixed", False))
for k, omit in enumerate([("marital_units",), ("marital_units", "families"), ("spm_units",), ("marital_units", "spm_units", "families")]):
    CASES.append((f"omit{k}", 74_000 + k, 2027, 6, PLAIN, (), omit, "mixed", False))
for k in range(3):
    CASES.append((f"big{k}", 75_000 + k, 2027, 2, ["TX", "NY", "CA", "PA"], (), (), "mixed", True))
for k in range(2):
    CASES.append((f"noids{k}", 76_000 + k, 2027, 8, PLAIN, (), (), "none", False))
for k, year in enumerate([2019, 2024, 2025, 2028]):
    CASES.append((f"year{year}", 77_000 + k, year, 6, PLAIN, ("earned_months",) if k % 2 else (), (), "mixed", False))
for k in range(48):
    CASES.append((f"alone{k}", 78_000 + k, (2027, 2026)[k % 2], 1, ALL, ("roles",) if k % 4 == 0 else (), ("marital_units",) if k % 4 == 1 else (), "mixed", False))
for k, state in enumerate(STATES):  # Every state on its own.
    CASES.append((f"state{state}", 80_000 + k, (2027, 2026)[k % 2], 4, [state], (), (), "mixed", False))
for k in range(20):
    CASES.append((f"more{k}", 81_000 + k, (2027, 2026)[k % 2], 12, PLAIN, _flags[k % len(_flags)], (), "mixed", False))
CASES.sort(key=lambda case: case[0].startswith(("hard", "big")))  # The slow ones last.
# Annual relationship and state inputs given month by month. Reported apart from the rest.
MONTHLY = [
    ("months-dependent", 79_000, 2027, 8, PLAIN, ("monthly_dependent",), (), "unique", False),
    ("months-parent-id", 79_001, 2027, 8, PLAIN, ("monthly_parent",), (), "unique", False),
    ("months-parent-flag", 79_002, 2027, 8, PLAIN, ("monthly_parent_flag",), (), "unique", False),
    ("months-state", 79_003, 2027, 10, SUPPLEMENT + ["TX"], ("monthly_state", "facility"), (), "unique", False),
    ("months-state-2026", 79_004, 2026, 10, SUPPLEMENT + ["TX"], ("monthly_state", "facility"), (), "unique", False),
]


def make(case):
    name, seed, year, groups, states, flags, omit, ids, big = case
    return batch(seed, year, groups, states, flags, omit, ids, big)
