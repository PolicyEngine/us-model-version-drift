"""One side of the comparison: its own environment with its own policyengine-core and policyengine-us. One JSON line in, one JSON line out.
child_api.py <side> <policyengine-us version> <policyengine-core version> <the household API's checkout>
"api" answers requests with the household API's own get_calculate; "run" answers many homes in one simulation, as the release comparison does."""
import contextlib, importlib.metadata, inspect, io, json, logging, os, pathlib, re, sys, time, traceback, types, warnings

warnings.filterwarnings("ignore")
side, WANT_US, WANT_CORE, API = sys.argv[1:5]
talk = sys.stdout
sys.stdout = sys.stderr
import numpy as np  # noqa: E402
import policyengine_core  # noqa: E402
import policyengine_us  # noqa: E402
from policyengine_core import periods  # noqa: E402
from policyengine_us import Simulation  # noqa: E402
from policyengine_us.model_api import add  # noqa: E402

FOUND = {n: importlib.metadata.version(n) for n in ("policyengine-us", "policyengine-core", "numpy", "pandas")}
SITE = str(pathlib.Path(policyengine_us.__file__).parent.parent)
print(f"SIDE {side}: policyengine-us {FOUND['policyengine-us']}, policyengine-core {FOUND['policyengine-core']}, numpy {FOUND['numpy']}, pandas {FOUND['pandas']}, Python {sys.version.split()[0]}; {policyengine_us.__file__}; {policyengine_core.__file__}", flush=True)
if (FOUND["policyengine-us"], FOUND["policyengine-core"]) != (WANT_US, WANT_CORE) or pathlib.Path(policyengine_core.__file__).parent.parent != pathlib.Path(SITE) or not SITE.startswith(sys.prefix):
    sys.exit(f"SIDE {side}: not policyengine-us {WANT_US} with policyengine-core {WANT_CORE}")
SYSTEM = getattr(Simulation, "default_tax_benefit_system_instance", None) or policyengine_us.CountryTaxBenefitSystem()
PLURAL = {"person": "people", "tax_unit": "tax_units", "spm_unit": "spm_units", "family": "families", "marital_unit": "marital_units", "household": "households"}
SUPPLEMENTS = """ak_ssp al_ssp ca_state_supplement ca_capi co_oap co_state_supplement ct_ssp dc_ossp de_ssp fl_oss ga_ssp hi_oss ia_ssa id_aabd il_aabd in_ssp ks_sspp ky_ssp la_oss ma_state_supplement md_paa me_ssp mi_ssp mn_msa mo_ssp mt_ssp
nc_sa ne_aabd nh_ssp nj_ssp nm_ssi_state_supplement nv_oss ny_ssp oh_rss ok_ssp or_ssp pa_ssp ri_ssp sc_ssi_state_supplement sd_ssp tx_ssi_state_supplement ut_ssp va_ag vt_aabd wa_ssp wi_ssp wy_ssp""".split()
TOTALS = {"state_supplement": SUPPLEMENTS, "snap_in_year": ["snap"], "ssi_in_year": ["ssi"], "msp_in_year": ["msp"],
          "state_unemployment_insurance": [f"{s}_ui" for s in "al ak az ar ca co ct de dc fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split()]}
LISTS = "household_benefits household_state_benefits household_local_benefits household_health_benefits household_health_costs household_refundable_state_credits household_head_start_benefits spm_unit_benefits".split()
one_line = lambda text, size=300: re.sub(r"\s+", " ", str(text))[:size]


def load_api():
    """The API's own endpoint, with the United States as its only country."""
    import flask
    sys.path[:0] = [f"{API}/libs/household-api", f"{API}/libs/household-common", f"{API}/libs/household-analytics"]
    logging.disable(logging.CRITICAL)
    home = pathlib.Path(API, "libs/household-api/policyengine_household_api")

    def load(name, path, change=lambda s: s):
        module = types.ModuleType(name); module.__file__ = str(path); sys.modules[name] = module
        exec(compile(change(path.read_text()), str(path), "exec"), module.__dict__)
        return module

    def us_only(source):
        short, found = re.subn(r"^COUNTRIES = \{\n.*?^\}\n", "COUNTRIES = {}\n", source, flags=re.M | re.S)
        if found != 1:
            sys.exit("the API's list of countries isn't where it was")
        return short
    country = load("policyengine_household_api.country", home / "country.py", us_only)
    country.PolicyEngineCountry.build_metadata = lambda self: None   # only the metadata page needs it
    own, policyengine_us.CountryTaxBenefitSystem = policyengine_us.CountryTaxBenefitSystem, lambda: SYSTEM   # one system in memory, not two
    country.COUNTRIES["us"] = country.PolicyEngineCountry("policyengine_us", "us")
    policyengine_us.CountryTaxBenefitSystem = own
    endpoint = load("policyengine_household_api.endpoints.household_only", home / "endpoints/household.py")
    build = policyengine_us.Simulation

    def keep(*a, **k):   # the simulation that the API made, so that its entries can be read back
        sim = build(*a, **k); LAST[:] = [sim]
        return sim
    policyengine_us.Simulation = keep
    print(f"SIDE {side}: the API's own get_calculate is loaded; it names version {country.COUNTRIES['us'].policyengine_bundle}", flush=True)
    return flask.Flask("household-api"), endpoint.get_calculate


APP, LAST = [], []


def kept(sim, entries, year):
    """Reads the entered values back from the simulation: name -> [entered, found again]. A version that drops an entry, or puts it on somebody else, shows here."""
    places = {key: {str(i): n for n, i in enumerate(population.ids)} for key, population in sim.populations.items()}
    read, found = {}, {}
    for name, ident, value in entries:
        v = SYSTEM.variables.get(name)
        if v is None or v.value_type.__name__ == "date":
            continue
        numeric = v.value_type in (int, float)
        try:
            if name not in read:
                stock = not str(getattr(v, "quantity_type", "flow")).lower().endswith("flow")
                if v.definition_period != "month":
                    read[name] = sim.calculate(name, str(year), decode_enums=True)
                elif numeric and not stock:
                    read[name] = sum(np.asarray(sim.calculate(name, f"{year}-{m:02d}"), dtype=float) for m in range(1, 13))
                else:
                    read[name] = sim.calculate(name, f"{year}-01", decode_enums=True)
            got = np.asarray(read[name])[places[v.entity.key][ident]]
            same = abs(float(got) - float(value)) <= max(0.02, 1e-5 * abs(float(value))) if numeric else bool(got) == bool(value) if v.value_type is bool else str(got) == str(value)
        except Exception:
            same = False
        n = found.setdefault(name, [0, 0]); n[0] += 1; n[1] += bool(same)
    return found


def api(requests):
    if not APP:
        APP.extend(load_api())
    app, calculate = APP
    out = []
    for body in requests:
        began, said = time.time(), io.StringIO()
        with contextlib.redirect_stdout(said), app.test_request_context("/us/calculate", method="POST", json={"household": body}):
            try:
                reply = calculate("us"); status, got = reply.status_code, json.loads(reply.get_data(as_text=True))
            except Exception as error:
                status, got = 599, {"message": f"{type(error).__name__}: {error}"}
        entered = [(name, ident, value) for plural, records in body.items() if isinstance(records, dict) for ident, record in records.items() for name, by_period in record.items() if isinstance(by_period, dict) for period, value in by_period.items() if value is not None and len(period) == 4]
        year = next((period for records in [body["people"]] for record in records.values() for by_period in record.values() for period in by_period), "2026")[:4]
        entries = kept(LAST[0], entered, year) if status == 200 and LAST and "axes" not in body else {}; LAST.clear()
        broken = {m[1]: one_line(m[2]) for m in re.finditer(r"^Error computing (\w+) for .*?: (.*)$", said.getvalue(), re.M)}
        values, result = {}, got.get("result") or {}
        for plural, records in body.items():
            if isinstance(records, dict):
                for ident, record in records.items():
                    for name, by_period in record.items():
                        for period, value in by_period.items() if isinstance(by_period, dict) else ():
                            if value is None:
                                values.setdefault(f"{name}@{period}", []).append(((result.get(plural) or {}).get(ident) or {}).get(name, {}).get(period))
        out.append(dict(status=status, message=one_line(got.get("message") or "", 400), errors=[one_line(e) for e in got.get("errors") or []][:20], broken=broken, values=values, entries=entries, seconds=round(time.time() - began, 2)))
    return out


def meta():
    found = {}
    for name, v in SYSTEM.variables.items():
        kind = v.value_type.__name__ if v.value_type.__name__ in ("bool", "int", "float", "str", "date") else "Enum"
        try:
            where = inspect.getfile(type(v)).replace(SITE + "/", "")
        except Exception:
            where = ""
        found[name] = dict(entity=v.entity.key, type=kind, period=v.definition_period, unit=str(v.unit), file=where, adds=v.adds if isinstance(v.adds, list) else [], flow=str(getattr(v, "quantity_type", "flow")).lower().endswith("flow"),
                           input=not v.formulas and not v.adds and not v.subtracts, options=[o.name for o in v.possible_values] if kind == "Enum" else None,
                           default=v.default_value.name if kind == "Enum" else (v.default_value if kind != "date" else None))
    lists = {}
    for name in LISTS:
        try:
            lists[name] = sorted({x for year in (2026, 2027) for x in getattr(SYSTEM.parameters(f"{year}-07-01").gov.household, name)})
        except Exception:
            lists[name] = []
    return dict(variables=found, lists=lists, found=FOUND, site=SITE)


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


def answer(homes, year, outputs):
    """Results by home. A monthly amount of money is added up over the year; a monthly yes or no is read in January, July and October."""
    sim = Simulation(situation=situation(homes, year), start_instant=f"{min(year, 2024)}-01-01")
    owner = {key: np.array([int(re.match(r"h(\d+)", str(i))[1]) for i in population.ids]) for key, population in sim.populations.items()}
    result = {}

    def put(key, entity, work):
        try:
            rows = [[] for _ in homes]
            for o, x in zip(owner[entity], np.asarray(work()).tolist()):
                rows[o].append(round(x, 3) if isinstance(x, float) else x)
            result[key] = rows
        except Exception as error:
            result[key] = "ERROR " + type(error).__name__ + ": " + one_line(error)
    for name in outputs:
        v = sim.tax_benefit_system.variables.get(name)
        if name in TOTALS:  # no variables of the model: the states' own supplements to SSI together, and the whole year of monthly programs
            put(name, "household", lambda: add(sim.populations["household"], periods.period(str(year)), [n for n in TOTALS[name] if n in SYSTEM.variables]))
        elif v is None:
            result[name] = "ABSENT: this version has no such result"
        elif v.definition_period == "month" and v.value_type is float and "currency" in str(v.unit):
            put(name, v.entity.key, lambda: sim.calculate_add(name, str(year)))
        elif v.definition_period == "month":
            for k in (1, 7, 10):
                put(f"{name}@{k:02d}", v.entity.key, lambda: sim.calculate(name, f"{year}-{k:02d}", decode_enums=True))
        else:
            put(name, v.entity.key, lambda: sim.calculate(name, str(year), decode_enums=True))
    result["ENTRIES"] = kept(sim, entries_of(homes), year)   # after the results, so that reading changes none of them
    return result


def entries_of(homes):
    for h, home in enumerate(homes):
        for i, person in enumerate(home["people"]):
            yield from ((k, f"h{h}p{i}", v) for k, v in person.items())
        for entity, given in home["given"].items():
            yield from ((k, f"h{h}{entity}" + ("0" if entity in ("tax_unit", "marital_unit") else ""), v) for k, v in given.items())


def main():
    for line in sys.stdin:
        ask = json.loads(line)
        try:
            began = time.time()
            got = {"meta": meta, "run": lambda: answer(ask["homes"], ask["year"], ask["outputs"]), "api": lambda: api(ask["requests"])}[ask["do"]]()
            reply = {"ok": got, "seconds": round(time.time() - began, 1)}
        except Exception:
            reply = {"error": traceback.format_exc()[-1500:]}
        reply["gb"] = round(int(open("/proc/self/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1e9, 2)
        reply["peak"] = round(int(re.search(r"VmHWM:\s+(\d+)", open("/proc/self/status").read())[1]) / 1e6, 2)
        talk.write(json.dumps(reply) + "\n"); talk.flush()


main()
