"""Which kinds of result does moving tax-return income off dependents change (microcosm#2105)?

    python -B kinds.py BUILD.h5 YEAR OUT_PREFIX [arm ...] [law ...]     needs policyengine-us, and moves.py beside it
    python -B kinds.py --check                                 are the outputs and reform parameters in this model?

Name the arms and laws one job should run; with none named it runs them all. Laws: current_law and the reforms below. A reform's effect needs
current law from the same arm.

Arms: stored, the file as it is; moved, where each dependent on a copied record holds what they reported and the rest goes to the
unit's head; and dropped, where the rest of the income leaves the file. moves.py says what leaves and what is given back.
Neither arm is a rebuilt file, and a rebuilt file can fall outside both, so don't call them limits or write "between". What refitting is
expected to do (inferred, not run): adjusted gross income is fitted without dependents, so filers' income and tax should go back near the
stored file, which is the dropped arm. Totals fitted over everybody, such as partnership and S corporation income, should go back near the
moved arm. The moved arm gives heads only the excess; the real fix also leaves filers what the dependents keep.
Each arm runs current law and three simple reforms, chosen because they touch parents' tax, credits and high incomes. A reform's effect is
the change in household net income, both runs' weights the same.
Dependents' own tax (dependent_income_tax) is separate from filers' (income_tax): add the two for all federal income tax. Writes
OUT_PREFIX.json (national, stamped) and OUT_PREFIX-states.csv (current law, by state). If the file carries aca_take_up_draw, every arm
turns it off (-1, the model's own default), because the model reads an income change as a price change; an extra run, published, leaves it on.
Limits to state beside any result: earlier years keep the old amounts (Medicare's income-related premium reads two years back); bank and stock
assets, premiums and last year's self-employment stay as they are, so SNAP, SSI and Medicaid move only through income; a dependent's
service business that goes to a head with their own business takes the head's flag. ACS and survey records are untouched, and so are
disability benefits, workers' compensation, child support and care expenses on copies. A reform run carries its own current-law copy of the
file, and in 2.230.2 child care costs compare the two, so every change is made in both. Versions of this script before 22 December 2026, 05:00 UTC changed only
the run: their reform effects for moved and dropped hold a part that isn't the reform. Their current-law rows and stored rows are right.
The Gini is of household net income by person, not adjusted for household size, so it isn't PolicyEngine's published one. peak_rss is KB on Linux.
National files have few records behind a state: use the state table for direction and rough size only.
What this is not: a rebuilt file. The prediction, the level pin and calibration aren't rerun.
"""
import datetime, gc, hashlib, json, os, resource, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from moves import AMOUNTS, FLAG_COLUMNS, KEYS, RAW, SOCIAL, UNTAXED, after, flags_after, number, people, plan

ARMS = ("stored", "moved", "dropped")

SUMS = ["household_net_income", "household_market_income", "household_benefits", "household_tax_before_refundable_credits", "household_refundable_tax_credits",
        "income_tax", "dependent_income_tax", "adjusted_gross_income", "taxable_income", "state_income_tax", "eitc", "ctc", "refundable_ctc", "snap", "ssi", "medicaid_cost", "qualified_business_income_deduction"]
POOR = "spm_unit_is_in_spm_poverty"
REFORMS = {"ctc_fully_refundable": {"gov.irs.credits.ctc.refundable.fully_refundable": True}, "top_rate_39_6": {"gov.irs.income.bracket.rates.7": 0.396}, 
           "every_rate_plus_1": {f"gov.irs.income.bracket.rates.{i}": x for i, x in enumerate((0.11, 0.13, 0.23, 0.25, 0.33, 0.36, 0.38), 1)}}
REFORM_SUMS = ["household_net_income", "income_tax", "dependent_income_tax", "household_tax_before_refundable_credits", "household_refundable_tax_credits", "state_income_tax"]


def reform(name, year):
    from policyengine_core.reforms import Reform
    return Reform.from_dict({k: {f"{year}-01-01.{year}-12-31": v} for k, v in REFORMS[name].items()}, country_id="us")


def check():
    from policyengine_us import CountryTaxBenefitSystem
    s = CountryTaxBenefitSystem(); print("missing outputs:", [v for v in SUMS + REFORM_SUMS + [POOR, "aca_take_up_draw"] if v not in s.variables])
    print("inputs not in this model:", [c for c in AMOUNTS + FLAG_COLUMNS if c not in s.variables])
    odd = [c for c in AMOUNTS + FLAG_COLUMNS if c in s.variables for v in [s.variables[c]] if v.entity.key != "person" or v.definition_period != "year" or c not in SOCIAL and (len(v.formulas) or getattr(v, "adds", None) or getattr(v, "subtracts", None))]
    assert not odd, f"not plain yearly inputs on people: {odd}"; print("every other input is a plain yearly one on people; the Social Security parts have formulas, and a value set on one overrides them")
    for r in REFORMS.values():
        for path in r:
            node = s.parameters
            for part in path.split("."): node = node.children[part] if hasattr(node, "children") else node[int(part)]
            print(path, node("2026-01-01"))


def load(path, year, **kw):
    """The model on the file, without the years after this one where the model allows it: they only take memory."""
    from policyengine_us import Microsimulation
    try: return Microsimulation(dataset=path, dataset_end_year=year, **kw)
    except TypeError: return Microsimulation(dataset=path, **kw)


def no_fit(checks):
    """Stop if people's own answers don't reproduce the survey half. Interest fits fewer, because the build drops some small survey amounts."""
    poor = {c: v for c, v in checks.items() if "over answer" not in c and v is not None and v < (0.5 if c == "taxable_interest_income" else 0.95)}; assert not poor, f"own answers don't fit the survey half: {poor}"
    blind = [c for c in (*SOCIAL, "employment_income_before_lsr") if c in checks and checks[c] is None]; assert not blind, f"no survey record reports {blind}, so there is nothing to check copies against"


def main(path, year, out, words):
    every = ("current_law", *REFORMS); assert set(words) <= set(ARMS) | set(every), f"unknown arm or law in {words}"
    arms, laws = [a for a in ARMS if a in words] or list(ARMS), [l for l in every if l in words] or list(every)
    assert not os.path.exists(out + ".json"), f"{out}.json is there already"
    from importlib.metadata import version
    with pd.HDFStore(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); n = s.get_storer("person").nrows
        listed = [c for c in AMOUNTS if c in have]; flags = [f for f in FLAG_COLUMNS if f in have]; draw_in_file = "aca_take_up_draw" in s.select("tax_unit", start=0, stop=1).columns
        p = pd.concat([s.select("person", columns=KEYS + RAW + [c for c in UNTAXED if c in have] + listed, start=a, stop=min(a + 100_000, n)) for a in range(0, n, 100_000)]).reset_index(drop=True)
    who = people(p); share, back, checks = plan(p, who); held = {c: number(p[c]) for c in listed}; p = p[KEYS].copy(); print("share of survey-half reporters whose column equals their own answer, and the Social Security factors:", checks, flush=True); no_fit(checks); sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""): sha.update(b)
    inputs, runs, states = None, [], []
    def wanted(arm):
        """Every column the arm changes, as the model should hold it."""
        if arm not in ("moved", "dropped"): return {}
        new = {c: after(c, x, share, back, who, arm, factor[c]) for c, x in inputs.items()} | flags_after({**inputs, **marks}, share, who, arm)
        return {c: y for c, y in new.items() if not np.array_equal(y, marks[c] if c in marks else inputs[c])}
    def sim_for(arm, law, new):
        sim = load(path, year, **({} if law == "current_law" else {"reform": reform(law, year)}))
        copy = None if law == "current_law" else sim.baseline; assert law == "current_law" or copy is not None, "the reform run has no current-law copy"
        both = [sim] if copy is None else [sim, copy]
        for s in both:
            if draw_in_file and arm != "published" and "aca_take_up_draw" in known: s.set_input("aca_take_up_draw", year, np.full(len(s.calculate("tax_unit_id", year)), -1.0, np.float32))
            for c, y in new.items(): s.set_input(c, year, y if y.dtype == bool else y.astype(np.float32))
        return sim, both
    s0 = load(path, year); known = s0.tax_benefit_system.variables; assert (np.asarray(s0.calculate("person_id", year).values) == p.person_id.to_numpy()).all(), "the model's rows are in another order"
    inputs = {c: np.asarray(s0.calculate(c, year).values, float) for c in listed if c in known}; marks = {f: np.asarray(s0.calculate(f, year).values, bool) for f in flags if f in known}; w0 = np.asarray(s0.calculate("person_weight", year).values, float); del s0; gc.collect()
    factor = {c: (np.abs(x).sum() / np.abs(held[c]).sum() if held[c].any() else 1.0) for c, x in inputs.items()}
    for c, x in inputs.items():  # the model restates a column's dollars for the year by one factor, and changes nothing else
        assert np.allclose(x, held[c] * factor[c], rtol=1e-3, atol=1) and np.array_equal(x != 0, held[c] != 0), f"{c}: the model doesn't read the file's amounts"
    b = lambda x, m: round(float((x * w0)[m].sum() / 1e9), 3); copies = who["dep"] & who["copy"]
    size = {c: dict(copied_dependents_hold_b=b(x, copies), leaves_b=b(x * share[c], copies), given_back_b=b(back[c] * factor[c], copies), leaves_size_b=b(np.abs(x) * share[c], copies), records=int((x * share[c] != 0).sum()), year_factor=round(float(factor[c]), 5)) for c, x in inputs.items()}; print("leaves", json.dumps(size), flush=True)
    print("in the file but not in this model:", [c for c in listed if c not in known], "| outputs not in this model:", [v for v in SUMS if v not in known], flush=True)
    stamp = dict(model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), dataset_sha256=sha.hexdigest(), year=year, reforms=REFORMS,
                 weights="the build's own, not recalibrated", share_of_survey_reporters_equal_to_own_answer_and_social_security_factors=checks, leaves=size, left_as_they_are="tuition, pension contributions, assets, premiums, last year's self-employment, disability benefits, workers' compensation, child support, care expenses, ACS and survey records, and every column in earlier years", aca_take_up_draw_in_file=draw_in_file, script_sha256={f: hashlib.sha256(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), "rb").read()).hexdigest() for f in ("kinds.py", "moves.py")})
    plans, failed = {arm: wanted(arm) for arm in arms}, []

    def one(arm, law):
        new = plans.get(arm, {}); t0 = time.time(); sim, both = sim_for(arm, law, new); w = np.asarray(sim.calculate("person_weight", year).values, float); r = dict(arm=arm, law=law)
        for s in both:
            for c, y in new.items():  # the change must have reached the model and its current-law copy, person by person
                got = np.asarray(s.calculate(c, year)); assert np.array_equal(got, y) if y.dtype == bool else np.allclose(got, y, rtol=1e-5, atol=0.01), f"{c}: the change didn't take"
            if all(c in inputs for c in SOCIAL):  # and what the programs read is the sum of the parts as changed
                assert np.allclose(np.asarray(s.calculate("social_security", year), float), sum(new.get(c, inputs[c]) for c in SOCIAL), rtol=1e-4, atol=0.1), "social_security isn't the sum of its parts"
        r["columns_changed"] = len(new)
        for v in SUMS if law == "current_law" else REFORM_SUMS:
            if v in known: r[v + "_b"] = round(float(sim.calculate(v, year).sum() / 1e9), 3)
        poor = np.asarray(sim.calculate(POOR, year, map_to="person").values, float) > 0; kid = np.asarray(sim.calculate("age", year).values, float) < 18
        r["spm_poverty_pct"], r["child_spm_poverty_pct"] = round(100 * float((poor * w).sum() / w.sum()), 4), round(100 * float((poor * w)[kid].sum() / w[kid].sum()), 4)
        net = sim.calculate("household_net_income", year, map_to="person"); r["gini_net_income"] = round(float(net.gini()), 5)
        if law == "current_law":
            hh = np.asarray(sim.calculate("household_id", year).values); pos = pd.Series(np.arange(len(hh)), index=hh); hw = np.asarray(sim.calculate("household_weight", year).values, float); st = np.asarray(sim.calculate("state_fips", year).values, int)
            t = pd.DataFrame({v: np.asarray(sim.calculate(v, year, map_to="household").values, float) * hw / 1e9 for v in ("household_net_income", "income_tax", "dependent_income_tax", "taxable_income", "state_income_tax", "snap") if v in known}).groupby(st).sum()
            ps = st[pos.reindex(p.person_household_id).to_numpy()]; t["child_spm_poverty_pct"] = 100 * pd.Series(poor * w * kid).groupby(ps).sum() / pd.Series(w * kid).groupby(ps).sum(); t["household_records"] = pd.Series(hw).groupby(st).size()
            states.append(t.assign(arm=arm)); pd.concat(states).rename_axis("state_fips").round(5).to_csv(out + "-states.csv")
        r["seconds"], r["peak_rss"] = round(time.time() - t0), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; return r

    todo = [(arm, law) for law in laws for arm in arms] + ([("published", "current_law")] if draw_in_file and "stored" in arms and "current_law" in laws else [])
    for arm, law in todo:  # current law for every arm first; one failure doesn't lose the rest
        try: r = one(arm, law); runs.append(r)
        except Exception as e: r = dict(arm=arm, law=law, error=f"{type(e).__name__}: {e}"[:400]); failed.append(r)
        print(json.dumps(r), flush=True); gc.collect()
        json.dump(dict(stamp=dict(stamp, run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")), complete=len(runs) == len(todo), runs=runs, failed=failed, planned=todo), open(out + ".json", "w"), indent=1)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]: check(); sys.exit()
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:] or ARMS)
