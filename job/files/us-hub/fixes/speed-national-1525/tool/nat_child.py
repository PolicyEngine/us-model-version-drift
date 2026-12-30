"""One version of policyengine-us, one core: builds the made-up national run and measures it. Arguments: repo, label, out folder, homes, steps.
steps (comma separated): time:YEAR[:reform], prof:YEAR[:reform], same:YEAR[:reform] (a digest of every array the run holds)."""
import collections, hashlib, inspect, json, os, pathlib, resource, sys, time, warnings

warnings.filterwarnings("ignore")
repo, label, out, homes, steps = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]), int(sys.argv[4]), sys.argv[5].split(",")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import population  # noqa: E402

t0, c0 = time.time(), time.process_time()
import policyengine_core  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_core.reforms import Reform  # noqa: E402
from policyengine_core.simulations import Simulation as CoreSimulation  # noqa: E402
from policyengine_core.parameters.vectorial_parameter_node_at_instant import VectorialParameterNodeAtInstant  # noqa: E402
from policyengine_us import Microsimulation  # noqa: E402
from policyengine_us.data.dataset_schema import USMultiYearDataset, USSingleYearDataset  # noqa: E402

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
say = lambda *a: print(f"{label} [{time.time() - t0:5.0f} s, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:4.1f} GB]", *a, flush=True)
SYSTEM = Microsimulation.default_tax_benefit_system_instance
say("loaded with core", policyengine_core.__file__.split("/")[-3], "in", round(time.process_time() - c0, 1), "s of processor time;", len(SYSTEM.variables), "variables")

TABLES = population.draw(homes)
FORMULA_OK = {"social_security_retirement", "social_security_disability", "social_security_survivors", "social_security_dependents", "traditional_401k_contributions", "state_code_str"}
dropped = []
for entity, columns in TABLES.items():
    for name in list(columns):
        v = SYSTEM.variables.get(name)
        ident = name.endswith("_id") and (name.startswith("person_") or name == f"{entity}_id")
        if not ident and (v is None or (v.formulas or v.adds or v.subtracts) and name not in FORMULA_OK):
            dropped.append(name + (" (absent)" if v is None else " (formula)")); del columns[name]
        elif not ident and v.entity.key != entity:
            sys.exit(f"{name} belongs to {v.entity.key}")
say("columns not used:", dropped)
OUTPUTS = """household_net_income household_tax household_benefits household_market_income household_refundable_tax_credits household_tax_before_refundable_credits household_state_income_tax income_tax state_income_tax
employee_payroll_tax self_employment_tax eitc ctc snap ssi tanf medicaid chip aca_ptc wic free_school_meals reduced_price_school_meals housing_assistance household_health_benefits household_state_benefits
spm_unit_net_income child_care_subsidies""".split()
REFORM = {f"gov.irs.deductions.standard.amount.{s}": {"2023-01-01.2100-12-31": a} for s, a in dict(SINGLE=21_000, JOINT=42_000, HEAD_OF_HOUSEHOLD=31_500, SEPARATE=21_000, SURVIVING_SPOUSE=42_000).items()}


def build(year, reform):
    tables = {k: pd.DataFrame(v) for k, v in TABLES.items()}
    data = USMultiYearDataset(datasets=[USSingleYearDataset(**tables, time_period=year)])
    kw = {"reform": Reform.from_dict(REFORM, "policyengine_us")} if reform else {}
    return Microsimulation(dataset=data, **kw)


def values(sim, name, year):
    x = sim.calculate(name, year)
    return np.asarray(getattr(x, "values", x))


def go(sim, year, tell=True):
    parts = []
    for name in OUTPUTS:
        if name not in sim.tax_benefit_system.variables:
            continue
        a, b = time.time(), time.process_time()
        try:
            x = values(sim, name, year)
            assert len(x)
        except Exception as error:
            say("ERROR", name, type(error).__name__, str(error)[:300])
        parts.append((name, time.time() - a, time.process_time() - b))
    return parts


class Clock:
    """Own seconds and runs of each formula, of the engine around them, of looks into parameters with a vector of keys, and of opening branches."""
    def __init__(self):
        self.stack, self.own, self.runs, self.incl, self.open = [], collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
        self.branch, self.opened, self.opened_s, self.asked, self.caller = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()

    def enter(self, key):
        self.stack.append([key, time.perf_counter(), 0.0]); self.open[key] += 1

    def leave(self):
        key, began, inside = self.stack.pop(); t = time.perf_counter() - began; self.own[key] += t - inside; self.open[key] -= 1
        if not self.open[key]:
            self.incl[key] += t
        if self.stack:
            self.stack[-1][2] += t
        return t - inside

    def formula(self):
        return next((k[1] for k, _, _ in reversed(self.stack) if k[0] == "F"), "-")


CLOCK = None


def install():
    run = CoreSimulation._run_formula

    def timed_run(self, variable, *a, **k):
        c = CLOCK
        if c is None or not (variable.formulas or variable.adds or variable.subtracts):
            return run(self, variable, *a, **k)
        key = ("F", variable.name); above = c.formula(); c.enter(key)
        try:
            return run(self, variable, *a, **k)
        finally:
            t = c.leave(); b = getattr(self, "branch_name", "default"); c.runs[key] += 1; c.branch[b] += t; c.runs[("BRANCH", b)] += 1; c.caller[f"{variable.name} <- {above}"] += 1
    CoreSimulation._run_formula = timed_run
    for cls in {Microsimulation, policyengine_us.Simulation}:
        calculate = cls.calculate

        def timed_calculate(self, name, *a, _calculate=calculate, **k):
            c = CLOCK
            if c is None:
                return _calculate(self, name, *a, **k)
            c.enter(("E", "engine")); c.asked[name] += 1
            try:
                return _calculate(self, name, *a, **k)
            finally:
                c.leave()
        cls.calculate = timed_calculate
        get_branch = cls.get_branch

        def timed_branch(self, name="branch", *a, _get=get_branch, **k):
            c = CLOCK
            if c is None:
                return _get(self, name, *a, **k)
            known = self.branches.get(name); c.enter(("B", "branches")); began = time.perf_counter()
            try:
                branch = _get(self, name, *a, **k)
            finally:
                c.leave()
            if branch is not known and branch is not self:
                key = f"{name} in {self.branch_name} from {c.formula()}"; c.opened[key] += 1; c.opened_s[key] += time.perf_counter() - began
            return branch
        cls.get_branch = timed_branch
    look = VectorialParameterNodeAtInstant.__getitem__

    def timed_look(self, key):
        c = CLOCK
        if c is None or isinstance(key, str):
            return look(self, key)
        k = ("P", self._name if hasattr(self, "_name") else "?"); c.enter(k); c.runs[k] += 1; c.runs[("L", c.formula())] += 1; began = time.perf_counter()
        try:
            return look(self, key)
        finally:
            c.leave(); c.own[("L", c.formula())] += time.perf_counter() - began
    VectorialParameterNodeAtInstant.__getitem__ = timed_look


def digest(sim):
    held = {}
    for population_ in sim.populations.values():
        for name, holder in population_._holders.items():
            for period in holder.get_known_periods():
                try:
                    x = holder.get_array(period, "default")
                except Exception:
                    continue
                if x is not None:
                    x = np.asarray(x)
                    held[f"{name}@{period}"] = hashlib.sha256(str(x.dtype).encode() + (x.tobytes() if x.dtype != object else repr(x.tolist()).encode())).hexdigest()[:16]
    return held


report = {"label": label, "homes": homes, "people": len(TABLES["person"]["person_id"]), "dropped": dropped, "steps": {}}
for step in steps:
    kind, year, *rest = step.split(":"); year = int(year); reform = "reform" in rest
    a, b = time.time(), time.process_time(); sim = build(year, reform); built = time.process_time() - b
    if kind == "prof":
        if CLOCK is None and "installed" not in globals():
            install(); installed = True
        CLOCK = c = Clock()
    began, cpu = time.time(), time.process_time()
    parts = go(sim, year)
    wall, cpu = time.time() - began, time.process_time() - cpu
    r = report["steps"][step] = dict(built=round(built, 2), wall=round(wall, 1), cpu=round(cpu, 1), parts=[(n, round(w, 2), round(p, 2)) for n, w, p in parts], gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1))
    say(step, "processor", r["cpu"], "s, wall", r["wall"], "s, built in", r["built"], "s;", " ".join(f"{n}={p:.1f}" for n, w, p in parts if p > 1))
    if kind == "prof":
        CLOCK = None
        where = {}
        for name, v in SYSTEM.variables.items():
            try:
                where[name] = inspect.getfile(type(v)).replace(repo + "/policyengine_us/", "")
            except Exception:
                where[name] = ""
        r["formulas"] = sorted(((k[1], round(c.own[k], 3), c.runs[k], round(c.incl[k], 2), c.runs[("L", k[1])], round(c.own[("L", k[1])], 3), where.get(k[1], "")) for k in c.own if k[0] == "F"), key=lambda x: -x[1])
        r["lookups"] = sorted(((k[1], round(t, 3), c.runs[k]) for k, t in c.own.items() if k[0] == "P"), key=lambda x: -x[1])[:300]
        r["totals"] = dict(formulas=round(sum(t for k, t in c.own.items() if k[0] == "F"), 1), lookups=round(sum(t for k, t in c.own.items() if k[0] == "P"), 1), engine=round(c.own[("E", "engine")], 1), branches=round(c.own[("B", "branches")], 1),
                           formula_runs=sum(n for k, n in c.runs.items() if k[0] == "F"), lookups_n=sum(n for k, n in c.runs.items() if k[0] == "P"), asked=sum(c.asked.values()), opened=sum(c.opened.values()))
        r["by_branch"] = sorted(((b, round(t, 2), c.runs[("BRANCH", b)]) for b, t in c.branch.items()), key=lambda x: -x[1])[:200]
        r["opened"] = sorted(((k, n, round(c.opened_s[k], 2)) for k, n in c.opened.items()), key=lambda x: -x[1])[:200]
        r["asked"] = c.asked.most_common(150)
        r["callers"] = c.caller.most_common(400)
        say(step, "TOTALS", r["totals"])
        say(step, "BRANCHES", r["by_branch"][:14])
        for x in r["formulas"][:25]:
            say(step, "OWN", *x)
    if kind == "same":
        extra = [n for n in os.environ.get("ALSO", "").split() if n in sim.tax_benefit_system.variables]
        for n in extra:
            v = sim.tax_benefit_system.variables[n]
            for period in [year] if v.definition_period == "year" else [f"{year}-{m:02d}" for m in (1, 7, 12)]:
                try:
                    values(sim, n, period)
                except Exception as error:
                    say("ERROR", n, period, type(error).__name__, str(error)[:200])
        (out / f"same-{label}-{step.replace(':', '-')}.json").write_text(json.dumps(digest(sim)))
    del sim
    (out / f"nat-{label}.json").write_text(json.dumps(report))
say("END")
