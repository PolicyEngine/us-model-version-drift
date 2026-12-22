"""How much does the SEP withdrawals fault move three federal repeals (microcosm#2134)? A size, not a correction.

    python -B repeals.py --check                            made-up families: each repeal reaches the model, in the right direction
    python -B repeals.py BUILD.h5 YEAR OUT ARM [law ...]    ARM is stored or later_level; needs sep.py, kinds.py and moves.py beside it

Repeals of the child tax credit, the EITC and itemized deductions, one at a time, then two packages (five, every). Shares: households ranked by adjusted gross income under current
law of the same arm, each counted by its weight; a group's share is its part of the total rise in federal income tax. Older model versions held
dependents' own tax inside income_tax, so both are given: income_tax, and income_tax plus dependent_income_tax.
The cut to the withdrawals is sep.py's: every copied record's amount times one fraction, in every year, weights fixed. No behavior changes.
"""
import datetime, gc, hashlib, json, os, resource, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sep

TOPS = {"top 0.1%": .001, "top 1%": .01, "top 5%": .05, "top 10%": .10, "top 20%": .20, "top 40%": .40}


def laws(year):
    from policyengine_us import CountryTaxBenefitSystem
    keep = [x for x in CountryTaxBenefitSystem().parameters.gov.irs.deductions.deductions_if_itemizing(f"{year}-01-01") if x != "itemized_taxable_income_deductions"]
    one = {"ctc": {"gov.irs.credits.ctc.amount.base[0].amount": 0, "gov.irs.credits.ctc.amount.adult_dependent": 0, "gov.irs.credits.ctc.refundable.individual_max": 0},
            "eitc": {f"gov.irs.credits.eitc.{p}[{n}].amount": 0 for p in ("max", "phase_in_rate") for n in range(4)},
            "itemized": {"gov.irs.deductions.deductions_if_itemizing": keep}}
    status = ("SINGLE", "JOINT", "SEPARATE", "HEAD_OF_HOUSEHOLD", "SURVIVING_SPOUSE"); d = "gov.irs.deductions."
    five = {**one["ctc"], **one["eitc"], **one["itemized"], "gov.irs.credits.cdcc.max": 0, **{f"{d}standard.{k}.{f}": 0 for k in ("amount", "aged_or_blind.amount") for f in status}}
    # The page keeps alimony as the only deduction above the line, by its old name, alimony_expense. alimony_expense_ald is the name in the model's own list; the file has no divorce years, so both count all alimony.
    every = {**five, "gov.irs.ald.deductions": ["alimony_expense_ald"], f"{d}senior_deduction.amount": 0, f"{d}tip_income.cap": 0, f"{d}auto_loan_interest.cap": 0, **{f"{d}overtime_income.cap.{f}": 0 for f in status},
             **{f"{d}itemized.charity.non_itemizers_amount.{f}": 0 for f in status}, f"{d}qbi.max.rate": 0, f"{d}qbi.max.reit_ptp_rate": 0, f"{d}qbi.deduction_floor.in_effect": False,
             "gov.contrib.congress.romney.family_security_act.remove_head_of_household": True}
    return {**one, "five": five, "every": every}  # five: the three above plus the standard deduction and the dependent care credit; every: those and eight more


def reform(changes, year):
    from policyengine_core.reforms import Reform
    return Reform.from_dict({k: {f"{year}-01-01.{year}-12-31": v} for k, v in changes.items()}, country_id="us")


def shares(agi, w, burden):
    total = float((burden * w).sum()); order = np.argsort(agi, kind="stable"); frac = np.cumsum(w[order]) / w.sum(); out = {}
    for name, p in TOPS.items(): i = order[frac > 1 - p]; out[name] = round(100 * float((burden[i] * w[i]).sum()) / total, 2)
    return out


def check(year=2026):
    from policyengine_us import Simulation
    y = str(year); a = {"age": {y: 40}}
    def home(pay, kids, **more): return {"people": {"p": {**a, "employment_income": {y: pay}, **{k: {y: v} for k, v in more.items()}}, **{f"k{i}": {"age": {y: 6}} for i in range(kids)}}, "households": {"h": {"members": ["p"] + [f"k{i}" for i in range(kids)], "state_name": {y: "TX"}}}}
    cases = {"ctc": home(60_000, 2), "eitc": home(20_000, 2), "itemized": home(400_000, 0, charitable_cash_donations=90_000), "five": home(60_000, 2), "every": home(60_000, 2)}
    for name, changes in laws(year).items():
        tax = [float(Simulation(situation=cases[name], **k).calculate("income_tax", year).sum()) for k in ({}, {"reform": reform(changes, year)})]; print(name, "federal income tax before and after repeal:", [round(t) for t in tax], flush=True); assert tax[1] > tax[0] + 500, name
        if name in ("five", "every"): continue  # the packages reach both families
        other = next(c for n, c in cases.items() if n == ("itemized" if name != "itemized" else "ctc")); t = [float(Simulation(situation=other, **k).calculate("income_tax", year).sum()) for k in ({}, {"reform": reform(changes, year)})]; assert abs(t[1] - t[0]) < 1, f"{name} moved a family it shouldn't: {t}"
    r = np.random.default_rng(1); agi, w = np.arange(1000.) , np.ones(1000); assert shares(agi, w, np.ones(1000))["top 1%"] == 1.0 and shares(agi, w, np.where(agi >= 990, 1., 0.))["top 1%"] == 100.0; print("share formula ok")


def main(path, year, out, arm, names):
    from importlib.metadata import version
    import kinds
    assert arm in sep.ARMS and not os.path.exists(out + ".json"); plans = laws(year); names = names or list(plans); assert set(names) <= set(plans)
    p = sep.held(path); amount = p[sep.COLUMN].to_numpy(float); copies = p["copy"].to_numpy(); w0 = p.w.to_numpy(); survey, copied = (amount * w0)[~copies].sum() / 1e9, (amount * w0)[copies].sum() / 1e9
    assert survey < sep.LEVEL_BN < copied, (survey, copied); k = (sep.LEVEL_BN - survey) / copied; sha = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 24), b""): sha.update(b)

    def run(law):
        sim = kinds.load(path, year, **({} if law is None else {"reform": reform(plans[law], year)})); both = [s for s in (sim, getattr(sim, "baseline", None)) if s is not None]; known = sim.tax_benefit_system.variables
        assert (np.asarray(sim.calculate("person_id", year).values) == p.person_id.to_numpy()).all(), "the model's rows are in another order"
        if "aca_take_up_draw" in known:
            n = len(sim.calculate("tax_unit_id", year))
            if (np.asarray(sim.calculate("aca_take_up_draw", year).values) >= 0).any():
                for s in both: s.set_input("aca_take_up_draw", year, np.full(n, -1.0, np.float32))
        if arm == "later_level":
            held = {y: np.asarray(sim.calculate(sep.COLUMN, y).values, float) for y in range(sep.FILE_YEAR, year + 1)}
            for s in both:
                for y, a in held.items(): assert np.array_equal(a != 0, amount != 0), y; s.set_input(sep.COLUMN, y, np.where(copies, a * k, a).astype(np.float32))
            for s in both: assert np.allclose(np.asarray(s.calculate(sep.COLUMN, year), float), np.where(copies, held[year] * k, held[year]), rtol=1e-5, atol=.01), "the change didn't take"
        hh = lambda v: np.asarray(sim.calculate(v, year, map_to="household").values, float)
        r = dict(tax=hh("income_tax"), own=hh("dependent_income_tax"), agi=hh("adjusted_gross_income"), w=np.asarray(sim.calculate("household_weight", year).values, float), id=np.asarray(sim.calculate("household_id", year).values)); del sim, both; gc.collect(); return r

    t0 = time.time(); base = run(None); b = 1e9; w = base["w"]; rows = []
    print("current law, federal income tax", round((base["tax"] * w).sum() / b, 3), "dependents' own", round((base["own"] * w).sum() / b, 3), "AGI", round((base["agi"] * w).sum() / b, 3), flush=True)
    stamp = dict(model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), dataset_sha256=sha.hexdigest(), year=year, arm=arm, column=sep.COLUMN, copies_multiplied_by=k if arm == "later_level" else 1.0, level_bn=sep.LEVEL_BN, label="a size, not a correction", current_law_bn={v: round(float((base[v] * w).sum() / b), 3) for v in ("tax", "own", "agi")}, script_sha256={f: hashlib.sha256(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), "rb").read()).hexdigest() for f in ("repeals.py", "sep.py", "kinds.py")})
    for name in names:
        x = run(name); assert np.array_equal(x["id"], base["id"]) and np.allclose(x["w"], w) and (name == "every" or np.allclose(x["agi"], base["agi"], atol=1)), "the repeal moved ids, weights or gross income"
        d, e = x["tax"] - base["tax"], x["tax"] + x["own"] - base["tax"] - base["own"]
        rows.append(dict(arm=arm, repeal=name, raises_bn=round(float((d * w).sum() / b), 3), raises_with_dependents_bn=round(float((e * w).sum() / b), 3), shares_pct=shares(base["agi"], w, d), shares_with_dependents_pct=shares(base["agi"], w, e), seconds=round(time.time() - t0), peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)); print(json.dumps(rows[-1]), flush=True)
        json.dump(dict(stamp=dict(stamp, run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")), complete=len(rows) == len(names), runs=rows), open(out + ".json", "w"), indent=1)


if __name__ == "__main__":
    if sys.argv[1] == "--check": check()
    else: main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5:])
