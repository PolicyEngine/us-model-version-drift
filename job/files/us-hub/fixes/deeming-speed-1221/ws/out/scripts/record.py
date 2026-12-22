"""Record every value a set of random households calculates, for an exact before-and-after comparison.

LABEL names the output file. Seeds are fixed, so two runs build the same households.
"""
import hashlib, os, pickle, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import numpy as np
import lib
from policyengine_us import Simulation

LABEL = os.environ["LABEL"]
ONLY = os.environ.get("ONLY", "")
OUT = "/w/us-hub/fixes/deeming-speed-1221/ws/out"
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
BRANCHING = "CO IN KS OH UT VA MO NH OK CA IL NY".split()
STATUSES = ["CITIZEN"] * 8 + ["LEGAL_PERMANENT_RESIDENT", "REFUGEE", "UNDOCUMENTED", "DACA", "PAROLED_ONE_YEAR", "ASYLEE"]

KEY = [
    "ssi", "medicaid_category", "is_medicaid_eligible", "medicaid", "household_net_income",
    "household_benefits",
    "ssi_unearned_income_deemed_from_ineligible_parent",
    "ssi_earned_income_deemed_from_ineligible_spouse",
    "ssi_unearned_income_deemed_from_ineligible_spouse",
    "ssi_income_deemed_from_ineligible_spouse",
    "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent",
    "medicaid_optional_senior_or_disabled_income_deemed_from_ineligible_spouse",
    "ssi_resources_deemed_from_ineligible_parent",
    "ssi_resources_deemed_from_ineligible_spouse",
    "ssi_blind_or_disabled_working_student_exclusion",
    "ssi_spousal_deeming_child_allocations",
    "ks_sspp", "ut_dhhs_ssp", "in_ssp", "oh_rss", "co_state_supplement", "co_oap",
    "is_parent", "msp_eligible", "household_state_benefits",
]
# True-or-false variables, read month by month where they are monthly.
FLAGS_READ = [
    "ks_sspp_eligible", "ut_dhhs_ssp_eligible", "in_ssp_rcap_eligible", "in_ssp_sapn_eligible", "oh_rss_eligible",
    "is_ssi_ineligible_spouse", "is_ssi_ineligible_parent", "is_ssi_ineligible_child", "is_ssi_eligible",
    "ssi_couple_computation_applies",
]


def months(rng, year, value, other=None):
    """A monthly input held in a random run of months."""
    start = int(rng.integers(1, 13))
    end = int(rng.integers(start, 13))
    return {f"{year}-{m:02d}": (value if start <= m <= end else other) for m in range(1, 13)}


def household(rng, year, state, flags):
    """``flags`` names the inputs every person gives: an input one person gives is false or zero for the others."""
    n_adults = int(rng.integers(1, 5))
    n_children = int(rng.choice([0, 1, 1, 2, 2, 3, 4, 7]))
    people = []
    for a in range(n_adults):
        people.append(dict(age=int(rng.choice([rng.integers(18, 23), rng.integers(23, 62), rng.integers(62, 90)])), child=False))
    for c in range(n_children):
        people.append(dict(age=int(rng.integers(0, 22)), child=True))
    n = len(people)
    ids = rng.random() < 0.7
    adults = list(range(n_adults))
    # Marriages, some of whose spouses file apart or live as teenagers.
    mu = {}
    order = list(rng.permutation(n_adults))
    if n_children and rng.random() < 0.1:
        order.append(n_adults)
    while len(order) >= 2 and rng.random() < 0.65:
        a, b = order.pop(), order.pop()
        mu[a] = mu[b] = f"c{a}"
    # Tax units: one, or adults spread over several with children following any adult.
    if rng.random() < 0.45:
        tu = [0] * n
    else:
        tu = [int(rng.integers(0, 3)) for _ in range(n)]
        if rng.random() < 0.6:
            for a in adults:
                for b in adults:
                    if a < b and mu.get(a) is not None and mu.get(a) == mu.get(b) and rng.random() < 0.6:
                        tu[b] = tu[a]
    out = []
    for i, q in enumerate(people):
        inputs = {}
        parents = []
        if ids:
            older = [k for k in range(n) if k != i and people[k]["age"] > q["age"]]
            if q["child"] or rng.random() < 0.25:
                k = min(int(rng.integers(0, 3)), len(older))
                parents = [int(x) for x in rng.choice(older, size=k, replace=False)] if k else []
                if len(parents) < 2 and rng.random() < 0.25:
                    parents.append(-int(rng.integers(1, 4)))
                if parents and rng.random() < 0.05:
                    parents = [parents[0], parents[0]]
        inputs["is_blind"] = bool(rng.random() < 0.2)
        disabled = bool(rng.random() < 0.35)
        inputs["is_disabled"] = disabled
        if "ssi_disabled" in flags:
            inputs["is_ssi_disabled"] = disabled
        inputs["is_full_time_student"] = bool(q["age"] < 25 and rng.random() < 0.6)
        inputs["is_female"] = bool(rng.random() < 0.5)
        work = rng.random() < (0.55 if q["age"] >= 16 else 0.08)
        inputs["employment_income"] = float(rng.integers(500, 45_000)) if work else 0.0
        if q["age"] >= 62 or rng.random() < 0.1:
            inputs["social_security_retirement" if q["age"] >= 62 else "social_security_disability"] = float(rng.integers(0, 24_000))
        if rng.random() < 0.15:
            inputs["interest_income"] = float(rng.integers(0, 3_000))
        if rng.random() < 0.05:
            inputs["pension_income"] = float(rng.integers(0, 12_000))
        inputs["immigration_status"] = str(rng.choice(STATUSES))
        if "resources" in flags:
            inputs["ssi_countable_resources"] = float(rng.choice([0, 0, 0, rng.integers(0, 6_000)]))
        if rng.random() < 0.3:
            inputs["social_security_birth_month"] = int(rng.integers(1, 13))
        inputs["takes_up_ssi_if_eligible"] = bool(rng.random() < 0.85)
        inputs["takes_up_medicaid_if_eligible"] = bool(rng.random() < 0.85)
        if rng.random() < 0.5:
            inputs["own_children_in_household"] = int(rng.integers(0, 3))
        if rng.random() < 0.12:
            inputs["ssi_lives_in_medical_treatment_facility"] = months(rng, year, True, False)
            inputs["ssi_medicaid_pays_majority_of_care"] = months(rng, year, True, False)
        if rng.random() < 0.05:
            inputs["receives_ssi"] = months(rng, year, True, False)
        if state == "IN" and rng.random() < 0.5:
            inputs["in_resides_in_licensed_residential_facility"] = months(rng, year, True, False)
        if state == "OH" and rng.random() < 0.5:
            inputs["oh_rss_certified"] = months(rng, year, True, False)
        if state == "MO" and "caretaker" in flags and q["age"] >= 18:
            inputs["mo_tanf_is_non_parent_caretaker"] = bool(rng.random() < 0.6)
        if rng.random() < 0.04:
            inputs["is_household_head"] = {"ETERNITY": True}
        if "roles" in flags:
            inputs["is_tax_unit_dependent"] = bool(q["child"] or rng.random() < 0.2)
        if "monthly" in flags:
            earned = inputs["employment_income"] / 6
            inputs["ssi_earned_income"] = months(rng, year, earned, 0.0)
            inputs["is_ssi_eligible"] = months(rng, year, True, False)
        out.append(dict(age=q["age"], tu=tu[i], mu=mu.get(i), parents=parents, inputs=inputs))
    return (state, out)


def digest(array):
    array = np.asarray(array)
    if array.dtype == object:  # Text is stored as references, so hash the text itself.
        array = np.array([str(item) for item in array])
    return hashlib.sha256(array.dtype.str.encode() + array.tobytes()).hexdigest()


def record(label, sit, year, results):
    t = time.time()
    try:
        sim = Simulation(tax_benefit_system=lib.system(), situation=sit)
        values = {}
        for name in ["household_net_income"] + KEY:
            values[name] = np.array(sim.calculate(name, year))
        for name in KEY:
            variable = lib.system().variables[name]
            if variable.definition_period == "month":
                for m in range(1, 13):
                    period = f"{year}-{m:02d}"
                    values[f"{name}@{period}"] = np.array(sim.calculate(name, period))
        for name in FLAGS_READ:
            if lib.system().variables[name].definition_period == "month":
                values[name] = np.array([sim.calculate(name, f"{year}-{m:02d}") for m in range(1, 13)])
            else:
                values[name] = np.array(sim.calculate(name, year))
        stored = {}
        for population in sim.populations.values():
            for name, holder in population._holders.items():
                for period in holder.get_known_periods():
                    array = holder.get_array(period, sim.branch_name)
                    if array is not None:
                        stored[(name, str(period))] = digest(array)
        results[label] = dict(values=values, stored=stored)
        note = f"{len(stored)} stored arrays"
    except Exception as error:
        results[label] = dict(error=f"{type(error).__name__}: {str(error)[:300]}")
        note = results[label]["error"]
    print(label, len(sit["people"]), "people", f"{time.time()-t:.1f}s", note, flush=True)


def crafted(year):
    """Cases random households rarely reach: a student under 22 with earnings or a loss in each role,
    an eligible couple with a student, a spouse in another household, and candidates for each supplement."""
    p = lib.p
    work = dict(employment_income=14_000.0)
    loss = dict(self_employment_income=-6_000.0)
    late = dict(ssi_earned_income={f"{year}-{m:02d}": (1_500.0 if m > 6 else -300.0) for m in range(1, 13)})
    blind = dict(is_blind=True)
    plain = []
    monthly = []
    for state in ("TX", "VA", "UT", "CO"):
        for number, earned in enumerate((work, loss, late)):
            into = monthly if number == 2 else plain
            student = dict(is_full_time_student=True, **earned)
            into += [
                (state, [p(45, mu="a", employment_income=20_000.0), p(44, mu="a"), p(15, parents=(0, 1), **blind, **student)]),
                (state, [p(45, mu="a", employment_income=20_000.0), p(44, mu="a"), p(9, parents=(0, 1), **blind), p(17, parents=(0, 1), **student), p(19, parents=(0, 1), **student)]),
                (state, [p(30, mu="a", **blind), p(20, mu="a", **student), p(2, parents=(0, 1))]),
                (state, [p(20, **student), p(1, parents=(0,), **blind), p(3, parents=(0,))]),
                (state, [p(21, mu="a", **blind, **student), p(20, mu="a", **blind, **student)]),
                (state, [p(21, mu="a", **blind, **student), p(20, mu="a", **student)]),
                (state, [p(30, tu=0, mu="a", **blind), p(20, tu=1, mu="a", **student)]),
            ]
    facility = dict(ssi_lives_in_medical_treatment_facility=True, ssi_medicaid_pays_majority_of_care=True)
    supplements = []
    for income in (0.0, 8_000.0, 14_000.0, 40_000.0):
        for age in (30, 70):
            for enrolls in (True, False):
                who = dict(is_blind=True, social_security_retirement=income, takes_up_medicaid_if_eligible=enrolls)
                supplements += [
                    ("KS", [p(age, **who, **facility)]),
                    ("UT", [p(age, **who, **facility)]),
                    ("IN", [p(age, **who, **facility)]),
                    ("IN", [p(age, **who, in_resides_in_licensed_residential_facility=True)]),
                    ("OH", [p(age, **who, oh_rss_certified=True)]),
                    ("VA", [p(age, **who, **facility)]),
                ]
    apart = lib.situation([("TX", [p(30, **blind)]), ("VA", [p(20, is_full_time_student=True, **work)]), ("TX", [p(70, **blind)]), ("TX", [p(68, employment_income=9_000.0)])], year=year)
    units = apart["marital_units"]
    names = [unit["members"][0] for unit in units.values()]
    apart["marital_units"] = {"first": {"members": names[:2]}, "second": {"members": names[2:]}}
    return {
        "students": lib.situation(plain, year=year),
        "student-months": lib.situation(monthly, year=year),
        "supplements": lib.situation(supplements, year=year),
        "spouses-apart": apart,
    }


FLAGS = ("ssi_disabled", "resources", "roles", "monthly")
OTHERS = [x for x in STATES if x not in ("CO", "IN", "KS", "OH", "UT", "VA", "MO")]
# (group, seed, year, households, state pool, has marital units, has parent ids, extra flags)
CASES = [
    ("a", 12738, 2027, 60, ["VA", "UT"], True, True, ()),
    ("b", 12739, 2027, 60, ["CO", "KS", "IN"], True, True, ()),
    ("c", 12740, 2027, 60, ["OH", "OK", "NH"], True, True, ()),
    ("c", 12741, 2027, 25, ["MO", "NY"], True, True, ("caretaker",)),
    ("d", 12742, 2027, 90, OTHERS, True, True, ()),
    ("e", 12743, 2026, 80, STATES, True, True, ()),
    ("f", 12744, 2027, 30, ["VA", "OH", "CA"], True, False, ()),
    ("g", 12745, 2027, 30, ["VA", "MO", "IL"], False, True, ()),
    ("g", 12746, 2027, 15, ["CO", "KS"], False, True, ()),
    ("h", 12747, 2027, 12, ["MO", "UT"], True, True, ("caretaker",)),
]
# One household alone, with inputs for tax roles and monthly amounts.
for k in range(30):
    CASES.append(("ijk"[k // 10], 20_000 + k, 2027 if k % 3 else 2026, 1, BRANCHING, k % 2 == 0, k % 5 != 4, None))



def main():
    """Record each case not already saved for LABEL, so a run cut short loses only its last case."""
    path = f"{OUT}/values-{LABEL}.pkl"
    results = pickle.load(open(path, "rb")) if os.path.exists(path) else {}
    def save():
        with open(path + ".part", "wb") as f:
            pickle.dump(results, f)
        os.replace(path + ".part", path)

    for year in (2026, 2027):
        for name, sit in crafted(year).items():
            if f"{name}-{year}" not in results:
                record(f"{name}-{year}", sit, year, results)
                save()
    for _, seed, year, n, pool, marital, ids, extra in CASES:
        if f"seed-{seed}" in results:
            continue
        rng = np.random.default_rng(seed)
        flags = {f for f in FLAGS if rng.random() < 0.5}
        if extra is None:
            flags.add("caretaker")
        else:
            flags = (flags - {"roles", "monthly"}) | set(extra)
        households = [household(rng, year, str(pool[i % len(pool)] if n > 1 else rng.choice(pool)), flags) for i in range(n)]
        record(f"seed-{seed}", lib.situation(households, year=year, marital_units=marital, ids=ids), year, results)
        save()
    print("ALL CASES SAVED", len(results), "households", sum(case[3] for case in CASES), flush=True)


if __name__ == "__main__":
    main()
