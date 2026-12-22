"""Calculate every SSI, supplement and Medicaid variable for each case on one checkout, and keep a digest of all it stored."""
import hashlib, os, pickle, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/check/scripts")
import numpy as np
import policyengine_us
import ck_hh
from policyengine_us import Simulation

LABEL, GROUP = os.environ["CK_LABEL"], os.environ.get("CK_GROUP", "")
OUT = "/w/us-hub/fixes/deeming-speed-1221/ws/out/check"
assert ("deeming-speed-1221-base" in policyengine_us.__file__) == (LABEL == "base"), policyengine_us.__file__
print(LABEL, policyengine_us.__file__, [p for p in sys.path if "core-" in p], flush=True)

MAIN = ["ssi", "medicaid", "medicaid_category", "is_medicaid_eligible", "medicaid_enrolled", "household_net_income", "household_benefits", "household_state_benefits", "snap", "spm_unit_net_income"]
WHERE = ("/ssa/ssi/", "/ssp/", "/sspp/", "/rss/", "/ossp/", "/aabd/", "/capi/", "/state_supplement/", "/cts/", "/hhs/medicaid/income/", "/hhs/medicaid/eligibility/categories/", "/savings_programs/", "/low_income_subsidy/", "/oap/", "/hhs/ssa/")


def names():
    found = []
    for name, variable in sorted(ck_hh.system().variables.items()):
        for formula in variable.formulas.values():
            path = formula.__code__.co_filename
            if any(part in path for part in WHERE) and "ltss" not in name:
                found.append(name)
                break
    skip = {"co_resident_parent_1_index", "co_resident_parent_2_index", "ssi_co_resident_spouse_index", "is_ssi_married",
            "is_ssi_married_and_co_resident", "ssi_student_earned_income", "ssi_ineligible_spouse_student_earned_income"}
    return [n for n in found if n not in skip]


def digest(array):
    array = np.asarray(array)
    if array.dtype == object:
        array = np.array([str(item) for item in array])
    return hashlib.sha256(array.dtype.str.encode() + str(array.shape).encode() + array.tobytes()).hexdigest()[:20]


def record(case, wanted):
    name, seed, year, *_ = case
    sim = Simulation(tax_benefit_system=ck_hh.system(), situation=ck_hh.make(case))
    rng = np.random.default_rng(seed)
    order = list(wanted)
    rng.shuffle(order)  # A different first question for each case, the same on both checkouts.
    order = MAIN + order if seed % 2 else order[:25] + MAIN + order[25:]
    values, errors = {}, {}
    for variable in order:
        try:
            values[variable] = np.array(sim.calculate(variable, year))
        except Exception as error:
            errors[variable] = f"{type(error).__name__}: {str(error)[:200]}"
    for month in (1, 2, 6, 7, 12):
        for variable in ("ssi", "ssi_unearned_income_deemed_from_ineligible_parent_monthly", "ssi_earned_income_deemed_from_ineligible_spouse_monthly", "ssi_ineligible_child_allocation_monthly"):
            values[f"{variable}@{month}"] = np.array(sim.calculate(variable, f"{year}-{month:02d}"))
    stored = {}
    for population in sim.populations.values():
        for variable, holder in population._holders.items():
            for period in holder.get_known_periods():
                array = holder.get_array(period, sim.branch_name)
                if array is not None:
                    stored[variable, str(period)] = digest(array)
    return dict(values=values, errors=errors, stored=stored, people=sim.persons.count)


def main():
    wanted = names()
    print("variables asked for", len(wanted) + len(MAIN), flush=True)
    path = f"{OUT}/ck-values-{LABEL}{GROUP}.pkl"
    results = {}
    cases = ck_hh.MONTHLY if GROUP == "-months" else ck_hh.CASES
    for case in cases:
        start = time.time()
        try:
            results[case[0]] = record(case, wanted)
            r = results[case[0]]
            print(case[0], case[2], r["people"], "people", f"{time.time() - start:.1f}s", len(r["values"]), "outputs", len(r["errors"]), "errors", list(r["errors"].items())[:2], len(r["stored"]), "stored", flush=True)
        except Exception as error:
            results[case[0]] = dict(failed=f"{type(error).__name__}: {str(error)[:300]}")
            print(case[0], "FAILED", results[case[0]]["failed"], flush=True)
        with open(path, "wb") as handle:
            pickle.dump(results, handle)


main()
