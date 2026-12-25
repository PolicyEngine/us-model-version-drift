"""Independent checks of policyengine-us#13086. Synthetic households only."""
import copy, json, sys, tempfile, time, traceback, warnings
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from policyengine_core.data import Dataset
from policyengine_core.reforms import Reform
from policyengine_us import Simulation, Microsimulation
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter import snap_utility_allowance_type as mod

VAR = "snap_utility_allowance_type"
SIX = list(mod.HEATING_COOLING_INPUTS)
FIPS = [1,2,4,5,6,8,9,10,11,12,13,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,44,45,46,47,48,49,50,51,53,54,55,56]
HE = {6,8,9,11,25,24,23,26,30,36,41,42,44,50,53}
def live():
    """Globals of the formula the model runs (the variable is loaded under another module name)."""
    v = Simulation(situation={"people": {"a": {"age": {2026: 40}}}}).tax_benefit_system.variables[VAR]
    return list(v.formulas.values())[0].__globals__
G = live(); on = G["missing_heating_cooling_data"]
OFF = lambda s: False
class rule:
    def __init__(self, f): self.f = f
    def __enter__(self):
        G["missing_heating_cooling_data"] = self.f
    def __exit__(self, *a): G["missing_heating_cooling_data"] = on
log = []
def rec(name, ok, detail=""):
    log.append((name, ok)); print(("PASS " if ok is True else "FAIL " if ok is False else "NOTE ") + name, detail, flush=True)
def case(f):
    t = time.time()
    try: f()
    except Exception as e:
        rec(f.__name__ + " raised", None, f"{type(e).__name__}: {str(e)[:300]}"); traceback.print_exc(limit=-3)
    print(f"  [{f.__name__} {time.time()-t:.0f}s]", flush=True)

def data(year=2026, states=(6,), extra=None, ages=(40, 75), wages=12000):
    n = len(states) * len(ages); ids = list(range(n)); c = {f"{e}_id": ids for e in ("person","household","tax_unit","spm_unit","family","marital_unit")}
    c[f"age__{year}"] = list(ages) * len(states); c[f"state_fips__{year}"] = [s for s in states for _ in ages]
    c[f"household_weight__{year}"] = [1000.0] * n; c[f"employment_income__{year}"] = [wages] * n; c[f"rent__{year}"] = [9000.0] * n
    for k, v in (extra or {}).items(): c[k if "__" in k else f"{k}__{year}"] = v if isinstance(v, list) else [v] * n
    return Dataset.from_dataframe(pd.DataFrame(c), time_period=year)
def types(sim, m):
    x = sim.calculate(VAR, m); return x.decode_to_str().tolist() if hasattr(x, "decode_to_str") else [str(v) for v in np.asarray(x)]
def off(build, m, var=None):
    with rule(OFF):
        s = build(); return types(s, m) if var is None else np.asarray(s.calculate(var, m)).tolist()
ZERO = {"heating_type": "UNSPECIFIED", "heating_expense": 0.0, "has_heating_expense": False, "has_cooling_expense": False, "has_heating_cooling_expense": False, "heating_cooling_expense": 0.0}
YES = {"heating_type": "NATURAL_GAS", "heating_expense": 500.0, "has_heating_expense": True, "has_cooling_expense": True, "has_heating_cooling_expense": True, "heating_cooling_expense": 500.0}

def months_and_states():
    for year, months in ((2024, ("2024-01","2024-12")), (2025, ("2025-01","2025-06","2025-07","2025-08","2025-12")), (2026, ("2026-01","2026-10")), (2027, ("2027-01",))):
        b = lambda: Simulation(dataset=data(year, FIPS)); s = b()
        with rule(OFF): o = b(); base = {m: types(o, m) for m in months}
        for m in months:
            a = types(s, m); d = {(FIPS[i//2], (40,75)[i%2], base[m][i], a[i]) for i in range(len(a)) if a[i] != base[m][i]}
            want = {(f, 40, "NONE", "SUA") for f in HE} if m >= "2025-08" else set()
            rec(f"all 51 states {m}", d == want, f"{len(d)} households differ from main")
def six_facts():
    for name in SIX:
        for lab, val in (("no", ZERO[name]), ("yes", YES[name])):
            b = lambda: Simulation(dataset=data(extra={name: val}))
            a, o = types(b(), "2026-01"), off(b, "2026-01"); rec(f"data file with {name}={val}: same as main", a == o, f"{a}")
def typed():
    def sit(**x):
        p = {"a": {"age": {2025: 40, 2026: 40}}, "e": {"age": {2025: 75, 2026: 75}}}
        s = {"people": p, "households": {k: {"members": [k], "state_fips": {2025: 6, 2026: 6}} for k in p}}
        for g in ("families","marital_units","tax_units","spm_units"): s[g] = {k: {"members": [k]} for k in p}
        for k in p: s["spm_units"][k].update({n: {2025: v, 2026: v} for n, v in x.items()})
        return s
    for x in [{}] + [{n: v[n]} for n in SIX for v in (ZERO, YES)]:
        for m in ("2025-07", "2025-08", "2026-01"):
            b = lambda: Simulation(situation=sit(**x)); a, o = types(b(), m), off(b, m)
            if a != o or not x: rec(f"typed {x} {m}: same as main", a == o, f"{a}")
    rec("typed households, 13 inputs by 3 months", True, "any difference is listed above")
def order():
    ref = types(Simulation(dataset=data()), "2026-01")
    s = Simulation(dataset=data())
    for y in (2025, 2026, 2027):
        for n in SIX: s.calculate(n, y)
    s.calculate("snap", "2026-03"); s.calculate("household_net_income", 2026); s.calculate("utility_expense", 2026)
    rec("six facts, SNAP and net income calculated first", types(s, "2026-01") == ref == ["SUA","SUA"], str(ref))
    s2 = Simulation(dataset=data()); s2.calculate("has_heating_cooling_expense", 2026, map_to="person"); c = s2.clone(); b = s2.get_branch("x").get_branch("y");
    rec("clone and nested branch after calculating", types(c,"2026-01") == types(b,"2026-01") == ref)
class Bump(Reform):
    def apply(self):
        def f(p):
            p.gov.usda.snap.income.deductions.earned_income.update(start=__import__("policyengine_core.periods", fromlist=["instant"]).instant("2026-01-01"), stop=__import__("policyengine_core.periods", fromlist=["instant"]).instant("2030-12-31"), value=0.3); return p
        self.modify_parameters(f)
class Repeal(Reform):
    def apply(self):
        from policyengine_core.periods import instant
        def f(p):
            p.gov.usda.snap.income.deductions.utility.heat_and_eat_requires_elderly_disabled.update(start=instant("2025-01-01"), stop=instant("2035-12-31"), value=False); return p
        self.modify_parameters(f)
def reforms():
    s = Simulation(dataset=data(), reform=Bump); rec("reform and its baseline agree on a file without facts", types(s,"2026-01") == types(s.baseline,"2026-01") == ["SUA","SUA"])
    s = Simulation(dataset=data(extra={"has_heating_expense": False}), reform=Bump); rec("reform and its baseline agree on a file with a fact", types(s,"2026-01") == types(s.baseline,"2026-01") == ["NONE","SUA"])
    for lab, x in (("without facts", None), ("with a fact", {"has_heating_expense": False})):
        s = Simulation(dataset=data(extra=x), reform=Repeal); a, b = (np.asarray(q.calculate("snap","2026-01")).round(2).tolist() for q in (s, s.baseline)); rec(f"repealing the 2025 limit, file {lab}", None, f"SNAP repeal {a} baseline {b}")
    s = Simulation(dataset=data(), reform=Bump); s.set_input("has_heating_expense", 2026, np.array([False, False])); rec("fact set on a reformed simulation after loading", None, f"reform {types(s,'2026-01')} baseline {types(s.baseline,'2026-01')}")
    s = Simulation(dataset=data()); b = s.get_branch("early"); s.set_input("has_heating_expense", 2026, np.array([False, False])); rec("fact set on the parent after a branch was made", None, f"parent {types(s,'2026-01')} branch {types(b,'2026-01')}")
    try:
        s = Simulation(dataset=data(), reform=Bump); rec("current-law simulation", types(s.current_law_simulation(), "2026-01") == ["SUA","SUA"])
    except Exception as e: rec("current-law simulation", None, repr(e)[:200])
def samples():
    many = tuple([6] * 10)
    for lab, x, w in (("no fact", None, "SUA"), ("fact, all no", {"has_heating_expense": False}, "NONE"), ("heating_type all unspecified", {"heating_type": "UNSPECIFIED"}, "NONE"), ("fact, first household only", {"has_heating_expense": [True] + [False]*19}, "NONE")):
        for calc in (False, True):
            s = Microsimulation(dataset=data(states=many, extra=x))
            if calc: s.calculate("has_heating_cooling_expense", 2026); s.calculate(VAR, "2026-01")
            r = s.subsample(n=6, seed=1) or s; r = r if hasattr(r, "calculate") else s
            t = types(r, "2026-01"); age = np.asarray(r.calculate("age", 2026, map_to="spm_unit")); got = {t[i] for i in range(len(t)) if age[i] < 60}
            rec(f"subsample, {lab}, calculated first={calc}", got <= {w, "SUA"} if "first household" in lab else got <= {w}, f"{len(t)} units, under 60: {got}")
def other_years():
    s = Simulation(dataset=data(2024, extra={"has_heating_expense": False})); rec("2024 file with a fact, read in 2026", types(s,"2026-01")[0] == "NONE", str(types(s,"2026-01")))
    s = Simulation(dataset=data(2024)); rec("2024 file without facts, read in 2026", types(s,"2026-01") == ["SUA","SUA"], str(types(s,"2026-01")))
def reload():
    s = Simulation(dataset=data()); s.calculate("snap", "2026-01")
    df = s.to_input_dataframe(); print("   exported", list(df)[:14]); r = Simulation(dataset=df); rec("export inputs and reload", types(r,"2026-01") == ["SUA","SUA"], str(types(r,"2026-01")))
    df = s.to_input_dataframe(include_computed_variables=True); hit = [c for c in df if c.split("__")[0] in SIX]; rec("export with calculated columns", None, f"six facts exported: {hit}")
def extracted():
    s = Simulation(dataset=data()); file = types(s, "2026-01"); snap = np.asarray(s.calculate("snap", "2026-01")).round(2).tolist()
    sit = s.extract_person(0); sit = sit if isinstance(sit, dict) else json.loads(sit); r = Simulation(situation=sit)
    from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
    t = types(r, "2026-01"); rec("household extracted from a file gives the file's answer", t[0] == file[0], f"file {file[0]} SNAP {snap[0]}; extracted {t[0]} SNAP {np.asarray(r.calculate('snap','2026-01')).round(2).tolist()}; is_over_dataset {r.is_over_dataset}, holds_dataset_inputs {holds_dataset_inputs(r)}")
def dumped():
    from policyengine_core.tools.simulation_dumper import dump_simulation, restore_simulation
    from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
    s = Simulation(dataset=data()); d = tempfile.mkdtemp() + "/d"; dump_simulation(s, d); r = restore_simulation(d, s.tax_benefit_system)
    t = types(r, "2026-01"); rec("dump and restore gives the file's answer", t == types(s, "2026-01"), f"{t}; is_over_dataset {getattr(r,'is_over_dataset',None)}, holds_dataset_inputs {holds_dataset_inputs(r)}")
def proposed_fix():
    """The same rule with holds_dataset_inputs in place of is_over_dataset."""
    from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
    fix = lambda s: holds_dataset_inputs(s) and not any(s.get_holder(n).get_input_periods(s.branch_name) for n in SIX)
    with rule(fix):
        for lab, x in (("no facts", None), ("a fact, no", {"has_heating_expense": False}), ("a fact, yes", {"has_heating_expense": True})):
            s = Simulation(dataset=data(extra=x)); sit = s.extract_person(0); sit = sit if isinstance(sit, dict) else json.loads(sit)
            f, e = types(s, "2026-01"), types(Simulation(situation=sit), "2026-01"); rec(f"with the fix, extracted household agrees, {lab}", f[0] == e[0], f"file {f[0]} extracted {e[0]}")
        s = Simulation(situation={"people": {"a": {"age": {2026: 40}}}, "households": {"h": {"members": ["a"], "state_fips": {2026: 6}}}, "spm_units": {"s": {"members": ["a"]}}})
        rec("with the fix, a typed household keeps the limit", types(s, "2026-01") == ["NONE"], str(types(s, "2026-01")))
def amounts():
    for st in (6, 36, 48):
        b = lambda: Simulation(dataset=data(states=(st,))); a = np.asarray(b().calculate("snap","2026-01")).round(2).tolist(); rec(f"SNAP, state {st}, one adult 40 / 75, $1,000 wages, $750 rent", None, f"head {a} main {np.round(off(b,'2026-01','snap'),2).tolist()}")
import policyengine_core
from importlib.metadata import version
print("core", version("policyengine-core"), "us", version("policyengine-us"))
with rule(OFF): a = types(Simulation(dataset=data()), "2026-01")
b = types(Simulation(dataset=data()), "2026-01")
rec("CONTROL: the switch works (off is main's rule)", a == ["NONE", "SUA"] and b == ["SUA", "SUA"], f"off {a} on {b}")
if a == b: raise SystemExit("the switch does not work; nothing below would mean anything")
for f in (months_and_states, six_facts, typed, order, reforms, samples, other_years, reload, extracted, dumped, proposed_fix, amounts): case(f)
print("SUMMARY", {k: sum(1 for _, o in log if o is v) for k, v in (("pass", True), ("fail", False), ("note", None))}, "failed:", [n for n, o in log if o is False])
