"""Pointed checks on one checkout: hand sums from 20 CFR 416.1160-1166, a move in mid-year, inputs changed after a
calculation or in a branch, reforms, several years in one simulation. Each result is kept to compare the checkouts."""
import json, os, sys, time, traceback
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/check/scripts")
import numpy as np
import policyengine_us
import ck_hh
from policyengine_us import Simulation
from policyengine_core.reforms import Reform

LABEL, GROUP = os.environ["CK_LABEL"], os.environ.get("CK_GROUP", "")
OUT = "/w/us-hub/fixes/deeming-speed-1221/ws/out/check"
assert ("deeming-speed-1221-base" in policyengine_us.__file__) == (LABEL == "base")
RESULTS, NOTES = {}, []


def months(year, f):
    return {f"{year}-{m:02d}": f(m) for m in range(1, 13)}


def person(age, marital=None, tax=0, parents=(), **inputs):
    return dict(age=age, marital=marital, tax=tax, parents=parents, inputs=inputs)


def build(*households, year=2027, first_id=None):
    """(state, people). first_id=None numbers everyone apart; an integer makes every household count from it."""
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "marital_units", "households")}
    row = 0
    for h, (state, people) in enumerate(households):
        start = row + 1 if first_id is None else first_id
        names = [f"h{h}p{i}" for i in range(len(people))]
        for i, q in enumerate(people):
            values = {"age": q["age"], "person_id": start + i}
            for slot, parent in enumerate(q["parents"]):
                values[f"parent_{slot + 1}_id"] = start + parent
            values.update(q["inputs"])
            s["people"][names[i]] = {k: v if isinstance(v, dict) else {year: v} for k, v in values.items()}
            s["tax_units"].setdefault(f"h{h}t{q['tax']}", {"members": []})["members"].append(names[i])
            m = q["marital"] if q["marital"] is not None else f"own{i}"
            s["marital_units"].setdefault(f"h{h}m{m}", {"members": []})["members"].append(names[i])
        s["spm_units"][f"h{h}s"] = {"members": names}
        s["families"][f"h{h}f"] = {"members": names}
        s["households"][f"h{h}h"] = {"members": names, "state_code": state if isinstance(state, dict) else {year: state}}
        row += len(people)
    return s


def simulate(situation, **kwargs):
    if "reform" not in kwargs:
        kwargs["tax_benefit_system"] = ck_hh.system()
    return Simulation(situation=situation, **kwargs)


def plain(array):
    return [str(v) if isinstance(v, (str, bytes)) or not np.isscalar(v) else float(v) for v in np.asarray(array).tolist()]


def keep(name, array):
    RESULTS[name] = plain(array)


def attempt(function):
    start = time.time()
    try:
        function()
        print("ok", function.__name__, f"{time.time() - start:.0f}s", flush=True)
    except Exception as error:
        RESULTS[f"{function.__name__} raised"] = [f"{type(error).__name__}: {str(error)[:300]}"]
        print("RAISED", function.__name__, type(error).__name__, str(error)[:300], flush=True)
        traceback.print_exc(limit=-4, file=sys.stdout)
    json.dump(dict(results=RESULTS, notes=NOTES), open(f"{OUT}/ck-leads-{LABEL}{GROUP}.json", "w"), indent=1)


# ---------- hand sums, 2027: individual 1,029, couple 1,544, difference 515, student 2,500 a month and 10,080 a year ----------
I, C, A = 1_029.0, 1_544.0, 515.0


def parental(unearned, earned, allocations, parents):
    """416.1165(a)-(d): what is left to deem after the children's allocations and the parents' own."""
    left = max(0, allocations - unearned)
    unearned, earned = max(0, unearned - allocations), max(0, earned - left)
    rest = max(0, 20 - unearned)
    unearned, earned = max(0, unearned - 20), max(0, earned - rest)
    return max(0, unearned + max(0, earned - 65) / 2 - (C if parents == 2 else I))


def child_benefit(deemed, own_unearned=0.0):
    return max(0, I - max(0, deemed + own_unearned - 20))


def spousal(unearned, earned, allocations, own_unearned=0.0):
    """416.1163(b)-(e): the claimant's benefit, and what is left over for a child under 416.1166(e)(2)."""
    alone = max(0, I - max(0, own_unearned - 20))
    left = max(0, allocations - unearned)
    unearned, earned = max(0, unearned - allocations), max(0, earned - left)
    if unearned + earned <= A:
        return alone, 0.0
    total = unearned + own_unearned
    countable = max(0, total - 20) + max(0, max(0, earned - max(0, 20 - total)) - 65) / 2
    benefit = min(alone, max(0, C - countable))
    return benefit, max(0, countable - C)


def student(earned, month):
    """416.1112(c)(3): 2,500 a month until 10,080 is used."""
    used = sum(min(2_500, earned) for _ in range(month - 1))
    used = min(used, 10_080)
    return earned - min(earned, 2_500, 10_080 - used)


def hand(name, people, position, expected, state="TX"):
    sim = simulate(build((state, people)))
    got = [float(sim.calculate("ssi", f"2027-{m:02d}")[position]) for m in range(1, 13)]
    want = [expected(m) if callable(expected) else expected for m in range(1, 13)]
    ok = all(abs(g - w) < 0.02 for g, w in zip(got, want))
    keep(f"hand {name}", got)
    print("HAND", "agrees" if ok else "DIFFERS", name, "| model", [round(v, 2) for v in got[:6]], "| hand", [round(v, 2) for v in want[:6]], flush=True)


Y = 12
MOTHER, FATHER = 0, 1


def parents(earned=0, unearned=0, **more):
    return [person(40, marital="c", unemployment_compensation=unearned * Y, **more), person(41, marital="c", employment_income=earned * Y)]


def blind_child(age=10, **more):
    return person(age, parents=(MOTHER, FATHER), is_blind=True, **more)


def sibling(age=8, **more):
    return person(age, parents=(MOTHER, FATHER), **more)


def hand_sums():
    hand("two parents, one sibling", parents(4_000, 300) + [blind_child(), sibling()], 2, child_benefit(parental(300, 4_000, A, 2)))
    hand("two parents, three siblings, pension below the allocations", parents(5_200, 700) + [blind_child(), sibling(), sibling(6), sibling(4)], 2, child_benefit(parental(700, 5_200, 3 * A, 2)))
    hand("sibling with own income", parents(4_000) + [blind_child(), sibling(8, veterans_benefits=200 * Y)], 2, child_benefit(parental(0, 4_000, A - 200, 2)))
    each = parental(0, 4_500, 0, 2) / 2
    for i in (2, 3):
        hand(f"two blind children share, child {i - 1}", parents(4_500) + [blind_child(), blind_child(7)], i, child_benefit(each))
    third = parental(0, 5_500, 0, 2) / 3
    hand("three blind children share", parents(5_500) + [blind_child(), blind_child(7), blind_child(5)], 4, child_benefit(third))
    # 416.1165(e)(3): a child is deemed no more than brings the benefit to zero; the rest goes to the other child.
    pool = parental(0, 4_500, 0, 2)
    most = I + 20 - 900
    first = min(pool / 2, most)
    hand("one child's own income caps the share, child 1", parents(4_500) + [blind_child(10, veterans_benefits=900 * Y), blind_child(7)], 2, child_benefit(first, 900))
    hand("one child's own income caps the share, child 2", parents(4_500) + [blind_child(10, veterans_benefits=900 * Y), blind_child(7)], 3, child_benefit(pool - first))
    lone = [person(35, unemployment_compensation=1_700 * Y), person(9, parents=(0,), is_blind=True)]
    hand("one parent, unearned income", lone, 1, child_benefit(parental(1_700, 0, 0, 1)))
    # A working student among the children: 416.1161(c) reduces the allocation by what the exclusion leaves.
    work = parents(4_000) + [blind_child(), sibling(17, is_full_time_student=True, employment_income=3_000 * Y)]
    hand("student sibling uses up the yearly limit", work, 2, lambda m: child_benefit(parental(0, 4_000, max(0, A - student(3_000, m)), 2)))
    # A student parent: 416.1161(a)(27).
    young = [person(20, is_full_time_student=True, employment_income=4_600 * Y), person(1, parents=(0,), is_blind=True)]
    hand("student parent", young, 1, lambda m: child_benefit(parental(0, student(4_600, m), 0, 1)))
    # Spouses.
    couple = lambda **s: [person(45, marital="c", is_blind=True), person(s.pop("age", 44), marital="c", **s)]
    hand("spouse's wages", couple(employment_income=1_500 * Y), 0, spousal(0, 1_500, 0)[0])
    hand("spouse's wages just below the limit", couple(employment_income=515 * Y), 0, spousal(0, 515, 0)[0])
    hand("spouse, one child without income", couple(employment_income=2_500 * Y) + [person(8, parents=(0, 1))], 0, spousal(0, 2_500, A)[0])
    hand("spouse, two children, unearned below allocations", couple(employment_income=2_600 * Y, unemployment_compensation=400 * Y) + [person(8, parents=(0, 1)), person(6, parents=(0, 1))], 0, spousal(400, 2_600, 2 * A)[0])
    hand("student spouse uses up the yearly limit", couple(age=21, is_full_time_student=True, employment_income=3_200 * Y), 0, lambda m: spousal(0, student(3_200, m), 0)[0])
    hand("student spouse pays child support", couple(age=21, is_full_time_student=True, employment_income=3_200 * Y, child_support_expense=600 * Y), 0, lambda m: spousal(0, student(2_600, m), 0)[0])
    # 416.1166: the claimant first, then the child.
    family = lambda wage: [person(45, marital="c", is_blind=True), person(44, marital="c", employment_income=wage * Y), person(9, parents=(0, 1), is_blind=True)]
    for wage in (3_000, 4_000):
        benefit, rest = spousal(0, wage, 0)
        hand(f"claimant with a spouse earning {wage}", family(wage), 0, benefit)
        hand(f"claimant's child, the spouse earning {wage}", family(wage), 2, child_benefit(rest) if benefit == 0 else I)
    hand("the only parent gets SSI", [person(40, is_blind=True), person(9, parents=(0,), is_blind=True)], 1, I)


# ---------- the same ids in different households ----------
PROBE = ["ssi", "ssi_unearned_income_deemed_from_ineligible_parent", "ssi_earned_income_deemed_from_ineligible_spouse", "ssi_spousal_deeming_child_allocations", "is_ssi_ineligible_parent", "medicaid", "medicaid_category", "household_net_income"]
WORK = lambda: parents(3_600) + [blind_child(), sibling(17, is_full_time_student=True, employment_income=3_000 * Y)]
SPOUSES = lambda: [person(21, marital="c", is_full_time_student=True, employment_income=2_900 * Y), person(25, marital="c", is_blind=True), person(2, parents=(0, 1))]
LONE = lambda: [person(35, unemployment_compensation=1_500 * Y), person(9, parents=(0,), is_blind=True), person(7, parents=(0,), is_disabled=True)]


def same_ids():
    alone = [simulate(build(("TX", make()))) for make in (WORK, SPOUSES, LONE)]
    for ids in (None, 1):
        together = simulate(build(("TX", WORK()), ("TX", SPOUSES()), ("TX", LONE()), first_id=ids))
        for name in PROBE[:5]:
            got = np.array(together.calculate(name, 2027))
            want = np.concatenate([np.array(s.calculate(name, 2027)) for s in alone])
            keep(f"same ids {ids} {name}", got)
            if not np.allclose(got.astype(float), want.astype(float), atol=0.01):
                NOTES.append(f"together differs from alone: ids {ids} {name} {got} {want}")
                print("DIFFERS FROM ALONE", ids, name, got, want, flush=True)


# ---------- a move in mid-year ----------
SUPPLEMENTS = {"KS": ("ks_sspp_eligible", "ks_sspp"), "UT": ("ut_dhhs_ssp_eligible", "ut_dhhs_ssp"), "IN": ("in_ssp_sapn_eligible", "in_ssp_rcap_eligible", "in_ssp"), "OH": ("oh_rss_eligible", "oh_rss")}
RESIDENT = {"KS": dict(ssi_lives_in_medical_treatment_facility=True, ssi_medicaid_pays_majority_of_care=True),
            "UT": dict(ssi_lives_in_medical_treatment_facility=True, ssi_medicaid_pays_majority_of_care=True),
            "IN": dict(in_resides_in_licensed_residential_facility=True, social_security_retirement=14_000),
            "OH": dict(oh_rss_certified=True)}


def moves():
    for state, names in SUPPLEMENTS.items():
        for label, code in {"all year": {2027: state}, "leaves": months(2027, lambda m: state if m < 7 else "TX"), "arrives": months(2027, lambda m: "TX" if m < 7 else state),
                            "leaves, annual too": {2027: "TX", **months(2027, lambda m: state if m < 7 else "TX")}}.items():
            try:
                sim = simulate(build((code, [person(72, is_blind=True, **RESIDENT[state])])))
                for name in names:
                    keep(f"move {state} {label} {name}", [float(sim.calculate(name, f"2027-{m:02d}")[0]) for m in range(1, 13)])
                keep(f"move {state} {label} year", [float(sim.calculate(names[-1], 2027)[0])])
                keep(f"move {state} {label} state_code_str", [str(sim.calculate("state_code_str", 2027)[0])])
            except Exception as error:
                RESULTS[f"move {state} {label} raised"] = [f"{type(error).__name__}: {str(error)[:160]}"]


# ---------- changes after a first calculation ----------
def yes(n, *rows):
    out = np.zeros(n, dtype=bool)
    out[list(rows)] = True
    return out


CHANGES = {
    "parent ids": lambda n: [("parent_1_id", 2027, np.zeros(n)), ("parent_2_id", 2027, np.zeros(n))],
    "dependents": lambda n: [("is_tax_unit_dependent", 2027, yes(n, 1, 3))],
    "parent flag": lambda n: [("is_parent", 2027, yes(n, 0))],
    "wages": lambda n: [("employment_income", 2027, np.linspace(1_000, 40_000, n))],
    "student": lambda n: [("is_full_time_student", 2027, np.zeros(n, dtype=bool))],
    "age": lambda n: [("age", 2027, np.linspace(70, 5, n))],
    "support paid": lambda n: [("child_support_expense", 2027, np.full(n, 3_000.0))],
    "earned by month": lambda n: [("ssi_earned_income", "2027-02", np.linspace(3_000, 100, n))],
    "eligible by month": lambda n: [("is_ssi_eligible", "2027-01", np.zeros(n, dtype=bool))],
    "spouses": lambda n: [("is_tax_unit_spouse", 2027, yes(n, 2, 5)), ("is_tax_unit_head", 2027, yes(n, 0, 4, 7))],
    "state": lambda n: None,
}
FAMILIES = lambda: build(("TX", WORK()), ("TX", SPOUSES()), ("UT", LONE() + [person(70, ssi_lives_in_medical_treatment_facility=True, ssi_medicaid_pays_majority_of_care=True)]))
READ = [("ssi", f"2027-{m:02d}") for m in (1, 2, 5, 12)] + [("ssi", 2027), ("medicaid", 2027), ("ut_dhhs_ssp", 2027), ("is_ssi_ineligible_parent", 2027), ("is_ssi_ineligible_spouse", 2027),
        ("ssi_unearned_income_deemed_from_ineligible_parent", 2027), ("ssi_earned_income_deemed_from_ineligible_spouse", 2027), ("household_net_income", 2027)]


def read(sim, prefix):
    for name, when in READ:
        try:
            keep(f"{prefix} | {name} {when}", sim.calculate(name, when))
        except Exception as error:
            RESULTS[f"{prefix} | {name} {when}"] = [f"{type(error).__name__}: {str(error)[:120]}"]


def changed_later():
    for label, make in CHANGES.items():
        situation = FAMILIES()
        n = len(situation["people"])
        changes = make(n)
        if changes is None:
            changes = [("state_code", 2027, np.array(["UT", "KS", "TX"]))]
        fresh = simulate(situation)
        for change in changes:
            fresh.set_input(*change)
        read(fresh, f"fresh/{label}")
        for before in ("everything", "january", "relationships", "deeming"):
            for where_ in ("branch", "main", "nested"):
                sim = simulate(situation)
                if before == "everything":
                    sim.calculate("household_net_income", 2027)
                elif before == "january":
                    sim.calculate("ssi", "2027-01")
                elif before == "relationships":  # Nothing that reads long-term care, which makes the model drop everything.
                    sim.calculate("is_ssi_ineligible_spouse", 2027)
                    sim.calculate("is_ssi_ineligible_parent", 2027)
                else:
                    sim.calculate("ssi_ineligible_child_allocation_monthly", "2027-01")
                    sim.calculate("ssi_spousal_deeming_child_allocations", "2027-01")
                NOTES.append(f"{label} {before} {where_}: long-term care stored {any('medicaid_ltss' in name for population in sim.populations.values() for name, holder in population._holders.items() if holder.get_known_periods())}")
                target = sim
                if where_ != "main":
                    target = sim.get_branch("changed")
                if where_ == "nested":
                    if before in ("everything", "january"):
                        target.calculate("ssi", "2027-05")
                    target = target.get_branch("deeper")
                for change in changes:
                    target.set_input(*change)
                read(target, f"{where_}/{label}/{before}")
        print("  changed later", label, flush=True)


def raises():
    """Marginal tax rates and cliffs raise wages in a branch after the simulation has calculated."""
    sim = simulate(FAMILIES())
    sim.calculate("household_net_income", 2027)
    for name in ("marginal_tax_rate", "cliff_gap", "cliff_evaluated", "marginal_tax_rate_including_health_benefits"):
        keep(f"raises {name}", sim.calculate(name, 2027))


def several_years():
    for order in ((2026, 2027), (2027, 2026)):
        situation = build(("TX", WORK()), ("PA", SPOUSES()))
        for name, values in situation["people"].items():
            for key in list(values):
                if 2027 in values[key]:
                    values[key][2026] = values[key][2027]
        for i, name in enumerate(["h0p2", "h0p3"]):
            situation["people"][name]["parent_1_id"][2026] = 0
            situation["people"][name]["parent_2_id"][2026] = 0 if i else 2
        for h in situation["households"].values():
            h["state_code"][2026] = h["state_code"][2027]
        sim = simulate(situation)
        for year in order:
            for name in PROBE:
                keep(f"years {order} {year} {name}", sim.calculate(name, year))
    # The student exclusion reached parents and spouses on 1 April 2005.
    situation = build(("TX", SPOUSES()), ("TX", [person(20, is_full_time_student=True, employment_income=2_000 * Y), person(1, parents=(0,), is_blind=True)]), year=2005)
    sim = simulate(situation)
    for m in (1, 3, 4, 5, 12):
        for name in ("ssi", "ssi_earned_income_deemed_from_ineligible_spouse_monthly", "ssi_unearned_income_deemed_from_ineligible_parent_monthly"):
            keep(f"2005-{m:02d} {name}", sim.calculate(name, f"2005-{m:02d}"))


STUDENT = "gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student"
REFORMS = {
    "student limits halved": {f"{STUDENT}.amount": {"2027-01-01.2027-12-31": 1_250}, f"{STUDENT}.cap": {"2027-01-01.2027-12-31": 5_000}},
    "students to 30": {f"{STUDENT}.age_limit": {"2027-01-01.2027-12-31": 30}},
    "not extended": {f"{STUDENT}.extended": {"2027-01-01.2027-12-31": False}},
    "higher rate": {"gov.ssa.ssi.amount.individual": {"2027-01-01.2027-12-31": 1_300}, "gov.ssa.ssi.amount.couple": {"2027-01-01.2027-12-31": 1_800}},
}


class no_parents(Reform):
    def apply(self):
        self.neutralize_variable("parent_1_id")
        self.neutralize_variable("parent_2_id")


class no_students(Reform):
    def apply(self):
        self.neutralize_variable("is_full_time_student")


def reforms():
    for label, change in REFORMS.items():
        sim = Simulation(situation=FAMILIES(), reform=Reform.from_dict(change, country_id="us"))
        read(sim, f"reform/{label}")
        read(sim.baseline, f"reform baseline/{label}")
    for change in (no_parents, no_students):
        read(Simulation(situation=FAMILIES(), reform=change), f"reform/{change.__name__}")
    # A branch with its own parameters, after the simulation has calculated.
    for clear in (False, True):
        sim = simulate(FAMILIES())
        sim.calculate("ssi", 2027)
        branch = sim.get_branch("own policy", clone_system=True)
        for path, values in REFORMS["student limits halved"].items():
            node = branch.tax_benefit_system.parameters
            for part in path.split("."):
                node = getattr(node, part)
            node.update(period="year:2027:1", value=list(values.values())[0])
        branch.tax_benefit_system._clear_parameter_caches(branch.tax_benefit_system.parameters)
        if clear:
            branch.drop_computed_arrays()
        read(branch, f"branch policy, cleared {clear}")


def labour():
    change = {"gov.simulation.labor_supply_responses.elasticities.income": {"2027-01-01.2027-12-31": -0.1},
              "gov.ssa.ssi.amount.individual": {"2027-01-01.2027-12-31": 1_300}}
    sim = Simulation(situation=FAMILIES(), reform=Reform.from_dict(change, country_id="us"))
    read(sim, "labour response")


ONLY = os.environ.get("CK_ONLY")
for function in (hand_sums, same_ids, moves, several_years, raises, reforms, labour, changed_later):
    if ONLY and function.__name__ not in ONLY.split(","):
        continue
    attempt(function)
print("LEADS DONE", LABEL, len(RESULTS), len(NOTES), flush=True)
