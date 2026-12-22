"""What does moving tax-return income off dependents do to federal tax in a Microcosm US build (microcosm#2105)?

    python -B tax_effect.py BUILD.h5 YEAR OUT.json [arm ...]      needs policyengine-us, and routes.py beside this file
    python -B tax_effect.py --selftest                            made-up table, no policyengine-us

One simulation per arm, at the build's own weights:
  stored      the file as it is
  first_row   where nobody in the unit reported a kind of income in the survey, a dependent's amount moves to the unit's head
  filers_all  first_row, and every other dependent on a copied record goes back to what they reported in the survey. The
              amount the build gave them moves to the head, so the head and spouse hold the whole predicted total
Only copied units whose every member is found on the survey record change. No row, weight or other column does.
What this is not: a build. A real fix changes the later steps (the level pin to the donor, reconciliation, calibration), so
these are effects at fixed weights and unpinned levels, good for size and direction.
"""
import datetime, gc, hashlib, json, os, resource, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from routes import FLOORED, SIGNED, route

ARMS = ("stored", "first_row", "filers_all")
KEYS = ["person_id", "person_household_id", "person_tax_unit_id", "person_source_id", "person_support_clone_index", "tax_unit_role_input"]
PERSON = ["dependent_income_tax"]
TOTALS = ["income_tax", "adjusted_gross_income", "household_tax_before_refundable_credits", "state_income_tax", "snap"]


def places(p, hs):
    """Row positions the moves need. p holds KEYS in file order, hs the household source id of each person."""
    role = p.tax_unit_role_input.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.upper()
    assert role.isin(["HEAD", "SPOUSE", "DEPENDENT"]).all(), role.unique()[:6]
    at, clone, unit = np.arange(len(p)), p.person_support_clone_index.to_numpy(int), p.person_tax_unit_id.to_numpy()
    key = pd.MultiIndex.from_arrays([np.asarray(hs), p.person_source_id.to_numpy()]); survey = pd.Series(at[clone == 0], index=key[clone == 0])
    assert survey.index.is_unique, "a survey person appears twice"
    twin = survey.reindex(key).to_numpy(float); found = ~np.isnan(twin)
    heads = role.eq("HEAD").to_numpy(); assert not pd.Series(unit[heads]).duplicated().any(), "a unit with two heads"
    head = pd.Series(at[heads], index=unit[heads]).reindex(unit).to_numpy(float)
    whole = pd.Series(found).groupby(unit).transform("all").to_numpy()
    use = (clone > 0) & whole & ~np.isnan(head)
    dep = role.eq("DEPENDENT").to_numpy()
    print(f"copied people {int((clone > 0).sum())}, in a unit that can change {int(use.sum())}, dependents among them {int((use & dep).sum())}", flush=True)
    return dict(dep=dep, clone=clone, unit=unit, use=use, twin=np.where(found, twin, 0).astype(int), head=np.where(np.isnan(head), 0, head).astype(int))


def moved(x, at, arm, signed):
    """The column after the arm's move. x holds the column in file order."""
    x = np.asarray(x, float); out = x.copy(); pick = at["use"]
    if arm == "stored": return out
    basis = x[at["twin"]] if signed else np.clip(x[at["twin"]], 0, None)
    r = np.full(len(x), "", object); r[pick] = route(at["unit"][pick], basis[pick])
    go = pick & at["dep"] & (x != 0) & (r == "first row")
    if arm == "filers_all": go = go | (pick & at["dep"] & (r != "first row") & ((x != 0) | (basis != 0)))
    np.add.at(out, at["head"][go], x[go]); out[go] = 0.0
    if arm == "filers_all":
        back = go & (r != "first row"); out[back] = x[at["twin"]][back]
    return out


def selftest():
    # unit 1: survey, head and child. unit 2: its copy, child listed first and holding a first-row total of 100. unit 3 and 4: the
    # same with a child who reported 5 and the copy giving the child all of 80. unit 5: a copy with no survey record.
    p = pd.DataFrame(dict(person_id=range(9), person_household_id=[1, 1, 2, 2, 3, 3, 4, 4, 5], person_tax_unit_id=[1, 1, 2, 2, 3, 3, 4, 4, 5], person_source_id=[1, 2, 1, 2, 1, 2, 1, 2, 1],
                          person_support_clone_index=[0, 0, 1, 1, 0, 0, 1, 1, 1], tax_unit_role_input=[b"DEPENDENT", b"HEAD"] * 4 + [b"HEAD"]))
    at = places(p, [10, 10, 10, 10, 11, 11, 11, 11, 12]); x = np.array([0, 0, 100, 0, 5, 0, 80, 0, 7.0])
    assert list(moved(x, at, "stored", False)) == list(x)
    assert list(moved(x, at, "first_row", False)) == [0, 0, 0, 100, 5, 0, 80, 0, 7]
    assert list(moved(x, at, "filers_all", False)) == [0, 0, 0, 100, 5, 0, 5, 80, 7]
    loss = np.array([0, 0, -100, 0, 0, 0, 0, 0, 0.0]); assert list(moved(loss, at, "first_row", True)) == [0, 0, 0, -100, 0, 0, 0, 0, 0]
    # an amount moves whole: each unit's total holds in first_row, and rises only by the survey amounts in filers_all
    rng = np.random.default_rng(1)
    for _ in range(200):
        x = np.where(rng.random(9) < .4, 0, rng.integers(-50, 50, 9)).astype(float)
        tot = lambda v: np.bincount(p.person_tax_unit_id, v)
        assert np.allclose(tot(moved(x, at, "first_row", True)), tot(x))
        gain = tot(moved(x, at, "filers_all", True)) - tot(x); deps = at["use"] & at["dep"]
        assert np.allclose(gain, np.bincount(p.person_tax_unit_id, np.where(deps, x[at["twin"]], 0)))
    print("selftest ok")


def main(path, year, out, arms):
    from importlib.metadata import version
    from policyengine_us import Microsimulation
    with pd.HDFStore(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns)
        n = s.get_storer("person").nrows; p = pd.concat([s.select("person", columns=KEYS, start=a, stop=min(a + 100_000, n)) for a in range(0, n, 100_000)])
        h = s.select("household", columns=["household_id", "household_source_id"]).set_index("household_id")
    p = p.reset_index(drop=True); at = places(p, p.person_household_id.map(h.household_source_id)); sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""): sha.update(b)
    results, inputs = [], {}
    for arm in arms:
        t0 = time.time(); sim = Microsimulation(dataset=path); known = sim.tax_benefit_system.variables
        columns = [c for c in FLOORED + SIGNED if c in have and c in known]
        if not inputs:
            print("in the file but not in this model:", [c for c in FLOORED + SIGNED if c in have and c not in known], flush=True)
            assert (np.asarray(sim.calculate("person_id", year).values) == p.person_id.to_numpy()).all(), "the model's rows are in another order"
            inputs = {c: np.asarray(sim.calculate(c, year).values, float) for c in columns}
            high = at["dep"] & (sum(inputs[c] for c in columns if not c.startswith("social_security_")) > 1e5)  # the same people in every arm
            del sim; gc.collect(); sim = Microsimulation(dataset=path)  # a fresh one, so nothing computed above is reused
        held = {}
        for c in columns:
            x = moved(inputs[c], at, arm, c in SIGNED); held[c] = x
            if arm != "stored" and not np.array_equal(x, inputs[c]): sim.set_input(c, year, x.astype(np.float32))
        w = np.asarray(sim.calculate("person_weight", year).values, float)
        for c in columns: assert np.isclose((np.asarray(sim.calculate(c, year).values, float) * w).sum(), (held[c] * w).sum(), rtol=1e-4, atol=1e6), f"{c}: the move didn't take"
        r = dict(arm=arm, dependents_hold_b={c: round(float((held[c] * w)[at["dep"]].sum() / 1e9), 3) for c in columns})
        for v in PERSON:
            t = np.asarray(sim.calculate(v, year).values, float) * w / 1e9
            r[v + "_b"] = round(float(t.sum()), 3); r[v + "_by_clone_b"] = {int(k): round(float(t[at["clone"] == k].sum()), 3) for k in np.unique(at["clone"])}
            r[v + "_dependents_over_100k_as_stored_b"] = round(float(t[high].sum()), 3); r["dependents_over_100k_as_stored_records"] = int(high.sum())
        for v in TOTALS:
            if v in known: r[v + "_b"] = round(float(sim.calculate(v, year).sum() / 1e9), 3)
        r["seconds"], r["peak_rss"] = round(time.time() - t0), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        results.append(r); print(json.dumps(r), flush=True); del sim; gc.collect()
        stamp = dict(model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), dataset_sha256=sha.hexdigest(), year=year,
                     run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), weights="the build's own, not recalibrated", script_sha256=hashlib.sha256(open(__file__, "rb").read()).hexdigest())
        json.dump(dict(stamp=stamp, runs=results), open(out, "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--selftest"]: selftest(); sys.exit()
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:] or ARMS)
