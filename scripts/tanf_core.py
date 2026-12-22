"""Why does TANF answer a cut in one income differently on two versions of policyengine-core? A check of the engine, not a result.

    tanf_core.py run  BUILD.h5 YEAR ARM ORDER OUT.npz             TANF for every SPM unit; prints totals by state
    tanf_core.py dump BUILD.h5 YEAR ARM ORDER A.npz B.npz OUT.pkl every stored value for the units where A and B differ
    tanf_core.py diff A.pkl B.pkl                                 which variables differ on those units, counts and sums only

ARM is stored or later_level (sep.py's cut). ORDER is first (TANF is the first thing worked out) or last (after household net income).
"""
import json, os, pickle, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kinds, sep


def simulation(path, year, arm, order):
    p = sep.held(path); amount = p[sep.COLUMN].to_numpy(float); copies = p["copy"].to_numpy(); w0 = p.w.to_numpy()
    k = (sep.LEVEL_BN - (amount * w0)[~copies].sum() / 1e9) / ((amount * w0)[copies].sum() / 1e9)
    sim = kinds.load(path, year); assert (np.asarray(sim.calculate("person_id", year).values) == p.person_id.to_numpy()).all()
    if arm == "later_level":
        held = {y: np.asarray(sim.calculate(sep.COLUMN, y).values, float) for y in range(sep.FILE_YEAR, year + 1)}
        for y, a in held.items(): sim.set_input(sep.COLUMN, y, np.where(copies, a * k, a).astype(np.float32))
    if order == "last": sim.calculate("household_net_income", year)
    return sim


def tanf(sim, year):
    g = lambda v: np.asarray(sim.calculate(v, year).values)
    unit, value, w = g("spm_unit_id"), g("tanf").astype(float), g("spm_unit_weight").astype(float)
    home, st = g("household_id"), g("state_fips").astype(int); ps, ph = g("person_spm_unit_id"), g("person_household_id")
    first = pd.Series(ph, index=ps).groupby(level=0).first(); state = pd.Series(st, index=home).reindex(first.reindex(unit).to_numpy()).to_numpy()
    return dict(unit=unit, tanf=value, w=w, state=state)


def run(path, year, arm, order, out):
    from importlib.metadata import version
    t0 = time.time(); r = tanf(simulation(path, year, arm, order), year); np.savez(out, **r); by = pd.Series(r["tanf"] * r["w"] / 1e9).groupby(r["state"]).sum()
    print(json.dumps(dict(core=version("policyengine-core"), us=version("policyengine-us"), arm=arm, order=order, tanf_bn=round(float((r["tanf"] * r["w"]).sum() / 1e9), 4), units=int((r["tanf"] > 0).sum()), seconds=round(time.time() - t0), by_state_bn={int(s): round(float(v), 5) for s, v in by.items() if v})), flush=True)


def differing(a, b):
    x, y = np.load(a), np.load(b); assert (x["unit"] == y["unit"]).all(); d = y["tanf"] - x["tanf"]; m = np.abs(d) > 1
    t = pd.DataFrame(dict(state=x["state"], up=d > 1, down=d < -1, bn=d * x["w"] / 1e9))[m]; print(f"{a} to {b}: {m.sum()} units differ by over $1"); print(t.groupby("state").agg(up=("up", "sum"), down=("down", "sum"), bn=("bn", "sum")).round(5).to_string() if m.any() else "", flush=True)
    return x["unit"][m]


def dump(path, year, arm, order, a, b, out):
    units = differing(a, b)[:400]; sim = simulation(path, year, arm, order); sim.calculate("tanf", year); g = lambda v: np.asarray(sim.calculate(v, year).values)
    ps, ph, pt = g("person_spm_unit_id"), g("person_household_id"), g("person_tax_unit_id"); people = np.isin(ps, units)
    rows = dict(person=np.flatnonzero(people), spm_unit=np.flatnonzero(np.isin(g("spm_unit_id"), units)), household=np.flatnonzero(np.isin(g("household_id"), ph[people])), tax_unit=np.flatnonzero(np.isin(g("tax_unit_id"), pt[people]))); kept = {}
    for name, pop in sim.populations.items():
        if name not in rows: continue
        for v, holder in pop._holders.items():
            for period in holder.get_known_periods():
                try: x = holder.get_array(period)
                except Exception as e: kept[name, v, str(period)] = f"{type(e).__name__}"; continue
                if x is not None and len(x) == pop.count: x = np.asarray(x)[rows[name]]; kept[name, v, str(period)] = x.astype(str) if x.dtype.kind in "OSU" else x.astype(float)
    pickle.dump(kept, open(out, "wb")); print("kept", len(kept), "arrays for", len(units), "units", flush=True)


def diff(a, b):
    x, y = pickle.load(open(a, "rb")), pickle.load(open(b, "rb")); out = {}
    for k in [k for k in x if k in y]:
        p, q = x[k], y[k]
        if isinstance(p, str) or isinstance(q, str) or p.shape != q.shape: continue
        m = p != q if p.dtype.kind == "U" or q.dtype.kind == "U" else ~np.isclose(p, q, rtol=1e-5, atol=.01, equal_nan=True)
        if m.any(): o = out.setdefault((k[0], k[1]), dict(periods=0, rows=0, first=0., second=0.)); o["periods"] += 1; o["rows"] += int(m.sum()); o["first"] += 0 if p.dtype.kind == "U" else float(np.nansum(p[m])); o["second"] += 0 if q.dtype.kind == "U" else float(np.nansum(q[m]))
    t = pd.DataFrame([dict(entity=e, variable=v, **o) for (e, v), o in out.items()]); print("arrays in both:", sum(k in y for k in x), "| only in the first:", sum(k not in y for k in x), "| only in the second:", sum(k not in x for k in y)); print(t.to_string(index=False) if len(t) else "nothing differs")
    only = lambda p, q: pd.Series([k[1] for k in p if k not in q]).value_counts().head(40); print("only in the first:\n", only(x, y).to_string(), "\nonly in the second:\n", only(y, x).to_string())


if __name__ == "__main__":
    a = sys.argv
    if a[1] == "run": run(a[2], int(a[3]), a[4], a[5], a[6])
    elif a[1] == "dump": dump(a[2], int(a[3]), *a[4:9])
    else: diff(a[2], a[3])
