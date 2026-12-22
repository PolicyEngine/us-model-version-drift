"""Main national results of one model on one data file, as stored or with rental income cut to its calibration target. Totals only.

    python -B two_apps.py BUILD.h5 YEAR ARM LAW OUT.json      needs policyengine-us

Arms: stored (as published), stored_nodraw (Marketplace take-up draw off, the model's own default), rental_all and rental_gains (draw off, and
rental income scaled so its 2024 net is the $95.9bn target: every amount, or gains only). Compare a rental arm with stored_nodraw, because the
model reads an income change as a price change when the draw is on. Laws: current_law, top_rate_39_6, every_rate_plus_1. Weights are the
build's own. A reform run has its own current-law copy of the file, so changes go into both. Not a rebuilt file.
"""
import datetime, json, os, resource, sys, time
import numpy as np
from rental_size import RENTAL, apply, scaled
REFORMS = {"top_rate_39_6": {"gov.irs.income.bracket.rates.7": 0.396},
           "every_rate_plus_1": {f"gov.irs.income.bracket.rates.{i}": x for i, x in enumerate((0.11, 0.13, 0.23, 0.25, 0.33, 0.36, 0.38), 1)}}
TAX = ["income_tax", "dependent_income_tax", "income_tax_before_credits", "income_tax_before_refundable_credits", "income_tax_refundable_credits", "state_income_tax", "self_employment_tax", "net_investment_income_tax", "alternative_minimum_tax", "household_net_income", "household_tax", "household_benefits", "adjusted_gross_income"]
LEVELS = ["snap", "medicaid", "medicaid_cost", "chip", "aca_ptc", "premium_tax_credit", "ssi", "tanf", "eitc", "ctc", "refundable_ctc", "medicare_cost", "social_security", "rental_income", "employment_income"]
COUNTS = ["medicaid_enrolled", "is_medicaid_eligible", "is_chip_eligible", "person_in_poverty", "spm_unit_is_in_spm_poverty", "spm_unit_is_in_deep_spm_poverty"]


def main(path, year, arm, law, out):
    from importlib.metadata import version
    from policyengine_us import Microsimulation
    t0 = time.time(); assert arm in ("stored", "stored_nodraw", "rental_all", "rental_gains")
    def load(**kw):
        try: return Microsimulation(dataset=path, dataset_end_year=year, **kw)
        except TypeError: return Microsimulation(dataset=path, **kw)
    kw = {}
    if law != "current_law":
        from policyengine_core.reforms import Reform
        kw["reform"] = Reform.from_dict({k: {f"{year}-01-01.{year}-12-31": v} for k, v in REFORMS[law].items()}, country_id="us")
    change = {}; o = dict(arm=arm, law=law, year=year)
    if arm.startswith("rental"):
        s = load(); r = np.asarray(s.calculate("rental_income", 2024).values, float); w = np.asarray(s.calculate("person_weight", 2024).values, float); g = arm == "rental_gains"
        k = scaled(r, w, RENTAL, g); o["factor_rental"] = round(k, 4); change["rental_income"] = apply(np.asarray(s.calculate("rental_income", year).values, float), k, g).astype(np.float32); del s
    s = load(**kw); known = s.tax_benefit_system.variables; o["draw_in_model"] = "aca_take_up_draw" in known
    copies = [s] + ([s.baseline] if kw and getattr(s, "baseline", None) is not None else []); o["copies"] = len(copies); assert not (kw and change and len(copies) < 2)
    for c in copies:
        for n, x in change.items(): c.set_input(n, year, x)
        if arm != "stored" and o["draw_in_model"]: c.set_input("aca_take_up_draw", year, np.full(len(c.calculate("tax_unit_id", year)), -1.0, np.float32))
        for n, x in change.items(): assert np.allclose(np.asarray(c.calculate(n, year).values, float), x, rtol=1e-5, atol=0.01), n
    w = np.asarray(s.calculate("person_weight", year).values, float); kid = np.asarray(s.calculate("age", year).values, float) < 18; o["people_m"] = round(float(w.sum() / 1e6), 3)
    for n in TAX + (LEVELS if law == "current_law" else ["snap", "medicaid_cost", "aca_ptc"]):
        if n in known: o[n + "_b"] = round(float(s.calculate(n, year).sum() / 1e9), 3)
    for n in COUNTS if law == "current_law" else []:
        if n in known:
            x = np.asarray(s.calculate(n, year, map_to="person").values, float) > 0; o[n + "_m"], o[n + "_pct"], o[n + "_child_pct"] = round(float((x * w).sum() / 1e6), 3), round(100 * float((x * w).sum() / w.sum()), 3), round(100 * float((x * w)[kid].sum() / w[kid].sum()), 3)
    if law == "current_law" and "aca_ptc" in known:
        p = s.calculate("aca_ptc", year); o["tax_units_with_ptc_m"] = round(float((p > 0).sum() / 1e6), 3)
    o |= dict(model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), seconds=round(time.time() - t0), peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    json.dump(o, open(out, "w"), indent=1); print(json.dumps(o, indent=1))


if __name__ == "__main__": main(sys.argv[1], int(sys.argv[2]), *sys.argv[3:6])
