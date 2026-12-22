"""National or state totals from one version of the model, one state at a time, so the whole file never sits in one simulation. Totals only.
    python -B by_state.py BUILD.h5 OUT.json LABEL RUN YEAR STATES VARIABLES [WORKERS]
STATES: all, or fips codes with commas. VARIABLES: names with commas; one the model lacks is listed as missing.
Each state runs in its own forked process: a state is whole, so sums over a state stay right, and the run stops if a formula ranks the nation."""
import datetime, json, multiprocessing as mp, os, sys, time, traceback
from importlib.metadata import version
import numpy as np
import trial
from policyengine_us.system import system

path, out, label, run, year, states, names = sys.argv[1:8]; workers = int(sys.argv[8]) if len(sys.argv) > 8 else 3
year, names = int(year), names.split(","); folder = out + ".parts"; os.makedirs(folder, exist_ok=True)
known = [n for n in names if n in system.variables]; missing = [n for n in names if n not in system.variables]
trial.guard(1)


def one(fips):
    t0 = time.time()
    try:
        file = trial.File(path); tables = trial.state(file, fips); sim = trial.simulate(tables, year); r = {}
        for n in known:
            s = sim.calculate(n, year); x, w = np.asarray(s.values, float), np.asarray(s.weights, float)
            r[n] = [float((x * w).sum()), float(w[x > 0].sum()), int((x > 0).sum()), int((x != 0).sum())]
        w = np.asarray(sim.calculate("person_weight", year).values, float); age = np.asarray(sim.calculate("age", year).values, float)
        poor = np.asarray(sim.calculate("spm_unit_is_in_spm_poverty", year, map_to="person").values, float) > 0
        r["_poor"] = {k: [float(w[g & poor].sum()), float(w[g].sum())] for k, g in (("all", age >= 0), ("child", age < 18))}
        trial.save(f"{folder}/{fips}.json", r); print(f"state {fips}: {len(tables['household']):,} households, {time.time() - t0:.0f} s, peak {trial.peak_gb():.2f} GB", flush=True)
    except BaseException:
        print(f"state {fips} FAILED\n{traceback.format_exc()}", flush=True); os._exit(1)


def main():
    fips = trial.File(path).read("household", ["state_fips"]).state_fips.to_numpy(int); codes, sizes = np.unique(fips, return_counts=True)
    size = dict(zip(codes.tolist(), sizes.tolist())); want = sorted(size, key=lambda c: -size[c]) if states == "all" else [int(c) for c in states.split(",")]; assert set(want) <= set(size)
    print(f"{label}: policyengine-us {version('policyengine-us')}, core {version('policyengine-core')}; {len(want)} states, {sum(size[c] for c in want):,} households; missing here: {missing or 'none'}", flush=True)
    ctx = mp.get_context("fork"); todo, live, bad = list(want), {}, []
    while todo or live:
        while todo and len(live) < workers:
            c = todo.pop(0); p = ctx.Process(target=one, args=(c,)); p.start(); live[c] = p
        for c, p in list(live.items()):
            p.join(0.5)
            if p.exitcode is not None:
                live.pop(c)
                if p.exitcode: bad.append(c); print(f"state {c}: exit code {p.exitcode}", flush=True)
    if bad: sys.exit(f"these states failed: {bad}")
    parts = {c: json.load(open(f"{folder}/{c}.json")) for c in want}; total = {}
    for n in known:
        a = np.sum([parts[c][n] for c in want], axis=0); total[n] = dict(bn=round(a[0] / 1e9, 6), units_above_zero_m=round(a[1] / 1e6, 6), records_above_zero=int(a[2]), records_not_zero=int(a[3]))
    for k in ("all", "child"):
        a = np.sum([parts[c]["_poor"][k] for c in want], axis=0); total[f"spm_poverty_{k}_pct"] = round(100 * a[0] / a[1], 5)
    by = {n: {c: round(parts[c][n][0] / 1e9, 6) for c in want if parts[c][n][0]} for n in known} if len(want) > 1 else {}
    trial.save(out, dict(label=label, year=year, states=states, missing=missing, model=f"policyengine-us {version('policyengine-us')} ({label}), policyengine-core {version('policyengine-core')}",
                         dataset_sha256=trial.sha(path), run=run, run_date=trial.now(), totals=total, by_state_bn=by))
    print(json.dumps(total, indent=0), flush=True)


if __name__ == "__main__": main()
