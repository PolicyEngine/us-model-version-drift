"""Which kinds of result does moving tax-return income off dependents change (microcosm#2105)?

    python -B kinds.py BUILD.h5 YEAR OUT_PREFIX [arm ...]     needs policyengine-us, and routes.py and tax_effect.py beside it
    python -B kinds.py --check                                 are the outputs and reform parameters in this model?

Arms are tax_effect.py's: stored, first_row, filers_all, filers_all_wide. Each runs current law and three simple reforms, chosen because they
touch parents' tax, credits and high incomes. A reform's cost is the change in household net income, both years' weights the
same. Writes OUT_PREFIX.json (national, stamped) and OUT_PREFIX-states.csv (current law, by state).
Social Security stays where it is, as in by_state.py. If the file carries aca_take_up_draw, every arm turns it off (-1, the
model's own default), because the model reads an income change as a price change; an extra run, published, leaves it on.
Read not_moved first: copies whose survey record isn't in the file move only in filers_all_wide, and only the kinds of income it lists, so a small effect in the other arms can mean a small move. National files have few records behind a state: use the state table for direction and rough size only.
What this is not: a rebuilt file. The prediction, the level pin and calibration aren't rerun.
"""
import datetime, gc, hashlib, json, os, resource, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from routes import FLOORED, SIGNED
from tax_effect import ARMS, COLUMNS, KEYS, moved, places, survey_of, widened

SUMS = ["household_net_income", "household_market_income", "household_benefits", "household_tax_before_refundable_credits", "household_refundable_tax_credits",
        "income_tax", "dependent_income_tax", "adjusted_gross_income", "taxable_income", "state_income_tax", "eitc", "ctc", "refundable_ctc", "snap", "ssi", "medicaid_cost", "qualified_business_income_deduction"]
POOR = "spm_unit_is_in_spm_poverty"
REFORMS = {"ctc_fully_refundable": {"gov.irs.credits.ctc.refundable.fully_refundable": True}, "top_rate_39_6": {"gov.irs.income.bracket.rates.7": 0.396}, "bottom_rate_plus_1": {"gov.irs.income.bracket.rates.1": 0.11}}


def reform(name, year):
    from policyengine_core.reforms import Reform
    return Reform.from_dict({k: {f"{year}-01-01.{year}-12-31": v} for k, v in REFORMS[name].items()}, country_id="us")


def check():
    from policyengine_us import CountryTaxBenefitSystem
    s = CountryTaxBenefitSystem(); print("missing outputs:", [v for v in SUMS + [POOR, "is_child", "aca_take_up_draw"] if v not in s.variables])
    for r in REFORMS.values():
        for path in r:
            node = s.parameters
            for part in path.split("."): node = node.children[part] if hasattr(node, "children") else node[int(part)]
            print(path, node("2026-01-01"))


def main(path, year, out, arms):
    from importlib.metadata import version
    from policyengine_us import Microsimulation
    with pd.HDFStore(path, "r") as s:
        have = list(s.select("person", start=0, stop=1).columns); n = s.get_storer("person").nrows
        listed = [c for c in COLUMNS if c in have and not c.startswith("social_security_")]; draw_in_file = "aca_take_up_draw" in s.select("tax_unit", start=0, stop=1).columns
        p = pd.concat([s.select("person", columns=KEYS, start=a, stop=min(a + 100_000, n)) for a in range(0, n, 100_000)]); h = s.select("household", columns=["household_id", "household_source_id"]).set_index("household_id")
    p = p.reset_index(drop=True); at = places(p, p.person_household_id.map(h.household_source_id)); sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""): sha.update(b)
    inputs, runs, states = None, [], []
    def sim_for(arm, law):
        sim = Microsimulation(dataset=path, **({} if law == "current_law" else {"reform": reform(law, year)}))
        if draw_in_file and arm != "published" and "aca_take_up_draw" in known: sim.set_input("aca_take_up_draw", year, np.full(len(sim.calculate("tax_unit_id", year)), -1.0, np.float32))
        if arm not in ("stored", "published"):
            for c, x in inputs.items():
                y = moved(x, at, arm, c in SIGNED, survey_of(c, inputs), c in wide)
                if not np.array_equal(x, y): sim.set_input(c, year, y.astype(np.float32))
        return sim
    s0 = Microsimulation(dataset=path); known = s0.tax_benefit_system.variables; assert (np.asarray(s0.calculate("person_id", year).values) == p.person_id.to_numpy()).all(), "the model's rows are in another order"
    inputs = {c: np.asarray(s0.calculate(c, year).values, float) for c in listed if c in known}; w0 = np.asarray(s0.calculate("person_weight", year).values, float); del s0; gc.collect()
    wide = widened(inputs, at, w0); print("kinds that also move on unmatched copies in filers_all_wide:", wide, flush=True)
    copy = at["clone"] > 0; hold = lambda m: round(float(sum((x * w0)[m].sum() for x in inputs.values()) / 1e9), 3)
    not_moved = dict(copied_people=int(copy.sum()), copied_people_that_can_move=int(at["use"].sum()), share_by_weight=round(float(w0[at["use"]].sum() / w0[copy].sum()), 4),
                     dependents_on_copies_hold_b=hold(copy & at["dep"]), of_which_cannot_move_b=hold(copy & at["dep"] & ~at["use"]), kinds_moved_on_unmatched_copies_in_filers_all_wide=wide); print("not_moved", json.dumps(not_moved), flush=True)
    print("in the file but not in this model:", [c for c in listed if c not in known], "| outputs not in this model:", [v for v in SUMS if v not in known], flush=True)
    stamp = dict(model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), dataset_sha256=sha.hexdigest(), year=year, reforms=REFORMS,
                 weights="the build's own, not recalibrated", not_moved=not_moved, social_security="not moved", aca_take_up_draw_in_file=draw_in_file, script_sha256=hashlib.sha256(open(__file__, "rb").read()).hexdigest())
    for arm in ([*arms, "published"] if draw_in_file and "stored" in arms else arms):
        for law in ("current_law",) if arm == "published" else ("current_law", *REFORMS):
            t0 = time.time(); sim = sim_for(arm, law); w = np.asarray(sim.calculate("person_weight", year).values, float); r = dict(arm=arm, law=law)
            if law == "current_law":  # the move must have reached the model
                for c, x in inputs.items():
                    want = (moved(x, at, "stored" if arm == "published" else arm, c in SIGNED, survey_of(c, inputs), c in wide) * w).sum(); assert np.isclose((np.asarray(sim.calculate(c, year).values, float) * w).sum(), want, rtol=1e-4, atol=1e6), f"{c}: the move didn't take"
            for v in SUMS if law == "current_law" else ["household_net_income", "income_tax"]:
                if v in known: r[v + "_b"] = round(float(sim.calculate(v, year).sum() / 1e9), 3)
            poor = np.asarray(sim.calculate(POOR, year, map_to="person").values, float) > 0; kid = np.asarray(sim.calculate("age", year).values, float) < 18
            r["spm_poverty_pct"], r["child_spm_poverty_pct"] = round(100 * float((poor * w).sum() / w.sum()), 4), round(100 * float((poor * w)[kid].sum() / w[kid].sum()), 4)
            net = sim.calculate("household_net_income", year, map_to="person"); r["gini_net_income"] = round(float(net.gini()), 5)
            if law == "current_law":
                hh = np.asarray(sim.calculate("household_id", year).values); pos = pd.Series(np.arange(len(hh)), index=hh); hw = np.asarray(sim.calculate("household_weight", year).values, float); st = np.asarray(sim.calculate("state_fips", year).values, int)
                t = pd.DataFrame({v: np.asarray(sim.calculate(v, year, map_to="household").values, float) * hw / 1e9 for v in ("household_net_income", "income_tax", "dependent_income_tax", "taxable_income", "state_income_tax", "snap") if v in known}).groupby(st).sum()
                ps = st[pos.reindex(p.person_household_id).to_numpy()]; t["child_spm_poverty_pct"] = 100 * pd.Series((poor * w * kid)).groupby(ps).sum() / pd.Series(w * kid).groupby(ps).sum(); t["households"] = pd.Series(hw).groupby(st).size()
                states.append(t.assign(arm=arm)); pd.concat(states).rename_axis("state_fips").round(5).to_csv(out + "-states.csv")
            r["seconds"], r["peak_rss"] = round(time.time() - t0), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss; runs.append(r); print(json.dumps(r), flush=True); del sim; gc.collect()
            json.dump(dict(stamp=dict(stamp, run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")), runs=runs), open(out + ".json", "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]: check(); sys.exit()
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4:] or ARMS)
