"""Hand-built households and call counting for the SSI and Medicaid deeming measurements."""

import collections
import cProfile
import pstats
import sys
import time
import tracemalloc

from policyengine_core.simulations import Simulation as CoreSimulation
from policyengine_us import CountryTaxBenefitSystem, Simulation

YEAR = 2027
sys.setrecursionlimit(20_000)
_SYSTEM = None


def system():
    global _SYSTEM
    if _SYSTEM is None:
        _SYSTEM = CountryTaxBenefitSystem()
    return _SYSTEM


def p(age, tu=0, mu=None, parents=(), **inputs):
    """One person. ``parents`` holds positions within the household."""
    return dict(age=age, tu=tu, mu=mu, parents=parents, inputs=inputs)


def situation(households, year=YEAR, marital_units=True, ids=True):
    """``households`` is a list of (state, people, household inputs)."""
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "households")}
    if marital_units:
        s["marital_units"] = {}
    row = 0
    for h, (state, people, *_) in enumerate(households):
        names = [f"h{h}p{i}" for i in range(len(people))]
        tus, mus = collections.OrderedDict(), collections.OrderedDict()
        for i, person in enumerate(people):
            values = {"age": {year: person["age"]}, "person_id": {year: row + i + 1}}
            if ids:
                parents = [row + q + 1 if q >= 0 else -q + 9_000_000 for q in person["parents"]] + [0, 0]
                values["parent_1_id"] = {year: parents[0]}
                values["parent_2_id"] = {year: parents[1]}
            for name, value in person["inputs"].items():
                values[name] = value if isinstance(value, dict) else {year: value}
            s["people"][names[i]] = values
            tus.setdefault(person["tu"], []).append(names[i])
            mu = person["mu"] if person["mu"] is not None else f"own{i}"
            mus.setdefault(mu, []).append(names[i])
        for key, members in tus.items():
            s["tax_units"][f"h{h}t{key}"] = {"members": members}
        if marital_units:
            for key, members in mus.items():
                s["marital_units"][f"h{h}m{key}"] = {"members": members}
        s["spm_units"][f"h{h}s"] = {"members": names}
        s["families"][f"h{h}f"] = {"members": names}
        s["households"][f"h{h}h"] = {"members": names, "state_code": {year: state}}
        row += len(people)
    return s


FUNCTIONS = (
    "_ssi_established_spouse_indices",
    "ssi_parental_child_allocation_total",
    "_ssi_is_married",
    "_ssi_established_marriage",
    "ssi_student_earnings",
    "_parent_indices",
    "ssi_student_exclusion",
    "month_data",
    "value_nth_person",
    "_calculate",
    "nb_persons",
)


def branch_path(sim):
    names = []
    while sim is not None:
        name = sim.branch_name
        parent = getattr(sim, "parent_branch", None)
        prefix = f"{parent.branch_name}_" if parent is not None else ""
        names.append(name[len(prefix):] if prefix and name.startswith(prefix) else name)
        sim = parent
    return " > ".join(reversed(names))


class Counting:
    """Count ``_calculate`` calls and formula runs per branch path and variable."""

    def __enter__(self):
        self.calls = collections.Counter()
        self.formulas = collections.Counter()
        self.branches = collections.Counter()
        self.original = CoreSimulation._calculate
        self.original_formula = CoreSimulation._run_formula
        self.original_branch = CoreSimulation.get_branch
        me = self

        def _calculate(sim, variable_name, period=None):
            me.calls[(branch_path(sim), variable_name)] += 1
            return me.original(sim, variable_name, period)

        def _run_formula(sim, variable, population, period):
            me.formulas[(branch_path(sim), variable.name)] += 1
            return me.original_formula(sim, variable, population, period)

        def get_branch(sim, name="branch", *args, **kwargs):
            new = name not in sim.branches and name != sim.branch_name
            branch = me.original_branch(sim, name, *args, **kwargs)
            if new:
                me.branches[branch_path(branch)] += 1
            return branch

        CoreSimulation._calculate = _calculate
        CoreSimulation._run_formula = _run_formula
        CoreSimulation.get_branch = get_branch
        return self

    def __exit__(self, *exc):
        CoreSimulation._calculate = self.original
        CoreSimulation._run_formula = self.original_formula
        CoreSimulation.get_branch = self.original_branch

    def by_path(self):
        out = collections.Counter()
        for (path, _), n in self.calls.items():
            out[path] += n
        return out


OUTPUTS = ("household_benefits",)


def run(sit, outputs=OUTPUTS, year=YEAR):
    sim = Simulation(tax_benefit_system=system(), situation=sit)
    for name in outputs:
        sim.calculate(name, year)
    return sim


def count(sit, outputs=OUTPUTS, year=YEAR):
    with Counting() as c:
        run(sit, outputs, year)
    return c


def profile(sit, outputs=OUTPUTS, year=YEAR):
    """Calls, own time and cumulative time for each function in FUNCTIONS."""
    sim = Simulation(tax_benefit_system=system(), situation=sit)
    prof = cProfile.Profile()
    start = time.perf_counter()
    prof.enable()
    for name in outputs:
        sim.calculate(name, year)
    prof.disable()
    wall = time.perf_counter() - start
    stats = collections.defaultdict(lambda: [0, 0.0, 0.0])
    for (_, _, name), (_, calls, own, cumulative, _) in pstats.Stats(prof).stats.items():
        if name in FUNCTIONS:
            stats[name][0] += calls
            stats[name][1] += own
            stats[name][2] += cumulative
    return wall, stats


def timed(sit, outputs=OUTPUTS, year=YEAR):
    sim = Simulation(tax_benefit_system=system(), situation=sit)
    start = time.perf_counter()
    for name in outputs:
        sim.calculate(name, year)
    return time.perf_counter() - start


def peak(sit, outputs=OUTPUTS, year=YEAR):
    sim = Simulation(tax_benefit_system=system(), situation=sit)
    tracemalloc.start()
    for name in outputs:
        sim.calculate(name, year)
    value = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    return value


# Household types. Each returns the people of one household.

def single_worker(**k):
    return [p(35, employment_income=30_000)]


def disabled_child(**k):
    return [
        p(40, mu="c", employment_income=30_000),
        p(38, mu="c", employment_income=5_000),
        p(10, parents=(0, 1), is_disabled=True, is_blind=True),
    ]


def disabled_child_siblings(**k):
    return disabled_child() + [p(8, parents=(0, 1)), p(6, parents=(0, 1), is_blind=True)]


def spouse_files_elsewhere(**k):
    return [
        p(40, mu="c", employment_income=30_000),
        p(38, tu=1, mu="c", employment_income=5_000),
        p(10, parents=(0, 1), is_disabled=True, is_blind=True),
        p(8, tu=1, parents=(0, 1)),
    ]


def three_generations(**k):
    return [
        p(68, mu="g", social_security_retirement=9_000),
        p(66, mu="g"),
        p(40, tu=1, mu="c", employment_income=20_000),
        p(38, tu=1, mu="c"),
        p(10, tu=1, parents=(2, 3), is_blind=True),
        p(19, tu=1, parents=(2, 3), employment_income=9_000),
    ]


def large(**k):
    return three_generations() + [
        p(12 + i % 4, tu=1, parents=(2, 3), is_blind=i % 3 == 0) for i in range(8)
    ]


def working_student(**k):
    return [
        p(45, mu="c", employment_income=18_000),
        p(44, mu="c"),
        p(20, parents=(0, 1), is_blind=True, is_disabled=True, is_full_time_student=True,
          employment_income=9_000),
        p(16, parents=(0, 1), is_blind=True, is_full_time_student=True, employment_income=6_000),
    ]


def student_no_earnings(**k):
    people = working_student()
    for person in people[2:]:
        person["inputs"]["employment_income"] = 0
    return people


def student_parent(**k):
    return [
        p(20, is_full_time_student=True, employment_income=9_000),
        p(2, parents=(0,), is_blind=True),
    ]


def aged_couple(**k):
    return [
        p(70, mu="c", social_security_retirement=9_000),
        p(68, mu="c", is_blind=True),
    ]


def claimer(**k):
    """A blind parent with a low wage: in Virginia, the exemption for blindness bars the low-income credit."""
    return [p(40, is_blind=True, employment_income=14_000), p(8, parents=(0,))]


TYPES = {
    f.__name__: f
    for f in (
        single_worker, disabled_child, disabled_child_siblings, spouse_files_elsewhere,
        three_generations, large, working_student, student_no_earnings, student_parent,
        aged_couple,
    )
}
