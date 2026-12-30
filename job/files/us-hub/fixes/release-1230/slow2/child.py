"""Keeps one version of policyengine-us loaded and answers questions about households: one JSON line in, one JSON line out."""
import inspect, json, re, sys, time, traceback, warnings

warnings.filterwarnings("ignore")
repo = sys.argv[1]
talk = sys.stdout
sys.stdout = sys.stderr
import numpy as np  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_core import periods  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
from policyengine_us.model_api import add  # noqa: E402

assert policyengine_us.__file__.startswith(repo + "/"), policyengine_us.__file__
SYSTEM = Simulation.default_tax_benefit_system_instance

import collections  # noqa: E402
BRANCHES, FORMULAS, CALLERS = collections.Counter(), collections.Counter(), collections.Counter()


def spy():
    """counts branches by name and caller, and formula runs by variable"""
    import policyengine_core.simulations as sims
    seen = set()
    for cls in type.mro(Simulation) + [sims.Simulation]:
        for name in ("get_branch", "clone", "_run_formula"):
            if name in vars(cls) and (cls, name) not in seen:
                seen.add((cls, name)); real = vars(cls)[name]
                def make(real, name, cls):
                    def wrapped(self, *a, **k):
                        if name == "_run_formula":
                            v = a[0] if a else k.get("variable"); FORMULAS[getattr(v, "name", str(v))] += 1
                        else:
                            f, where = sys._getframe(1), []
                            while f and len(where) < 4:
                                if "/policyengine_us/" in f.f_code.co_filename and "/system.py" not in f.f_code.co_filename or f.f_code.co_name == "formula":
                                    where.append(f.f_code.co_filename.split("/")[-1] + ":" + str(f.f_lineno) + ":" + f.f_code.co_name)
                                f = f.f_back
                            BRANCHES[name + " " + str(a[0] if a else k.get("name", ""))[:60]] += 1; CALLERS[name + " <- " + " <- ".join(where)] += 1
                        return real(self, *a, **k)
                    return wrapped
                setattr(cls, name, make(real, name, cls))


def told():
    for title, c in (("BRANCHES", BRANCHES), ("CALLERS", CALLERS), ("FORMULAS", FORMULAS)):
        print("COUNT", title, len(c), sum(c.values()), file=sys.stderr)
        for k, v in c.most_common(25):
            print("COUNT   ", v, k[:330], file=sys.stderr)
    sys.stderr.flush(); BRANCHES.clear(); CALLERS.clear(); FORMULAS.clear()


try:
    spy()
except Exception as error:
    print("NO SPY", repr(error), file=sys.stderr, flush=True)

PLURAL = {"person": "people", "tax_unit": "tax_units", "spm_unit": "spm_units", "family": "families", "marital_unit": "marital_units", "household": "households"}
SUPPLEMENTS = """ak_ssp al_ssp ca_state_supplement ca_capi co_oap co_state_supplement ct_ssp dc_ossp de_ssp fl_oss ga_ssp hi_oss ia_ssa id_aabd il_aabd in_ssp ks_sspp ky_ssp la_oss ma_state_supplement md_paa me_ssp mi_ssp mn_msa mo_ssp mt_ssp
nc_sa ne_aabd nh_ssp nj_ssp nm_ssi_state_supplement nv_oss ny_ssp oh_rss ok_ssp or_ssp pa_ssp ri_ssp sc_ssi_state_supplement sd_ssp tx_ssi_state_supplement ut_ssp va_ag vt_aabd wa_ssp wi_ssp wy_ssp""".split()
TOTALS = {"state_supplement": SUPPLEMENTS, "snap_in_year": ["snap"], "ssi_in_year": ["ssi"], "msp_in_year": ["msp"],
          "state_unemployment_insurance": [f"{s}_ui" for s in "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split()]}
LISTS = "household_benefits household_state_benefits household_local_benefits household_health_benefits household_health_costs household_refundable_state_credits household_head_start_benefits spm_unit_benefits".split()


def meta():
    found = {}
    for name, v in SYSTEM.variables.items():
        kind = v.value_type.__name__ if v.value_type.__name__ in ("bool", "int", "float", "str", "date") else "Enum"
        try:
            where = inspect.getfile(type(v)).replace(repo + "/", "")
        except Exception:
            where = ""
        found[name] = dict(entity=v.entity.key, type=kind, period=v.definition_period, unit=str(v.unit), file=where, adds=v.adds if isinstance(v.adds, list) else [],
                           input=not v.formulas and not v.adds and not v.subtracts, options=[o.name for o in v.possible_values] if kind == "Enum" else None,
                           default=v.default_value.name if kind == "Enum" else (v.default_value if kind != "date" else None))
    lists = {}
    for name in LISTS:
        try:
            lists[name] = sorted({x for year in (2026, 2027) for x in getattr(SYSTEM.parameters(f"{year}-07-01").gov.household, name)})
        except Exception as error:
            lists[name] = []
    return dict(variables=found, lists=lists, parameters=sorted({p.name for p in SYSTEM.parameters.get_descendants() if type(p).__name__ in ("Parameter", "ParameterScale")}))


def situation(homes, year):
    s = {p: {} for p in PLURAL.values()}
    for h, home in enumerate(homes):
        names = [f"h{h}p{i}" for i in range(len(home["people"]))]
        for name, person in zip(names, home["people"]):
            s["people"][name] = {k: {year: v} for k, v in person.items()}
        given = home["given"]
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(home[entity]):
                s[PLURAL[entity]][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members], **({k: {year: v} for k, v in given.get(entity, {}).items()} if u == 0 else {})}
        for entity in ("spm_unit", "family", "household"):
            s[PLURAL[entity]][f"h{h}{entity}"] = {"members": names, **{k: {year: v} for k, v in given.get(entity, {}).items()}}
    return s


import faulthandler, resource  # noqa: E402
faulthandler.dump_traceback_later(120, repeat=True, file=sys.stderr)


def clock(name, began):
    t = time.time() - began
    if t > 1.5:
        print(f"SLOW {name} {t:.1f} s, {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.1f} GB", file=sys.stderr, flush=True)


def answer(homes, year, outputs, months=(1, 7, 10)):
    sim = Simulation(situation=situation(homes, year), start_instant=f"{min(year, 2024)}-01-01")
    owner = {key: np.array([int(re.match(r"h(\d+)", str(i))[1]) for i in population.ids]) for key, population in sim.populations.items()}
    result = {}
    print("BUILT", len(homes), "homes", year, file=sys.stderr, flush=True)
    last = [None, time.time()]
    for name in [*outputs, "THE END"]:
        if last[0]:
            clock(*last)
        last = [name, time.time()]
        if name == "THE END":
            break
        if name in TOTALS:  # no variables of the model: the states' own supplements to SSI together, and the whole year of monthly programs
            try:
                values = np.asarray(add(sim.populations["household"], periods.period(str(year)), [n for n in TOTALS[name] if n in SYSTEM.variables])).tolist()
                result[name] = [[] for _ in homes]
                for o, x in zip(owner["household"], values):
                    result[name][o].append(round(float(x), 3))
            except Exception as error:
                result[name] = "ERROR " + type(error).__name__ + ": " + re.sub(r"\s+", " ", str(error))[:300]
            continue
        v = sim.tax_benefit_system.variables.get(name)
        if v is None:
            result[name] = "ABSENT"
            continue
        monthly = v.definition_period == "month"
        for period in [f"{year}-{k:02d}" for k in months] if monthly else [str(year)]:
            key = f"{name}@{period[5:]}" if monthly else name
            try:
                values = np.asarray(sim.calculate(name, period, decode_enums=True)).tolist()
                rows = [[] for _ in homes]
                for o, x in zip(owner[v.entity.key], values):
                    rows[o].append(round(x, 3) if isinstance(x, float) else x)
                result[key] = rows
            except Exception as error:
                result[key] = "ERROR " + type(error).__name__ + ": " + re.sub(r"\s+", " ", str(error))[:300]
    return result


def exact(cases):
    """Test cases as they are written: any period, any input. Returns the amount of each expected result."""
    from policyengine_core.simulations import SimulationBuilder
    out = []
    for case in cases:
        got = {}
        try:
            builder = SimulationBuilder(); builder.set_default_period(str(case["period"]))
            sim = builder.build_from_dict(SYSTEM, json.loads(json.dumps(case["input"])))
            def read(name, period):
                v = SYSTEM.variables[name]
                if v.definition_period == "year" and len(str(period)) > 4:  # a yearly amount is shared over the months, a yearly answer isn't
                    x = np.asarray(sim.calculate_divide(name, period) if v.value_type is float else sim.calculate(name, str(period)[:4], decode_enums=True)).tolist()
                else:
                    x = np.asarray(sim.calculate(name, period, decode_enums=True)).tolist()
                return [round(y, 4) if isinstance(y, float) else y for y in x]
            def walk(expected, at=""):
                for key, value in expected.items():
                    if key in SYSTEM.variables:
                        for period, want in value.items() if isinstance(value, dict) else [(str(case["period"]), value)]:
                            try:
                                v = SYSTEM.variables[key]
                                x = read(key, period) if v.definition_period != "month" or len(str(period)) > 4 else [round(float(y), 4) for y in np.asarray(sim.calculate_add(key, period)).tolist()]
                                if at:
                                    ids = [str(i) for i in sim.populations[v.entity.key].ids]
                                    x = [x[ids.index(at)]] if at in ids else x
                                got[f"{at}.{key}@{period}"] = [want, x]
                            except Exception as error:
                                got[f"{at}.{key}@{period}"] = [want, "ERROR " + type(error).__name__ + ": " + str(error)[:200]]
                    elif isinstance(value, dict):
                        walk(value, "" if key in PLURAL.values() or key in PLURAL else key)
            walk(case["output"])
        except Exception as error:
            got = "ERROR " + type(error).__name__ + ": " + re.sub(r"\s+", " ", str(error))[:300]
        out.append(got)
    return out


def main():
    for line in sys.stdin:
        ask = json.loads(line)
        try:
            began = time.time()
            got = {"meta": meta, "run": lambda: answer(ask["homes"], ask["year"], ask["outputs"], ask.get("months", (1, 7, 10))), "exact": lambda: exact(ask["cases"])}[ask["do"]]()
            reply = {"ok": got, "seconds": round(time.time() - began, 1)}
            if ask["do"] == "run" and ask.get("tell"):
                told()
        except Exception:
            reply = {"error": traceback.format_exc()[-1500:]}
        talk.write(json.dumps(reply) + "\n"); talk.flush()


main()
