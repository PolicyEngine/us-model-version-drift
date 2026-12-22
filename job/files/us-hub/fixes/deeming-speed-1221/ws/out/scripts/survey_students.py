"""Calls to the relationship helpers with and without a student under 22 who earns, and who makes them."""
import collections, cProfile, pstats, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
import lib
from policyengine_us import Simulation
lib.system()
HELPERS = ("_ssi_established_spouse_indices", "_ssi_established_marriage", "_ssi_is_married", "_parent_indices",
           "ssi_parental_child_allocation_total", "ssi_student_exclusion", "month_data", "value_nth_person", "_calculate")


def child_student(**k):
    return [
        lib.p(45, mu="c", employment_income=18_000), lib.p(44, mu="c"),
        lib.p(20, parents=(0, 1), is_blind=True, is_disabled=True, is_full_time_student=True, employment_income=9_000),
    ]


def sibling_student(**k):
    return [
        lib.p(45, mu="c", employment_income=18_000), lib.p(44, mu="c"),
        lib.p(10, parents=(0, 1), is_blind=True, is_disabled=True),
        lib.p(17, parents=(0, 1), is_full_time_student=True, employment_income=3_000),
    ]


def spouse_student(**k):
    return [
        lib.p(21, mu="c", is_full_time_student=True, employment_income=12_000),
        lib.p(25, mu="c", is_blind=True, is_disabled=True),
    ]


def parent_student(**k):
    return lib.student_parent()


def no_earnings(people):
    for person in people:
        if person["inputs"].get("is_full_time_student"):
            person["inputs"]["employment_income"] = 0
    return people


def measure(label, sit, callers=False):
    sim = Simulation(tax_benefit_system=lib.system(), situation=sit)
    prof = cProfile.Profile()
    t = time.perf_counter()
    prof.enable()
    sim.calculate("household_benefits", lib.YEAR)
    prof.disable()
    stats = pstats.Stats(prof).stats
    calls = collections.Counter()
    who = collections.Counter()
    for (path, line, name), (_, n, _, _, called_by) in stats.items():
        if name in HELPERS and not (name == "_calculate" and not path.endswith("policyengine_core/simulations/simulation.py")):
            calls[name] += n
            for (p2, l2, n2), (_, m, *_rest) in called_by.items():
                who[(name, p2.split("/")[-1], n2)] += m
    print(f"{label:34s}", " ".join(f"{k}={calls[k]}" for k in HELPERS), f"{time.perf_counter()-t:.1f}s", flush=True)
    if callers:
        for key, n in who.most_common(25):
            print("     ", n, key, flush=True)


KINDS = dict(child=child_student, sibling=sibling_student, spouse=spouse_student, parent=parent_student)
if __name__ == "__main__":
    for state in ("TX", "VA"):
        for kind, make in KINDS.items():
            measure(f"{state} {kind} student, no wages", lib.situation([(state, no_earnings(make()))]))
            measure(f"{state} {kind} student, wages", lib.situation([(state, make())]))
    every = [m for m in KINDS.values()]
    for states in (["TX"], ["CO", "IN", "KS", "OH", "UT", "VA"]):
        measure("+".join(states) + " all, no wages", lib.situation([(s, no_earnings(m())) for s in states for m in every]))
        measure("+".join(states) + " all, wages", lib.situation([(s, m()) for s in states for m in every]), callers=True)
