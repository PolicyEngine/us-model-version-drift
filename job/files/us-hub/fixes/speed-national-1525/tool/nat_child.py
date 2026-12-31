"""One version of policyengine-us, one core: builds the made-up national run and measures it. Arguments: repo, label, out folder, homes, steps.
steps (comma separated): time:YEAR[:reform], line:YEAR[:reform] (samples of lines), prof:YEAR[:reform], same:YEAR[:reform] (a digest of every array the run holds)."""
import collections, gc, hashlib, inspect, json, os, pathlib, resource, sys, threading, time, warnings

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

BAND = int(os.environ.get("BAND", "") or 0)
TABLES = population.draw(homes, only=os.environ.get("ONLY", "").split(), band=BAND)
STATED = os.environ.get("STATES", "").split()
FORMULA_OK = {"social_security_retirement", "social_security_disability", "social_security_survivors", "social_security_dependents", "traditional_401k_contributions", "state_code_str"}
dropped = []


def trim(tables, dropped):
  for entity, columns in tables.items():
    for name in list(columns):
        v = SYSTEM.variables.get(name)
        ident = name.endswith("_id") and (name.startswith("person_") or name == f"{entity}_id")
        if not ident and (v is None or (v.formulas or v.adds or v.subtracts) and name not in FORMULA_OK):
            dropped.append(name + (" (absent)" if v is None else " (formula)")); del columns[name]
        elif not ident and v.entity.key != entity:
            dropped.append(f"{name} (belongs to {v.entity.key})"); del columns[name]


trim(TABLES, dropped)
say("columns not used:", dropped)
OUTPUTS = """household_net_income household_tax household_benefits household_market_income household_refundable_tax_credits household_tax_before_refundable_credits household_state_income_tax income_tax state_income_tax
employee_payroll_tax self_employment_tax eitc ctc snap ssi tanf medicaid chip aca_ptc wic free_school_meals reduced_price_school_meals housing_assistance household_health_benefits household_state_benefits
spm_unit_net_income child_care_subsidies""".split()
REFORM = {f"gov.irs.deductions.standard.amount.{s}": {"2023-01-01.2100-12-31": a} for s, a in dict(SINGLE=21_000, JOINT=42_000, HEAD_OF_HOUSEHOLD=31_500, SEPARATE=21_000, SURVIVING_SPOUSE=42_000).items()}


def build(year, reform, drawn=None):
    tables = {k: pd.DataFrame(v) for k, v in (drawn or TABLES).items()}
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


DEPS = None
QI = "medicaid_before_expanded_qi"


class Deps:
    """In the branch QI: which results depend on the premium that the branch fixes? The others could be worked out before the branch opens."""
    def __init__(self):
        self.stack, self.flags, self.inside, self.whole, self.free, self.own, self.n = [], {}, 0, [], collections.Counter(), collections.Counter(), collections.Counter()

    def enter(self, sim, name, period):
        b = sim.branch_name; qi = b == QI; self.inside += qi
        self.stack.append([id(sim), b, name, str(period), False, False, time.perf_counter(), 0.0, [], qi])

    def leave(self):
        sim, b, name, period, dep, ran, began, under, free, qi = self.stack.pop(); t = time.perf_counter() - began
        if self.inside:
            dep = dep or name == "medicare_part_b_premium"
            if ran:
                self.flags[sim, name, period] = dep
            else:
                dep = dep or self.flags.get((sim, name, period), False)
        above = self.stack[-1] if self.stack else None
        if self.inside and ran:
            if dep:
                self.own[name] += t - under; self.n[name] += 1
                for n, x in free:
                    self.free[n] += x; self.n[n] += 1
        self.inside -= qi
        if above:
            above[7] += t
            above[4] = above[4] or (dep and self.inside > 0)
            if self.inside and ran and not dep:
                above[8].append((name, t))
        if qi and not self.inside:
            self.whole.append((name, above[2] if above else "", above[1] if above else "", round(t, 1)))
            if not dep:
                self.free[name] += t


def install():
    run = CoreSimulation._run_formula

    def timed_run(self, variable, *a, **k):
        c = CLOCK
        if DEPS is not None and DEPS.stack:
            DEPS.stack[-1][5] = True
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
            if DEPS is not None:
                DEPS.enter(self, name, a[0] if a else k.get("period"))
                try:
                    return _calculate(self, name, *a, **k)
                finally:
                    DEPS.leave()
            if c is None:
                return _calculate(self, name, *a, **k)
            who = c.formula(); c.enter(("E", who)); c.asked[name] += 1; c.asked[("by", who)] += 1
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
            c.leave(); t = time.perf_counter() - began; c.own[("L", c.formula())] += t
            kind = type(key).__name__ + ":" + str(getattr(getattr(key, "dtype", None), "kind", "?")) + (":people" if len(key) == len(TABLES["person"]["person_id"]) else ":units"); c.own[("K", kind)] += t; c.runs[("K", kind)] += 1
    VectorialParameterNodeAtInstant.__getitem__ = timed_look


class Lines:
    """every 20 ms: the deepest line of the model's own files, with the formula it belongs to, and the deepest line of all"""
    def __init__(self):
        self.model, self.deep, self.n, self.stop, self.main = collections.Counter(), collections.Counter(), 0, False, threading.get_ident()
        self.t = threading.Thread(target=self.go, daemon=True); self.t.start()

    def go(self):
        while not self.stop:
            time.sleep(0.02)
            f = sys._current_frames().get(self.main); first = f; self.n += 1; chain = []
            while f and len(chain) < 3:
                c = f.f_code
                if "/policyengine_us/variables/" in c.co_filename or "/policyengine_us/tools/general" in c.co_filename:
                    chain.append(c.co_filename.split("/")[-1] + ":" + str(f.f_lineno))
                f = f.f_back
            self.model[" < ".join(chain)] += 1
            if first:
                self.deep[first.f_code.co_filename.split("/")[-1] + ":" + first.f_code.co_name + (" < " + first.f_back.f_code.co_filename.split("/")[-1] + ":" + first.f_back.f_code.co_name if first.f_back else "")] += 1

    def told(self):
        self.stop = True; self.t.join(); return dict(n=self.n, model=self.model.most_common(400), deep=self.deep.most_common(80))


def patch_core():
    """An experiment only: what if core looked up each different key once, and turned it into text after that?"""
    from policyengine_core.parameters import vectorial_parameter_node_at_instant as m

    def string_key_indices(key, name_to_child_idx, sentinel):
        unique_keys, inverse = np.unique(key, return_inverse=True)
        return np.array([name_to_child_idx.get(k, sentinel) for k in unique_keys.astype("str")], dtype=np.intp)[inverse]
    m._string_key_indices = string_key_indices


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
                    if x.dtype.kind == "f":
                        x = x + 0.0  # a zero with a minus sign is a zero
                    held[f"{name}@{period}"] = hashlib.sha256(str(x.dtype).encode() + (x.tobytes() if x.dtype != object else repr(x.tolist()).encode())).hexdigest()[:16]
    return held


def edges(year):
    """Small runs of homes that a shortcut can get wrong, first without an entered total, then with one calculated amount entered in each. Values or the error's own words."""
    kept = {}
    targets = [n for n in os.environ.get("TARGETS", "").split() if n in SYSTEM.variables]
    for number, entered in enumerate(["", *os.environ.get("ENTER", "").split()]):
        drawn = population.draw(int(os.environ.get("EDGE", "900")), seed=year * 100 + number, only=STATED, edge=True, band=BAND); trim(drawn, []); entered, _, one = entered.partition(":")
        if entered == "NaN":
            drawn["person"]["employment_income_before_lsr"][[5, 50, 500]] = np.nan
        elif entered:
            v = SYSTEM.variables.get(entered)
        if entered and entered != "NaN" and v is None and entered not in os.environ.get("NEW", "").split():
            continue
        if one and v is None:
            entered += ":one"  # the same name as in the version that has the result
        if entered and entered != "NaN" and v is not None:  # a version without a new result runs without the entry: the others must not change
            table = drawn[v.entity.key]; size = len(next(iter(table.values()))); r = np.random.default_rng(number)
            if v.value_type is bool:
                table[entered] = r.random(size) < .5
            elif v.value_type in (float, int):
                table[entered] = np.where(r.random(size) < .2, 0, np.round(r.uniform(-200, 6 if v.value_type is int else 9_000, size), 2)).astype("int32" if v.value_type is int else "float32")
            else:
                continue
            if one:  # an entry in the first home only: everybody else keeps zero or false
                home = {"person": "person_household_id"}.get(v.entity.key)
                end = 1 if home is None else np.flatnonzero(np.asarray(drawn["person"][home]) != 0)[0]
                table[entered][end:] = 0
                if v.value_type is bool:
                    table[entered][:end] = True
                entered += ":one"
        try:
            sim = build(year, False, drawn)
        except Exception as error:
            kept[f"{entered}|build"] = type(error).__name__ + str(error)[:200]; continue
        for n in targets:
            v = SYSTEM.variables[n]
            for period in [year] if v.definition_period == "year" else [f"{year}-{m:02d}" for m in (1, 7)]:
                try:
                    x = values(sim, n, period); x = x + 0.0 if x.dtype.kind == "f" else x
                    kept[f"{entered}|{n}@{period}"] = hashlib.sha256(str(x.dtype).encode() + (x.tobytes() if x.dtype != object else repr(x.tolist()).encode())).hexdigest()[:16] + (f" {int(np.count_nonzero(x))}" if x.dtype.kind in "fib" else "")
                except Exception as error:
                    kept[f"{entered}|{n}@{period}"] = "ERROR " + type(error).__name__ + " " + str(error)[:300]
    return kept


report = {"label": label, "homes": homes, "people": len(TABLES["person"]["person_id"]), "dropped": dropped, "steps": {}}
for step in steps:
    kind, year, *rest = step.split(":"); year = int(year); reform = "reform" in rest
    if kind == "corefix":
        patch_core(); kind = "same"
    if kind == "routes":  # how many people on Medicare are in the expanded band, and by how many groups at once Medicaid takes them in
        from policyengine_core.periods import period as to_period
        from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_tier_limits import msp_tier_limits
        sim = build(year, reform); person = sim.populations["person"]; at = to_period(str(year)); get = SYSTEM.get_parameters_at_instant
        def flag(n, p=year): return values(sim, n, p).astype(bool)
        every = get(at).gov.hhs.medicare.part_b.buy_in.covers_all_medicaid_groups[person.household("state_code_str", at)].astype(bool); band = np.zeros(person.count, bool)
        for month in (at.first_month, at.first_month.offset(6, "month")):
            q, s, i = msp_tier_limits(person, month, get); _, _, f = msp_tier_limits(person, month, get, before_medicaid=True)
            band |= flag("medicare_enrolled") & flag("msp_income_eligible", str(month)) & flag("msp_asset_eligible", str(month)) & ~q & ~s & i & ~f & ~every
        groups = [n for n in get(at).gov.hhs.medicaid.eligibility.categories.covered if n != "is_medically_needy_for_medicaid"] + ["meets_medicaid_medically_needy_limits"]
        held = {n: flag(n) for n in groups}; number = sum(x.astype(int) for x in held.values())
        say(step, "people", person.count, "on Medicare", int(flag("medicare_enrolled").sum()), "in the expanded band", int(band.sum()), "with Medicaid", int((band & flag("is_medicaid_eligible")).sum()), "in 0, 1, 2, 3 groups", [int((band & (number == k)).sum()) for k in range(4)],
            "by group", {n: int((band & x).sum()) for n, x in held.items() if (band & x).any()}, "premium paid by the program", int((band & (values(sim, "msp_part_b_premium_coverage", year) > 0)).sum()))
        continue
    if kind == "edge":
        a = time.time(); kept = edges(year); (out / f"same-{label}-{step.replace(':', '-')}.json").write_text(json.dumps(kept))
        say(step, len(kept), "results,", sum(v.startswith("ERROR") for v in kept.values()), "stop,", sum(not v.startswith("ERROR") and not v.endswith(" 0") for v in kept.values()), "aren't all zero,", round(time.time() - a), "s", sorted({v[:110] for v in kept.values() if v.startswith("ERROR")})[:3])
        continue
    a, b = time.time(), time.process_time(); sim = build(year, reform); built = time.process_time() - b
    if kind in ("prof", "deps"):
        if "installed" not in globals():
            install(); installed = True
        if kind == "prof":
            CLOCK = c = Clock()
        else:
            DEPS = Deps()
    lines = Lines() if kind == "line" else None
    began, cpu = time.time(), time.process_time()
    parts = go(sim, year)
    told = lines.told() if lines else None
    wall, cpu = time.time() - began, time.process_time() - cpu
    r = report["steps"][step] = dict(built=round(built, 2), wall=round(wall, 1), cpu=round(cpu, 1), parts=[(n, round(w, 2), round(p, 2)) for n, w, p in parts], gb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 1))
    say(step, "processor", r["cpu"], "s, wall", r["wall"], "s, built in", r["built"], "s;", " ".join(f"{n}={p:.1f}" for n, w, p in parts if p > 1))
    if told:
        r["lines"] = told
    if kind == "deps":
        d, DEPS = DEPS, None
        r["deps"] = dict(whole=d.whole, dependent_own=d.own.most_common(150), free=d.free.most_common(200), runs={k: v for k, v in d.n.most_common(2000)})
        say(step, "BRANCH", len(d.whole), "times", d.whole[:12])
        say(step, "DEPENDENT own seconds", round(sum(d.own.values()), 1), "in", len(d.own), "variables;", [(k, round(v, 2)) for k, v in d.own.most_common(25)])
        say(step, "FREE", round(sum(d.free.values()), 1), "s in", len(d.free), "variables;", [(k, round(v, 2), d.n[k]) for k, v in d.free.most_common(60)])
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
        r["totals"] = dict(formulas=round(sum(t for k, t in c.own.items() if k[0] == "F"), 1), lookups=round(sum(t for k, t in c.own.items() if k[0] == "P"), 1), engine=round(sum(t for k, t in c.own.items() if k[0] == "E"), 1), branches=round(c.own[("B", "branches")], 1),
                           formula_runs=sum(n for k, n in c.runs.items() if k[0] == "F"), lookups_n=sum(n for k, n in c.runs.items() if k[0] == "P"), asked=sum(n for k, n in c.asked.items() if isinstance(k, str)), opened=sum(c.opened.values()))
        r["kinds"] = sorted(((k[1], round(t, 2), c.runs[k]) for k, t in c.own.items() if k[0] == "K"), key=lambda x: -x[1]); say(step, "KEYS", r["kinds"])
        r["by_branch"] = sorted(((b, round(t, 2), c.runs[("BRANCH", b)]) for b, t in c.branch.items()), key=lambda x: -x[1])[:200]
        r["opened"] = sorted(((k, n, round(c.opened_s[k], 2)) for k, n in c.opened.items()), key=lambda x: -x[1])[:200]
        r["asked"] = collections.Counter({k: n for k, n in c.asked.items() if isinstance(k, str)}).most_common(150)
        r["askers"] = sorted(((k[1], round(t, 2), c.asked[("by", k[1])]) for k, t in c.own.items() if k[0] == "E"), key=lambda x: -x[1])[:200]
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
    del sim; gc.collect()
    (out / f"nat-{label}.json").write_text(json.dumps(report))
say("END")
