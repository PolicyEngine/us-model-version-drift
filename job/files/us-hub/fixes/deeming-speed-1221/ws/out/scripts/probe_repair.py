"""Three questions, each in its own process: do breaks of a parent's student earnings show in the call counts, which
calculations leave shared lookups stored after an input changes on the main simulation, and what do they change?"""
import collections, json, os, re, subprocess, sys, time
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
S = f"{W}/out/scripts"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
TREES = {"base": f"{W}/deeming-speed-1221-base/ws/repo", "new": f"{W}/repo"}
PART = os.environ.get("PROBE_PART")
if PART is None:
    parts = os.environ.get("PROBE_PARTS", "counts:new find:new values:new values:base compare:new").split()
    for part in parts:
        name, label = part.split(":")
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{TREES[label]!r}]; runpy.run_path({S + '/probe_repair.py'!r}, run_name='__main__')"
        start = time.time()
        run = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, PROBE_PART=name, PROBE_LABEL=label), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(f"== {part}: rc {run.returncode}, {time.time() - start:.0f}s", flush=True)
        print(run.stdout[-14000:], flush=True)
    print("PROBE DONE", flush=True)
    sys.exit(0)

sys.path.insert(0, S)
import numpy as np
from lib import CoreSimulation, Simulation, p, situation, system
LABEL = os.environ["PROBE_LABEL"]
import policyengine_us
assert ("deeming-speed-1221-base" in policyengine_us.__file__) == (LABEL == "base")
YEAR = 2027
ROWS = ("co_resident_parent_1_index", "co_resident_parent_2_index", "ssi_co_resident_spouse_index", "is_ssi_married", "is_ssi_married_and_co_resident",
        "ssi_student_earned_income", "ssi_ineligible_spouse_student_earned_income")


def households(state):
    return [
        (state, [p(40, mu="c", employment_income=float(os.environ.get("MOTHER", "18000"))), p(41, mu="c"), p(10, parents=(0, 1), is_blind=True), p(17, parents=(0, 1), is_full_time_student=True, employment_income=3_000)]),
        (state, [p(21, mu="c", is_full_time_student=True, employment_income=9_000), p(25, mu="c", is_blind=True)]),
        (state, [p(20, mu="c", is_full_time_student=True, employment_income=9_000), p(23, mu="c", employment_income=6_000), p(2, parents=(0, 1), is_blind=True)]),
    ]


def simulate(state):
    return Simulation(tax_benefit_system=system(), situation=situation(households(state)))


def when(name):
    unit = str(system().variables[name].definition_period)
    return "2027-01" if unit == "month" else YEAR


def home(name):
    """The state whose rules a variable holds, from its file; Texas for federal ones."""
    for formula in system().variables[name].formulas.values():
        found = re.search(r"/(?:states|local)/([a-z]{2})/", formula.__code__.co_filename)
        if found:
            return found.group(1).upper()
    return "TX"


if PART == "counts":
    import cProfile, importlib.util, pstats
    from breaks import BREAKS
    source = open(f"{S}/run_new.py").read()
    exec("import contextlib, gc, types\n" + source[source.index("def functions(code)"):source.index("done = json.load")])
    spec = importlib.util.spec_from_file_location("counts", f"{W}/repo/policyengine_us/tests/core/test_ssi_deeming_calculation_counts.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    student = {"mother": {"age": 20, "is_full_time_student": True, "employment_income": 9_000}, "father": {"age": 23, "employment_income": 6_000}, "child": {"age": 2, "is_blind": True, "parents": (1, 2)}}
    now = [("TX", module.family()), ("TX", module.student_couple())]
    sets = {"now": now, "with TX": now + [("TX", student)], "with VA": now + [("VA", student)], "with TX and VA": now + [("TX", student), ("VA", student)]}
    names = ("_ssi_established_spouse_indices", "_ssi_established_marriage", "_parent_indices", "ssi_student_earnings", "ineligible_spouse_income_after_support")

    def show(title):
        for label, homes in sets.items():
            simulation = module.Simulation(situation=module.situation(*homes))
            profile = cProfile.Profile()
            profile.runcall(simulation.calculate, "household_benefits", module.YEAR)
            calls = collections.Counter()
            for (_, _, name), (_, count, *_) in pstats.Stats(profile).stats.items():
                calls[name] += count
            print("COUNTS", title, "|", label, "|", {name: calls[name] for name in names}, flush=True)

    show("unbroken")
    for title in ("parent student earnings recomputed", "Medicaid parent student earnings recomputed", "Virginia Medicaid parent student earnings recomputed"):
        path, old, new, _ = BREAKS[title]
        with broken(f"{W}/repo/policyengine_us/variables/{path}", old, new) as swapped:
            show(f"{title} ({swapped} swapped)")

if PART == "find":
    edges, stack = collections.defaultdict(set), []
    calculate, run_formula = CoreSimulation.calculate, CoreSimulation._run_formula

    def traced(sim, variable_name, *args, **kwargs):
        if stack:
            edges[stack[-1]].add(variable_name)
        return calculate(sim, variable_name, *args, **kwargs)

    def running(sim, variable, *args, **kwargs):
        stack.append(variable.name)
        try:
            return run_formula(sim, variable, *args, **kwargs)
        finally:
            stack.pop()

    CoreSimulation.calculate, CoreSimulation._run_formula = traced, running
    states = sorted(s for s in "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split())
    for group in range(0, len(states), 13):
        sim = Simulation(tax_benefit_system=system(), situation=situation([h for s in states[group:group + 13] for h in households(s)]))
        for name in ("household_net_income", "household_benefits", "household_tax", "marginal_tax_rate"):
            sim.calculate(name, YEAR)
        print("traced", states[group:group + 13], len(edges), flush=True)
    CoreSimulation.calculate, CoreSimulation._run_formula = calculate, run_formula
    for name, variable in system().variables.items():  # sums that Core adds up without a formula run
        for children in (variable.adds, variable.subtracts):
            if isinstance(children, (list, tuple)):
                edges[name].update(children)
    parents = collections.defaultdict(set)
    for name, children in edges.items():
        for child in children:
            parents[child].add(name)
    reach, todo = set(), list(ROWS)
    while todo:
        for name in parents[todo.pop()] - reach:
            reach.add(name)
            todo.append(name)
    print("reach a shared lookup:", len(reach), "| read one directly:", sorted(set().union(*(parents[r] for r in ROWS)))[:80], flush=True)
    kept, start, tried = {}, time.time(), 0
    for name in sorted(reach):
        if time.time() - start > 60 * float(os.environ.get("FIND_MINUTES", "55")):
            print("OUT OF TIME at", name, flush=True)
            break
        try:
            sim = simulate(home(name))
            sim.calculate(name, when(name))
            sim.set_input("parent_1_id", YEAR, np.zeros(9))
            sim.set_input("parent_2_id", YEAR, np.zeros(9))
        except Exception as error:
            print("skipped", name, type(error).__name__, str(error)[:120], flush=True)
            continue
        tried += 1
        holders = sim.populations["person"]._holders
        left = [r for r in ROWS if r in holders and holders[r].get_known_periods()]
        if left:
            kept[name] = left
    print("tried", tried, "| kept something:", len(kept), "|", collections.Counter(tuple(v) for v in kept.values()), flush=True)
    print(json.dumps(kept), flush=True)
    json.dump(kept, open(f"{W}/out/probe-kept.json", "w"), indent=1)

CHANGES = {
    "parent ids": [("parent_1_id", np.zeros(9)), ("parent_2_id", np.zeros(9))],
    "parent ids deleted": [("parent_1_id", None), ("parent_2_id", None)],
    "person ids": [("person_id", np.arange(9) + 1_001)],
    "dependents": [("is_tax_unit_dependent", np.array([0, 1, 1, 1, 0, 1, 0, 1, 1], dtype=bool))],
    "wages": [("employment_income", np.array([30_000, 0, 0, 6_000, 15_000, 0, 15_000, 0, 0.0]))],
    "SSI wages": [("ssi_earned_income", np.array([30_000, 0, 0, 6_000, 15_000, 0, 15_000, 0, 0.0]))],
    "students": [("is_full_time_student", np.zeros(9, dtype=bool))],
    "ages": [("age", np.array([40, 41, 10, 23, 30, 25, 30, 23, 2]))],
}
THEN = [("ssi", YEAR), ("is_ssi_ineligible_parent", YEAR), ("is_ssi_ineligible_spouse", YEAR), ("ssi_unearned_income_deemed_from_ineligible_parent", YEAR),
        ("ssi_earned_income_deemed_from_ineligible_spouse", YEAR), ("medicaid", YEAR)]


def change_inputs(sim, inputs):
    for name, value in inputs:
        if value is None:
            sim.delete_arrays(name, YEAR)
        else:
            sim.set_input(name, YEAR, value)


if PART == "values":
    kept = json.load(open(f"{W}/out/probe-kept.json"))
    firsts = [n for n in sorted(kept) if n not in ROWS]  # the unedited checkout has no shared lookups
    limit = int(os.environ.get("FIRSTS", "40"))
    if len(firsts) > limit:  # one for each set of rows kept, then the rest evenly
        firsts = sorted({*{tuple(kept[n]): n for n in firsts}.values(), *firsts[:: len(firsts) // limit + 1], "eitc", "ctc", "adjusted_gross_income", "wi_taxable_income"})
    firsts += ["household_net_income", "ssi", "snap", "medicaid", "is_ssi_ineligible_parent", "is_ssi_ineligible_spouse"]  # these drop everything
    out = {}
    for change, inputs in CHANGES.items():
        fresh = {}
        for first in firsts:
            state = home(first)
            if state not in fresh:
                sim = simulate(state)
                change_inputs(sim, inputs)
                fresh[state] = {n: np.array(sim.calculate(n, w)).tolist() for n, w in THEN}
            sim = simulate(state)
            sim.calculate(first, when(first))
            change_inputs(sim, inputs)
            got = {n: np.array(sim.calculate(n, w)).tolist() for n, w in THEN}
            out[f"{change} after {first}"] = dict(got=got, wrong=[n for n in got if got[n] != fresh[state][n]])
    json.dump(out, open(f"{W}/out/probe-values-{LABEL}.json", "w"))
    print("VALUES", LABEL, "cases", len(out), "| firsts", firsts, "| not a fresh simulation's:", sum(bool(v["wrong"]) for v in out.values()), flush=True)

if PART == "compare":
    base, new = (json.load(open(f"{W}/out/probe-values-{label}.json")) for label in ("base", "new"))
    assert base.keys() == new.keys()
    differ = {k: [n for n in base[k]["got"] if base[k]["got"][n] != new[k]["got"][n]] for k in base}
    print("COMPARE cases", len(base), "| checkouts differ in", sum(map(bool, differ.values())), flush=True)
    for k, names in differ.items():
        if names:
            print("DIFFER", k, names, "| base wrong", base[k]["wrong"], "| new wrong", new[k]["wrong"], flush=True)
    print("not fresh: base", sum(bool(v["wrong"]) for v in base.values()), "new", sum(bool(v["wrong"]) for v in new.values()), "| changed by the inputs:", sum(len({json.dumps(v["got"]) for k, v in new.items() if k.endswith(" after " + f)}) > 1 for f in {k.split(" after ")[1] for k in new}), "firsts", flush=True)
    print("base not fresh:", sorted(k for k in base if base[k]["wrong"])[:60], flush=True)
