"""Run one state's households through policyengine-us on two versions of a US file (microcosm#2134). A size, not a correction.

    trial.py plan SPEC                      what a spec module asks for. No model, no queue
    trial.py check SPEC                     does this model have the parameters and variables it names?
    trial.py run SPEC OUT.json [--case NAME ...] [--arm stored later_level] [--blocks N] [--file PATH]
    trial.py figures SPEC OLD.json NEW.json work the figures out again from a finished run's totals. No model
    trial.py extract SPEC OUT.json          read the file, the cut and the states only, and count records. No model

Arms: stored, the file as it is; later_level, where taxable_sep_distributions on every copied person (person_support_clone_index above 0)
is multiplied by one factor, so the whole file holds $2.4bn in 2024, as final/sep.py does. The factor comes from the whole file, never the
state. The change is made in the 2024 rows, so every later year the model ages from them, and the current-law copy a reform run carries, has it too.
The weights stay the file's own. Everything else that was set with the money there stays too: assets, take-up, other income.

A state's rows are not the nation. A run stops if it computes a variable that ranks the whole population (NATIONAL), or, when a state is
split into blocks, one that sums over a state (STATEWIDE). The run also reads the installed formulas and stops if it computes any other
variable that reads the weights. Each law of each block is saved as it finishes; the same command picks up where it stopped.
The interface for spec modules is in progress/tools.md, and how to run it in out/tools.md.
"""
import sys
sys.path.sort(key=lambda p: "site-packages" in p)  # the queue puts site-packages ahead of the standard library, and this environment holds an old pathlib.py there
import argparse, datetime, functools, gc, hashlib, importlib.util, inspect, json, os, pickle, re, resource, subprocess, time, traceback
from importlib.metadata import version
from pathlib import Path
import h5py, numpy as np, pandas as pd

COLUMN, LEVEL_BN, FILE_YEAR, ARMS = "taxable_sep_distributions", 2.4, 2024, ("stored", "later_level")
GROUPS = ("tax_unit", "spm_unit", "family", "marital_unit")
FILES = {
    "sep15": dict(dataset="populace-us-2024-spm-20260915", sha256="6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84",
                  path=os.path.expanduser("~") + "/.cache/huggingface/hub/datasets--policyengine--populace-us/snapshots/931efd6c3015bc8a5b24480608fde9c47ce5d003/releases/"
                       "microcosm-us-2024-national/populace-us-2024-spm-20260915/populace_us_2024.h5"),
    "766b7c7": dict(dataset="populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z", sha256="3ce781c440a7f933b1d952ff4e9d9f65f4698c64b94d2fad165af0c662838d6c",
                    path=None, hub="policyengine/populace-us at 5d986da457223e7546cdee72e6d53ebf2aba4167, releases/microcosm-us-2024-local/"
                                   "populace-us-2024-buildo-acs-local-766b7c7-20261017T030317Z/populace_us_2024_acs_local.h5"),
}
NATIONAL = {"household_income_decile", "spm_unit_income_decile"}
STATEWIDE = {"medicaid_slcsp_state_average_cost_index", "medicaid_slcsp_state_denominator", "medicaid_slcsp_relative_cost_index"}
OWN_WEIGHTS = {"person_weight", "tax_unit_weight", "spm_unit_weight", "family_weight", "marital_unit_weight", "household_weight"}
now = lambda: datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- reading the file

class File:
    """The two layouts pandas writes, read with h5py in slices: "table" (the national file) and "fixed" (the state files)."""

    def __init__(self, path):
        self.f = h5py.File(path, "r"); self.layout = "table" if "table" in self.f["person"] else "fixed"
        assert self.layout == "table" or "axis0" in self.f["person"], "neither pandas layout"

    def rows(self, entity):
        g = self.f[entity]; return g["table"].shape[0] if self.layout == "table" else g["axis1"].shape[0]

    def columns(self, entity):
        g = self.f[entity]
        if self.layout == "table":
            names = [c for c in g["table"].dtype.names if c != "index"]; assert not any(c.startswith("values_block_") for c in names), f"{entity}: columns are packed in blocks"
            return names
        return [text(x) for x in g["axis0"][:]]

    def read(self, entity, columns=None, keep=None, step=10_000):
        """The rows where keep is true, as pandas reads them, with only this many rows in memory at once (a fixed file's text columns excepted)."""
        n = self.rows(entity); keep = np.ones(n, bool) if keep is None else np.asarray(keep, bool); assert len(keep) == n
        have = self.columns(entity); want = have if columns is None else list(columns); assert set(want) <= set(have), f"{entity} has no {sorted(set(want) - set(have))}"
        out = (self._table if self.layout == "table" else self._fixed)(self.f[entity], want, keep, step)
        return pd.DataFrame({c: out[c] for c in want}, index=pd.RangeIndex(int(keep.sum())))

    @staticmethod
    def _slices(n, keep, step):
        for a in range(0, n, step):
            m = keep[a:a + step]
            if m.any(): yield a, min(a + step, n), m

    def _table(self, g, want, keep, step):
        t = g["table"]; kind = t.id.get_type(); parts = {c: [] for c in want}
        for a, b, m in self._slices(len(keep), keep, step):
            x = t[a:b][m]
            for c in want: parts[c].append(x[c].copy())
        nan = text(g.attrs.get("nan_rep", b"nan")); out = {}
        for c in want:
            v = np.concatenate(parts[c]) if parts[c] else np.empty(0, t.dtype[c])
            if v.dtype.kind == "S":
                v = np.char.decode(v, "utf-8").astype(object); v[v == nan] = np.nan
            elif kind.get_member_type(kind.get_member_index(c.encode())).get_class() == h5py.h5t.BITFIELD: v = v.astype(bool)
            out[c] = v
        return out

    def _fixed(self, g, want, keep, step):
        out, n, wanted = {}, len(keep), set(want)
        for i in range(sum(1 for k in g if re.fullmatch(r"block\d+_items", k))):
            items = [text(x) for x in g[f"block{i}_items"][:]]; at = [j for j, c in enumerate(items) if c in wanted]
            if not at: continue
            d = g[f"block{i}_values"]
            if h5py.check_vlen_dtype(d.dtype) is not None:  # text: pandas pickles the whole block as one object, so it has to be read whole
                v = pickle.loads(d[0].tobytes()); v = np.asarray(v, object); v = v.reshape(n, -1) if v.ndim == 1 else v
                assert v.shape == (n, len(items)), (v.shape, n, len(items))
                for j in at:
                    x = v[keep, j].copy(); x[pd.isna(x)] = np.nan; out[items[j]] = x
                del v; continue
            if d.ndim != 2 or d.shape != (n, len(items)):
                assert n == 0 or 0 in d.shape, (d.shape, n, len(items)); out.update({items[j]: np.empty(0, d.dtype) for j in at}); continue
            assert "value_type" not in d.attrs, f"dates in block {i}: {items}"
            flag = d.id.get_type().get_class() == h5py.h5t.BITFIELD; size = step if d.chunks is None else max(d.chunks[0], step // d.chunks[0] * d.chunks[0]); parts = []
            for a, b, m in self._slices(n, keep, size):
                x = np.stack([d[a:b, j] for j in at], 1) if d.chunks is None and len(at) <= 4 else d[a:b][:, at]
                parts.append(x[m])
            v = np.concatenate(parts) if parts else np.empty((0, len(at)), d.dtype)
            out.update({items[j]: (v[:, k].astype(bool) if flag else v[:, k].copy()) for k, j in enumerate(at)})
        return out

    def year(self):
        if "_time_period" not in self.f: return FILE_YEAR
        g = self.f["_time_period"]; return int(g["table"][0]["values"]) if "table" in g else int(g["values"][0])


def text(x):
    if isinstance(x, np.ndarray): x = x.item()
    return x.decode("utf-8") if isinstance(x, bytes) else str(x)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 24), b""): h.update(b)
    return h.hexdigest()


def cut(file):
    """The factor final/sep.py works out: the file's own rows, 2024 dollars and weights, every state."""
    p = file.read("person", ["person_household_id", "person_support_clone_index", COLUMN]); h = file.read("household", ["household_id", "household_weight"]).set_index("household_id")
    assert h.index.is_unique and p.person_household_id.isin(h.index).all()
    w = h.household_weight.reindex(p.person_household_id).to_numpy(float); amount = p[COLUMN].to_numpy(float); copy = p.person_support_clone_index.to_numpy(int) > 0
    survey, copied = float((amount * w)[~copy].sum() / 1e9), float((amount * w)[copy].sum() / 1e9); assert survey < LEVEL_BN < copied, (survey, copied)
    return dict(column=COLUMN, level_bn=LEVEL_BN, level_source="microcosm#2134, build of 27 November", survey_half_bn=survey, copied_half_bn=copied, copies_multiplied_by=(LEVEL_BN - survey) / copied,
                copied_records=int((copy & (amount != 0)).sum()), survey_records=int((~copy & (amount != 0)).sum()), households_in_file=len(h), people_in_file=len(p), worked_out_from="the whole file")


def state(file, fips):
    """Every row of every entity that belongs to one state's households."""
    hh = file.read("household", ["household_id", "state_fips"]); mine = hh.state_fips.to_numpy(int) == fips; assert mine.any(), f"no households in state {fips}"
    people = file.read("person", ["person_household_id"] + [f"person_{u}_id" for u in GROUPS]); inside = np.isin(people.person_household_id.to_numpy(), hh.household_id.to_numpy()[mine])
    t = {"person": file.read("person", keep=inside), "household": file.read("household", keep=mine)}
    for u in GROUPS:
        ids = people[f"person_{u}_id"].to_numpy(); assert not np.isin(ids[~inside], np.unique(ids[inside])).any(), f"a {u} crosses the state line"
        t[u] = file.read(u, keep=np.isin(file.read(u, [f"{u}_id"])[f"{u}_id"].to_numpy(), ids[inside])); assert t[u][f"{u}_id"].is_unique and set(t[u][f"{u}_id"]) == set(ids[inside]), u
    home = t["person"].groupby("person_household_id").size(); assert set(home.index) == set(t["household"].household_id), "a household with nobody in it"
    for u in GROUPS: assert (t["person"].groupby(f"person_{u}_id").person_household_id.nunique() == 1).all(), f"a {u} spans households"
    c = "medicaid_claiming_tax_unit_id"
    if c in t["person"]:
        p = t["person"][t["person"][c] > 0]; assert set(zip(p.person_household_id, p[c])) <= set(zip(t["person"].person_household_id, t["person"].person_tax_unit_id)), "a Medicaid claimant in another household"
    return t


def block(tables, b, blocks):
    """The b-th of so many runs of whole households, in file order."""
    if blocks == 1: return {k: v.copy(deep=False) for k, v in tables.items()}
    n = len(tables["household"]); mine = np.arange(n) * blocks // n == b; assert mine.any(), f"{blocks} blocks of {n} households"
    h = tables["household"][mine].reset_index(drop=True); p = tables["person"]; p = p[p.person_household_id.isin(h.household_id)].reset_index(drop=True)
    return {"person": p, "household": h, **{u: tables[u][tables[u][f"{u}_id"].isin(p[f"person_{u}_id"])].reset_index(drop=True) for u in GROUPS}}


def apply_cut(tables, factor):
    p = tables["person"]; copy = p.person_support_clone_index.to_numpy(int) > 0; p[COLUMN] = np.where(copy, p[COLUMN].to_numpy(float) * factor, p[COLUMN].to_numpy(float)).astype(p[COLUMN].dtype)


def counts(tables):
    p = tables["person"]; w = tables["household"].set_index("household_id").household_weight.reindex(p.person_household_id).to_numpy(float); a = p[COLUMN].to_numpy(float); copy = p.person_support_clone_index.to_numpy(int) > 0
    return dict(households=len(tables["household"]), people=len(p), tax_units=len(tables["tax_unit"]), spm_units=len(tables["spm_unit"]), families=len(tables["family"]), marital_units=len(tables["marital_unit"]), households_weighted=float(tables["household"].household_weight.sum()), people_weighted=float(w.sum()),
                sep_records_copied=int((copy & (a != 0)).sum()), sep_records_survey=int((~copy & (a != 0)).sum()), sep_dollars_2024=float((a * w).sum()), sep_dollars_2024_copied=float((a * w)[copy].sum()))


# ---------------------------------------------------------------- the model

STOP, HIT = set(), set()


@functools.lru_cache(None)
def weight_readers():
    """Variables whose own formula reads the weights or ranks people, found in the installed source, so a newer model can't add one unseen."""
    import policyengine_us
    find, found = re.compile(r"""MicroSeries\(|sum_by_state|decile_rank|percentile_rank|["'](?:person|household|tax_unit|spm_unit|family|marital_unit)_weight["']"""), set()
    for folder in ("variables", "reforms"):
        for p in (Path(policyengine_us.__file__).parent / folder).rglob("*.py"):
            s = p.read_text()
            if find.search(s): found |= set(re.findall(r"^\s*class (\w+)\(Variable\)", s, re.M))
    return found - OWN_WEIGHTS


def guard(blocks):
    """Stop the run when a formula in STOP starts. It sits on core's formula runner, so it also sees branches and a reform's current-law copy."""
    from policyengine_core.simulations import Simulation
    found = weight_readers(); STOP.clear(); STOP.update(NATIONAL | (found - STATEWIDE) | (STATEWIDE if blocks > 1 else set()))
    if not getattr(Simulation._run_formula, "_trial", False):
        run = Simulation._run_formula
        def checked(self, variable, population, period):
            if variable.name in STOP:
                HIT.add(variable.name); raise Aggregate(f"{variable.name} ({period}) is worked out over the whole population or a whole state, and this run holds only part of it")
            return run(self, variable, population, period)
        checked._trial = True; Simulation._run_formula = checked
    return sorted(found)


class Aggregate(Exception): pass


def reform_of(law, year):
    """None, {parameter: value or {period: value}}, or a function of the year, as something Microsimulation takes."""
    if law is None or not isinstance(law, dict): return law(year) if callable(law) and not inspect.isclass(law) else law
    from policyengine_core.reforms import Reform
    return Reform.from_dict({k: v if isinstance(v, dict) else {f"{year}-01-01.{year}-12-31": v} for k, v in law.items()}, country_id="us")


def parts_of(law):
    """A law as (reform, data hook, prepare hook)."""
    if isinstance(law, dict) and law and set(law) <= {"reform", "data", "prepare"}: return law.get("reform"), law.get("data"), law.get("prepare")
    return law, None, None


def simulate(tables, year, law=None, **options):
    """A Microsimulation on these tables, aged to this year and no further."""
    from policyengine_us import Microsimulation
    from policyengine_us.data.dataset_schema import USSingleYearDataset
    reform = reform_of(law, year)
    from policyengine_us.data.economic_assumptions import extend_single_year_dataset
    return Microsimulation(dataset=extend_single_year_dataset(USSingleYearDataset(**tables, time_period=FILE_YEAR), end_year=year), **({} if reform is None else {"reform": reform}), **options)


def build(tables, factor, arm, law, year, b=None, **options):
    """The simulation for one (arm, law). Copies the tables, so the caller's stay as they were."""
    assert arm in ARMS, arm; reform, data, prepare = parts_of(law); t = {k: v.copy(deep=int(pd.__version__.split(".")[0]) < 3) for k, v in tables.items()}  # from pandas 3 a shallow copy is safe to change
    if arm == "later_level": apply_cut(t, factor)
    if "aca_take_up_draw" in t["tax_unit"]: del t["tax_unit"]["aca_take_up_draw"]  # the model's default, -1: it reads an income change as a price change
    if data: data(t, b)
    sim = simulate(t, year, reform, **options)
    if prepare: prepare(sim, b)
    return sim, t


def release(sim):
    """Let go of a finished simulation's arrays. The rules keep a link to it, so deleting the name isn't enough."""
    todo, seen = [sim], set()
    while todo:
        s = todo.pop()
        if s is None or id(s) in seen: continue
        seen.add(id(s)); todo += list((getattr(s, "branches", None) or {}).values()) + [vars(s).get("baseline"), vars(s).get("parent_branch")]
        for pop in (getattr(s, "populations", None) or {}).values(): getattr(pop, "_holders", {}).clear()
    gc.collect()


class Block:
    """What a spec's functions get. See progress/tools.md."""

    def __init__(self, case, arm, tables):
        self.case, self.arm, self.tables, self.year, self.state, self.law, self.kept, self.weights = case["name"], arm, tables, case["year"], case["state"], None, {}, {}

    def array(self, sim, name, to=None):
        v = np.asarray(sim.calculate(name, self.year, **({"map_to": to} if to else {})).values)
        return v.astype(float) if v.dtype.kind in "fiub" else v

    def weight(self, sim, entity): return self.array(sim, f"{entity}_weight")

    def total(self, sim, name):
        s = sim.calculate(name, self.year); x, w = np.asarray(s.values, float), np.asarray(s.weights, float); on = x != 0
        return {name: float((x * w).sum()), f"{name}|records": int(on.sum()), f"{name}|weighted": float(w[on].sum())}

    def count(self, label, mask, weight):
        m = np.asarray(mask, bool); return {label: float(np.asarray(weight, float)[m].sum()), f"{label}|records": int(m.sum())}

    def poverty(self, sim, variable="spm_unit_is_in_spm_poverty"):
        poor, age, w = self.array(sim, variable, "person") > 0, self.array(sim, "age"), self.weight(sim, "person"); r = {}
        for who, m in (("people", age >= 0), ("children", age < 18), ("working_age", (age >= 18) & (age < 65)), ("older", age >= 65)): r |= self.count(who, m, w) | self.count(f"poor_{who}", m & poor, w)
        return r

    def keep(self, **arrays): self.kept.setdefault(self.law, {}).update({k: np.asarray(v) for k, v in arrays.items()})


# ---------------------------------------------------------------- the spec and the run

def load_spec(path):
    path = Path(path).resolve(); sys.path.insert(0, str(path.parent)); s = importlib.util.spec_from_file_location(path.stem, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    known = {"name", "state", "year", "blocks", "laws", "totals", "measure", "compare", "figures", "published", "options"}; names = [c["name"] for c in m.CASES]
    assert m.FILE in FILES, f"FILE must be one of {sorted(FILES)}"; assert len(set(names)) == len(names), "two cases with one name"
    for c in m.CASES:
        assert set(c) <= known, f"{c['name']}: unknown {sorted(set(c) - known)}"; assert re.fullmatch(r"\w+", c["name"]) and all(re.fullmatch(r"\w+", l) and l != "compare" for l in c["laws"]), f"{c['name']}: names take letters, digits and _"
        assert "current_law" in c["laws"], f"{c['name']}: no current_law"; assert c["year"] >= FILE_YEAR and (c.get("totals") or c.get("measure")), f"{c['name']}: nothing to measure, or a year before {FILE_YEAR}"
        for k in ("measure", "compare", "figures"): assert c.get(k) is None or callable(c[k]), f"{c['name']}: {k} isn't a function"
    return m


def source(m, given):
    f = FILES[m.FILE]; path = given or f["path"]; assert path, f"{m.FILE} isn't on this machine: pass --file. It is {f['hub']}"; assert os.path.exists(path), path
    return path, f


def named(m, wanted):
    assert set(wanted or ()) <= {c["name"] for c in m.CASES}, f"no case {wanted}"; return [c for c in m.CASES if not wanted or c["name"] in wanted]


def show_law(law):
    r, data, prepare = parts_of(law); s = "current law" if r is None else json.dumps(r) if isinstance(r, dict) else getattr(r, "__name__", type(r).__name__) + "()"
    return s + (" + data hook" if data else "") + (" + prepare hook" if prepare else "")


def footprint_gb():
    try: return int(subprocess.run(["/bin/ps", "-o", "rss=", "-p", str(os.getpid())], capture_output=True, text=True).stdout) / 1e6
    except Exception: return 0.0


def peak_gb(): return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1e9 if sys.platform == "darwin" else 1e6)


def save(path, value):
    with open(str(path) + ".part", "w") as f: json.dump(value, f, indent=1)
    os.replace(str(path) + ".part", path)


def missing(cases):
    """Names a spec uses that this model doesn't have."""
    from policyengine_us.system import system
    bad = []
    for c in cases:
        bad += [f"{c['name']}: no variable {v}" for v in c.get("totals", ()) if v not in system.variables]
        for name, law in c["laws"].items():
            r = parts_of(law)[0]
            for p in r if isinstance(r, dict) else ():
                try: print(f"{c['name']} {name}: {p} is {system.parameters.get_child(p)(f'{c['year']}-01-01')} in {c['year']}", flush=True)
                except Exception as e: bad.append(f"{c['name']} {name}: {p}: {type(e).__name__}: {e}"[:300])
    return bad


def figures_of(case, laws):
    """A spec's figures from one arm's totals."""
    if not case.get("figures"): return {}
    return {k: None if v is None else float(v) for k, v in case["figures"](laws).items()}


def change(case, arms):
    """Each figure and total in both arms, and how far it moves."""
    if set(arms) != set(ARMS): return {}
    def pair(a, b): return dict(stored=a, later_level=b, difference=None if None in (a, b) else b - a, percent=None if None in (a, b) or not a else 100 * (b - a) / abs(a))
    s, l = arms["stored"], arms["later_level"]; out = {"figures": {k: pair(s["figures"].get(k), l["figures"].get(k)) | ({"published": case["published"][k]} if k in case.get("published", {}) else {}) for k in s["figures"]}}
    out["totals"] = {f"{law}/{k}": pair(s["laws"][law][k], l["laws"][law].get(k)) for law in s["laws"] if law in l["laws"] for k in s["laws"][law] if "|" not in k}; return out


def main(a):
    t0 = time.time(); m = load_spec(a.spec); cases = named(m, a.case); out = Path(a.out).resolve(); path, f = source(m, a.file); assert not (out.exists() and json.load(open(out)).get("complete")), f"{out} is finished already"
    here = Path(__file__).resolve(); scripts = {here.name: sha(here), Path(a.spec).name: sha(a.spec)}; versions = {p: version(p) for p in ("policyengine-us", "policyengine-core", "numpy", "pandas", "microdf-python")}
    blocks = {c["name"]: a.blocks or c.get("blocks", 1) for c in cases}; size = os.path.getsize(path)
    key = hashlib.sha256(json.dumps([scripts, versions, f["sha256"], size], sort_keys=True).encode()).hexdigest()[:10]
    parts = Path(str(out.with_suffix("")) + ".parts") / key; parts.mkdir(parents=True, exist_ok=True); about = parts / "file.json"
    if not about.exists():
        got = sha(path); assert got == f["sha256"], f"{path} is not {m.FILE}: {got}"; file = File(path); assert file.year() == FILE_YEAR; save(about, dict(sha256=got, layout=file.layout, cut=cut(file)))
    about = json.load(open(about)); factor = about["cut"]["copies_multiplied_by"]; print(f"{f['dataset']}: copies multiplied by {factor:.9f} | parts in {parts}", flush=True)
    todo = [(c, arm, b, law) for c in cases for law in ["*"] for arm in a.arm for b in range(blocks[c["name"]]) for law in c["laws"]]
    unit = lambda c, arm, b, law: parts / f"{c['name']}.{arm}.b{b:02d}of{blocks[c['name']]}.{law}"; failed, tables, new = [], {}, 0
    stamp = dict(label="a size, not a correction", model=f"policyengine-us {versions['policyengine-us']}, policyengine-core {versions['policyengine-core']}", versions=versions, dataset=f["dataset"], dataset_sha256=about["sha256"], dataset_layout=about["layout"],
                 cut=about["cut"], weights="the file's own, not recalibrated", arms=list(a.arm), group=getattr(m, "GROUP", None), periods={c["name"]: c["year"] for c in cases}, scripts_sha256=scripts)

    def table(c):
        if c["state"] not in tables: tables.clear(); tables[c["state"]] = state(File(path), c["state"])
        return tables[c["state"]]

    def recall(k, c, arm, b, laws):
        """What these laws kept for this block, from disk, because a fresh process may have taken over since."""
        for l in laws:
            with np.load(str(unit(c, arm, b, l)) + ".npz", allow_pickle=False) as z:
                k.kept[l] = {n[2:]: z[n] for n in z.files if n.startswith("k:")}
                if l == "current_law": k.weights = {n[2:]: z[n] for n in z.files if n.startswith("w:")}

    def compared(c, arm, b):
        """compare() for one block, once every law of it is there."""
        p = Path(str(unit(c, arm, b, "compare")) + ".json")
        if not c.get("compare") or p.exists(): return
        if any(not Path(str(unit(c, arm, b, l)) + ".json").exists() for l in c["laws"]): return
        t = block(table(c), b, blocks[c["name"]])
        if arm == "later_level": apply_cut(t, factor)
        k = Block(c, arm, t); recall(k, c, arm, b, c["laws"]); save(p, numbers(c["compare"](k)))

    def write(final=False):
        r = {}
        for c in cases:
            arms, laws = {}, {l: v for l, v in c["laws"].items()}
            for arm in a.arm:
                got = {l: [json.load(open(p)) if (p := Path(str(unit(c, arm, b, l)) + ".json")).exists() else None for b in range(blocks[c["name"]])] for l in [*laws, *(["compare"] if c.get("compare") else [])]}
                if any(x is None for v in got.values() for x in v): continue
                sums = {l: {k: sum(x["sums"][k] for x in v) for k in v[0]["sums"]} for l, v in got.items() if l != "compare"}
                if c.get("compare"): sums["compare"] = {k: sum(x[k] for x in got["compare"]) for k in got["compare"][0]}
                records = {k: sum(x["records"][k] for x in got["current_law"]) for k in got["current_law"][0]["records"]}
                try: figures = figures_of(c, sums)
                except Exception as e: figures = {}; bad = dict(case=c["name"], arm=arm, law="figures", error=f"{type(e).__name__}: {e}"[:600]); failed.append(bad) if bad not in failed else None
                arms[arm] = dict(records=records, laws=sums, figures=figures, seconds={l: round(sum(x["seconds"] for x in v)) for l, v in got.items() if l != "compare"}, peak_gb=max(x["peak_gb"] for l, v in got.items() if l != "compare" for x in v))
            r[c["name"]] = dict(state_fips=c["state"], period=c["year"], blocks=blocks[c["name"]], laws={l: show_law(v) for l, v in laws.items()}, arms=arms, change=change(c, arms))
        whole = not failed and all(set(r[c["name"]]["arms"]) == set(a.arm) for c in cases)
        save(out, dict(stamp=dict(stamp, stops={p.stem: json.load(open(p)) for p in sorted(parts.glob("guard*.json"))}, run_date=now()), complete=bool(final and whole), cases=r, failed=failed)); return whole

    left = [u for u in todo if not Path(str(unit(*u)) + ".json").exists()]; print(f"{len(todo)} runs planned, {len(todo) - len(left)} there already, {len(left)} to do", flush=True)
    if left:
        import policyengine_us; bad = missing(cases); assert not bad, "\n".join(bad); print(f"model loaded at {time.time() - t0:.0f} s, {footprint_gb():.2f} GB", flush=True)
    for i, (c, arm, b, law) in enumerate(left):
        n = blocks[c["name"]]; start = time.time(); found = guard(n); save(parts / f"guard{n}.json", dict(formulas_that_read_weights=found, stops_on=sorted(STOP))); HIT.clear(); sim = None
        try:
            t = block(table(c), b, n); k = Block(c, arm, None); recall(k, c, arm, b, [l for l in list(c["laws"])[:list(c["laws"]).index(law)] if Path(str(unit(c, arm, b, l)) + ".json").exists()]); k.law = law; sim, t = build(t, factor, arm, c["laws"][law], c["year"], k, **c.get("options", {})); k.tables = t
            assert (np.asarray(sim.calculate("person_id", c["year"]).values) == t["person"].person_id.to_numpy()).all(), "the model's rows are in another order"
            x, given = k.array(sim, COLUMN), t["person"][COLUMN].to_numpy(float); w = {e: k.weight(sim, e) for e in ("person", "tax_unit", "spm_unit", "household")}
            assert np.array_equal(x != 0, given != 0) and (not given.any() or np.allclose(x, given * (x.sum() / given.sum()), rtol=1e-3, atol=1)), "the model doesn't read the file's withdrawals"
            sums = {"sep": float((x * w["person"]).sum())}
            for v in c.get("totals", ()): sums |= k.total(sim, v)
            if c.get("measure"): sums |= numbers(c["measure"](sim, law, k))
            if HIT: raise Aggregate(f"{sorted(HIT)} was computed")
            k.keep(); np.savez_compressed(str(unit(c, arm, b, law)) + ".npz", **{f"k:{n_}": v.astype("U") if v.dtype.kind == "O" else v for n_, v in k.kept[law].items()}, **{f"w:{e}": v for e, v in w.items()})
            r = dict(sums=sums, records=counts(t), seconds=time.time() - start, peak_gb=peak_gb()); save(str(unit(c, arm, b, law)) + ".json", r); new += 1
            print(f"{c['name']} {arm} {law} block {b + 1} of {n}: {r['records']['households']:,} households, {r['seconds']:.0f} s, peak {r['peak_gb']:.2f} GB", flush=True)
        except Aggregate as e:
            failed.append(dict(case=c["name"], arm=arm, law=law, block=b, error=str(e))); write(); traceback.print_exc(); print(f"STOPPED: {e}", flush=True); sys.exit(3)
        except Exception as e:
            failed.append(dict(case=c["name"], arm=arm, law=law, block=b, error=f"{type(e).__name__}: {e}"[:600])); traceback.print_exc()
        if sim is not None: release(sim)
        sim = t = k = None; gc.collect(); compared(c, arm, b); write()
        if i + 1 < len(left) and new and not failed and footprint_gb() > a.restart_gb:  # a fresh process in place of this one, under the same pid, so memory can't creep up
            print(f"holding {footprint_gb():.2f} GB: starting afresh for the other {len(left) - i - 1}", flush=True); sys.stdout.flush(); os.execv(sys.executable, [sys.executable, *sys.orig_argv[1:]])
    for c in cases:
        for arm in a.arm:
            for b in range(blocks[c["name"]]): compared(c, arm, b)
    whole = write(final=True); show(out); print(f"{'complete' if whole else 'NOT COMPLETE'}: {out}, {time.time() - t0:.0f} s in this process", flush=True); sys.exit(0 if whole else 1)


def numbers(d):
    d = {k: (int(v) if isinstance(v, (int, np.integer)) else float(v)) for k, v in d.items()}; assert all(np.isfinite(v) for v in d.values()), {k: v for k, v in d.items() if not np.isfinite(v)}; return d


def show(path):
    j = json.load(open(path)); f = lambda x: "-" if x is None else f"{x:,.4f}" if abs(x) < 1000 else f"{x:,.0f}"
    for name, c in j["cases"].items():
        print(f"\n{name}: state {c['state_fips']}, {c['period']}"); r = next(iter(c["arms"].values()), {}).get("records", {}); print("  records", {k: v for k, v in r.items() if "weighted" not in k and "dollars" not in k})
        for part in ("figures", "totals"):
            for k, v in c["change"].get(part, {}).items(): print(f"  {k:<60} {f(v['stored']):>20} {f(v['later_level']):>20} {f(v['difference']):>18} {'' if v['percent'] is None else format(v['percent'], '+.2f') + '%':>10}")
    for x in j["failed"]: print("FAILED", x)


if __name__ == "__main__":
    q = argparse.ArgumentParser(); s = q.add_subparsers(dest="do", required=True)
    for do in ("plan", "check", "run", "figures", "extract"):
        p = s.add_parser(do); p.add_argument("spec"); p.add_argument("--case", nargs="+")
        if do in ("run", "extract"): p.add_argument("out"); p.add_argument("--file")
        if do == "figures": p.add_argument("old"); p.add_argument("out")
        if do == "run": p.add_argument("--arm", nargs="+", default=list(ARMS), choices=ARMS); p.add_argument("--blocks", type=int); p.add_argument("--restart-gb", type=float, default=0.55 * float(os.environ.get("CAP_GB", 14)))
    a = q.parse_args()
    if a.do == "run": main(a)
    m = load_spec(a.spec); cases = named(m, a.case)
    if a.do == "plan":
        for c in cases:
            print(f"{c['name']}: state {c['state']}, {c['year']}, {c.get('blocks', 1)} block(s), file {m.FILE}"); [print(f"  {k}: {show_law(v)}") for k, v in c["laws"].items()]; print("  totals:", list(c.get("totals", ())), "| functions:", [k for k in ("measure", "compare", "figures") if c.get(k)], "| published:", list(c.get("published", {})))
    if a.do == "check":
        import policyengine_us; bad = missing(cases); print("\n".join(bad) if bad else "every parameter and variable named is in this model"); print("formulas that read the weights:", sorted(weight_readers())); sys.exit(bool(bad))
    if a.do == "extract":
        assert not os.path.exists(a.out), f"{a.out} is there already"; path, f = source(m, a.file); t0 = time.time(); got = sha(path); assert got == f["sha256"], got; file = File(path); k = cut(file); r = {}
        for st in dict.fromkeys(c["state"] for c in cases):
            t = state(file, st); r[st] = {"stored": counts(t)}; apply_cut(t, k["copies_multiplied_by"]); r[st]["later_level"] = counts(t)
        save(a.out, dict(dataset=f["dataset"], dataset_sha256=got, layout=file.layout, cut=k, states=r, seconds=time.time() - t0, peak_gb=peak_gb(), script_sha256=sha(__file__), run_date=now())); print(json.dumps(r, indent=1))
    if a.do == "figures":
        assert not os.path.exists(a.out), f"{a.out} is there already"; j = json.load(open(a.old)); assert all(x["law"] == "figures" for x in j["failed"]) and all(j["cases"][c["name"]]["arms"] for c in cases), "that run didn't finish"
        for c in cases:
            r = j["cases"][c["name"]]
            for arm in r["arms"].values(): arm["figures"] = figures_of(c, arm["laws"])
            r["change"] = change(c, r["arms"])
        j["failed"] = []; j["complete"] = len(cases) == len(j["cases"]) and all(set(r["arms"]) == set(j["stamp"]["arms"]) for r in j["cases"].values())
        j["stamp"] |= dict(figures_worked_out_again=now(), figures_spec_sha256=sha(a.spec), from_run=os.path.basename(a.old), from_run_sha256=sha(a.old)); save(a.out, j); show(a.out)
