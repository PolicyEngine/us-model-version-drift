"""How much do the SEP withdrawals in the September US file move its results (microcosm#2134)? A size, not a correction.

    python -B sep.py BUILD.h5 YEAR OUT_PREFIX [arm ...] [law ...]     needs policyengine-us, with kinds.py and moves.py beside it
Name the arms and laws one job should run; with none named it runs them all. A reform's effect needs current law from the same arm, so give
each job one arm, current_law and one reform. A job that finished says "complete": true. where.py counts whose records hold the money.

The file holds $321.9bn of taxable_sep_distributions; later national builds hold $2.2bn to $2.6bn. $321.3bn of it is on 2,323 copied people
aged 45 to 74, and every one of them has exactly $90,000. Arms: stored, the file as it is; and later_level, where every copied record's amount is
multiplied by one fraction, so the file's total is $2.4bn, as in the build of 27 November. Survey records keep theirs. The fraction is
(2.4 - survey half) / copied half, from the file's own 2024 dollars and weights, and it is applied to every copied person whatever their role or
age, so nobody stops holding a withdrawal: each holds about $511. The change is made in every year the run reads, and in the current-law copy a
reform run carries. Results are in YEAR's dollars, where both amounts are larger. Each arm runs current law and the reforms in kinds.py; a
reform's effect is a change between two runs of one arm. For these reforms the budget effect policyengine.org shows is close to minus the change in household_net_income.
What this is not: a rebuilt file, a corrected figure, or the difference between this file and a later build, where other columns moved too
(401(k) withdrawals are $61.1bn here and $85.7bn in the build of 27 November). $2.4bn is what another build holds, not a level checked against an outside source.
The weights stay the build's own. They were fitted with this money in income, to totals for adjusted gross income, federal and state income tax,
SNAP, SSI, the EITC and CTC, and Medicaid and Marketplace enrolment. So later_level misses totals the stored file was fitted to, and other income
may have been fitted too low to make room (inferred). A rebuilt file refits them, so those totals should land nearer the stored file than
later_level does (inferred, not run). That doesn't cover poverty or inequality: the build's record names no target for them. Never write that the right answer lies between the two arms.
Still as if the money were there in later_level: the weights; bank, stock and bond assets, drawn from an income that counted it, so SSI and
other asset tests; and who takes up Marketplace cover, Medicaid, SNAP and SSI, set on eligibility with it counted.
The stored arm should repeat the stored arm of kinds.py on the same file, year and engine; if it doesn't, stop and find out why.
The reforms are a full CTC refund and two rate changes. They don't test a reform to retirement income, Marketplace credits or a state's tax, where the
holders matter more, so a small change here doesn't clear those. The 2,323 records count for about 300 once weighted, and a middling state has 41: use states for direction only.
gini_net_income_households is weighted like policyengine.py's standard one; gini_net_income is weighted by people, as in kinds.py. aca_take_up_draw is turned off in every arm if the file has it.
"""
import datetime, gc, hashlib, json, os, resource, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

COLUMN, LEVEL_BN, FILE_YEAR, ARMS = "taxable_sep_distributions", 2.4, 2024, ("later_level", "stored")


def table(f, name, columns):
    t = f[name]["table"]; n = t.shape[0]
    out = {c: [] for c in columns}
    for a in range(0, n, 10_000):
        x = t[a:min(a + 10_000, n)]
        for c in columns: out[c].append(x[c].copy())
    return pd.DataFrame({c: np.concatenate(v) for c, v in out.items()})


def held(path):
    """The column on every person, with the weight, the half and the state. The file's own rows and dollars."""
    import h5py
    with h5py.File(path, "r") as f:
        names = f["person"]["table"].dtype.names; print("person columns:", len(names), "| household columns with weight or state:", [c for c in f["household"]["table"].dtype.names if "weight" in c or "state" in c])
        want = ["person_id", "person_household_id", "person_support_clone_index", "tax_unit_role_input", "age", COLUMN] + [c for c in ("taxable_ira_distributions", "taxable_401k_distributions") if c in names]
        p = table(f, "person", want); h = table(f, "household", ["household_id", "household_weight", "state_fips"])
    h = h.set_index("household_id"); assert h.index.is_unique and p.person_household_id.isin(h.index).all()
    p["w"], p["state_fips"] = h.household_weight.reindex(p.person_household_id).to_numpy(float), h.state_fips.reindex(p.person_household_id).to_numpy(int)
    p["copy"] = p.person_support_clone_index.astype(int) > 0; p["role"] = p.tax_unit_role_input.map(lambda v: v.decode() if isinstance(v, bytes) else str(v)).str.upper(); return p


def by_decile(before, after, weight, size):
    """Mean change in household net income by decile of current-law net income, as policyengine.py's decile impact: tenths of people, means over households, households below zero left out."""
    order = np.argsort(before, kind="stable"); people = np.cumsum((weight * size)[order]); d = np.empty(len(before), int); d[order] = np.minimum(np.ceil(10 * people / people[-1] - 1e-12), 10); d[before < 0] = -1
    t = pd.DataFrame(dict(decile=d, w=weight, a=before * weight, c=(after - before) * weight)); t = t[t.decile > 0].groupby("decile").sum(); return pd.DataFrame(dict(mean_income=t.a / t.w, mean_change=t.c / t.w, change_bn=t.c / 1e9))


def main(path, year, out, words):
    from importlib.metadata import version
    import kinds
    every = ("current_law", *kinds.REFORMS); assert set(words) <= set(ARMS) | set(every), f"unknown arm or law in {words}"
    arms, laws = [a for a in ARMS if a in words] or list(ARMS), [l for l in every if l in words] or list(every); assert laws[0] == "current_law", "a reform's effect needs current_law from the same job"
    old = [out + e for e in (".json", "-states.csv", "-deciles.csv") if os.path.exists(out + e)]; assert not old, f"{old} there already"
    p = held(path); amount = p[COLUMN].to_numpy(float); copies = p["copy"].to_numpy(); w0 = p.w.to_numpy(); survey_bn, copied_bn = (amount * w0)[~copies].sum() / 1e9, (amount * w0)[copies].sum() / 1e9
    assert survey_bn < LEVEL_BN < copied_bn, (survey_bn, copied_bn); k = (LEVEL_BN - survey_bn) / copied_bn; print(f"survey half {survey_bn:.3f}bn, copies {copied_bn:.3f}bn, copies multiplied by {k:.6f}", flush=True)
    sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""): sha.update(b)
    s0 = kinds.load(path, year); known = s0.tax_benefit_system.variables; assert (np.asarray(s0.calculate("person_id", year).values) == p.person_id.to_numpy()).all(), "the model's rows are in another order"
    v = known[COLUMN]; assert v.entity.key == "person" and v.definition_period == "year" and not (len(v.formulas) or getattr(v, "adds", None) or getattr(v, "subtracts", None)), "not a plain yearly input on people"
    x = np.asarray(s0.calculate(COLUMN, year).values, float); factor = x.sum() / amount.sum(); assert np.allclose(x, amount * factor, rtol=1e-3, atol=1) and np.array_equal(x != 0, amount != 0), "the model doesn't read the file's amounts"
    new = np.where(copies, x * k, x); draw = "aca_take_up_draw" in known and bool((np.asarray(s0.calculate("aca_take_up_draw", year).values) >= 0).any()); n_units = len(s0.calculate("tax_unit_id", year)); del s0; gc.collect()
    here = os.path.dirname(os.path.abspath(__file__)); runs, failed, states, deciles, before = [], [], [], [], {}
    stamp = dict(model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), dataset_sha256=sha.hexdigest(), year=year, reforms=kinds.REFORMS, weights="the build's own, not recalibrated",
                 column=COLUMN, survey_half_bn=round(survey_bn, 3), copied_half_bn=round(copied_bn, 3), level_bn=LEVEL_BN, level_source="microcosm#2134, build of 27 November", copies_multiplied_by=k, year_factor=float(factor), aca_take_up_draw_turned_off=draw,
                 label="a size, not a correction", script_sha256={f: hashlib.sha256(open(os.path.join(here, f), "rb").read()).hexdigest() for f in ("sep.py", "kinds.py", "moves.py")})

    def one(arm, law):
        t0 = time.time(); sim = kinds.load(path, year, **({} if law == "current_law" else {"reform": kinds.reform(law, year)}))
        copy = None if law == "current_law" else sim.baseline; assert law == "current_law" or copy is not None, "the reform run has no current-law copy"; both = [sim] if copy is None else [sim, copy]
        if draw:
            for s in both: s.set_input("aca_take_up_draw", year, np.full(n_units, -1.0, np.float32))
        want = new if arm == "later_level" else x
        if arm == "later_level":  # this year and the file's earlier years, on the run and on the current-law copy a reform run carries (childcare costs compare the two)
            held_by_year = {y: np.asarray(sim.calculate(COLUMN, y).values, float) for y in range(FILE_YEAR, year + 1)}
            for s in both:
                for y, a in held_by_year.items():
                    assert np.array_equal(a != 0, amount != 0), f"{y}: other people hold it"; s.set_input(COLUMN, y, np.where(copies, a * k, a).astype(np.float32))
        for s in both: assert np.allclose(np.asarray(s.calculate(COLUMN, year), float), want, rtol=1e-5, atol=0.01), "the change didn't take"
        w = np.asarray(sim.calculate("person_weight", year).values, float); r = dict(arm=arm, law=law, sep_bn=round(float((want * w).sum() / 1e9), 3))
        for name in dict.fromkeys(["taxable_retirement_distributions", "used_aca_ptc", "household_tax", "household_benefits"] + (kinds.SUMS if law == "current_law" else kinds.REFORM_SUMS)):
            if name in known: r[name + "_b"] = round(float(sim.calculate(name, year).sum() / 1e9), 3)
        poor = np.asarray(sim.calculate(kinds.POOR, year, map_to="person").values, float) > 0; age = np.asarray(sim.calculate("age", year).values, float)
        for name, m in (("spm_poverty_pct", age >= 0), ("child_spm_poverty_pct", age < 18), ("age_18_to_64_spm_poverty_pct", (age >= 18) & (age < 65)), ("age_65_plus_spm_poverty_pct", age >= 65)): r[name] = round(100 * float((poor * w)[m].sum() / w[m].sum()), 4)
        if "spm_unit_is_in_deep_spm_poverty" in known: r["deep_spm_poverty_pct"] = round(100 * float(((np.asarray(sim.calculate("spm_unit_is_in_deep_spm_poverty", year, map_to="person").values, float) > 0) * w).sum() / w.sum()), 4)
        net = sim.calculate("household_net_income", year, map_to="person"); r["gini_net_income"] = round(float(net.gini()), 5)
        own = sim.calculate("household_net_income", year); r["gini_net_income_households"], r["top_10_share"], r["top_1_share"] = (round(float(z), 5) for z in (own.gini(), own.top_10_pct_share(), own.top_1_pct_share()))
        hh = np.asarray(sim.calculate("household_id", year).values); pos = pd.Series(np.arange(len(hh)), index=hh); hw = np.asarray(sim.calculate("household_weight", year).values, float); st = np.asarray(sim.calculate("state_fips", year).values, int)
        keep = ("household_net_income", "income_tax", "dependent_income_tax", "state_income_tax", "adjusted_gross_income", "snap") if law == "current_law" else ("household_net_income", "income_tax", "dependent_income_tax", "state_income_tax")
        t = pd.DataFrame({c: np.asarray(sim.calculate(c, year, map_to="household").values, float) * hw / 1e9 for c in keep if c in known}).groupby(st).sum()
        ps = st[pos.reindex(p.person_household_id).to_numpy()]; t["spm_poverty_pct"] = 100 * pd.Series(poor * w).groupby(ps).sum() / pd.Series(w).groupby(ps).sum(); t["sep"] = pd.Series(want * w / 1e9).groupby(ps).sum(); t["holder_records"] = pd.Series(copies & (amount != 0)).groupby(ps).sum()
        inc, size = np.asarray(own.values, float), np.asarray(sim.calculate("household_count_people", year).values, float)
        if law == "current_law": before[arm] = inc
        elif arm in before: deciles.append(by_decile(before[arm], inc, hw, size).assign(arm=arm, law=law)); pd.concat(deciles).round(4).to_csv(out + "-deciles.csv")
        states.append(t.assign(arm=arm, law=law)); pd.concat(states).rename_axis("state_fips").round(5).to_csv(out + "-states.csv")
        r["seconds"], r["peak_rss"] = round(time.time() - t0), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; return r

    todo = [(arm, law) for law in laws for arm in arms]
    for arm, law in todo:
        try: r = one(arm, law); runs.append(r)
        except Exception as e: r = dict(arm=arm, law=law, error=f"{type(e).__name__}: {e}"[:400]); failed.append(r)
        print(json.dumps(r), flush=True); gc.collect()
        json.dump(dict(stamp=dict(stamp, run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")), complete=len(runs) == len(todo), runs=runs, failed=failed, planned=todo), open(out + ".json", "w"), indent=1)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:] or ARMS)
