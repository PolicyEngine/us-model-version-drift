"""How much would taxes aimed at incomes above $5 million raise on one data file? Totals only.

    python -B above5m.py BUILD.h5 YEAR ARM MODE OUT.json      needs policyengine-us
    python -B above5m.py --selftest

MODE levels     current law. Adjusted gross income above each line, and what three surtaxes on it would raise:
                  house_2021   5% above $10m and 8% above $25m, half those lines for separate filers (House-passed H.R. 5376, November 2021;
                               its base also subtracts investment interest, which this leaves in)
                  watca        5%, 10% and 12% above $1m, $2m and $5m, or 1.5 times those lines on a joint return (Working Americans' Tax Cut Act)
                  ten_above_5m 10% above $5m, a round test case
MODE house_2021 full model run of the 5% and 8% surtax at the same lines for every filer; `levels` reports the same sum as house_2021_one_line
MODE gains_28   full model run of a 28% rate on long-term gains and qualified dividends where taxable income passes $5m
ARM stored as published; rental_all scales rental income so its 2024 net is the $95.9bn calibration target. Not a rebuilt file.
No behavior change. Dependents' own returns are counted apart.
"""
import datetime, json, os, sys, time
import numpy as np
LINES = (1e6, 2e6, 5e6, 1e7, 2.5e7)


def ladder(x, *steps):
    """Tax on x from marginal rates: steps are (line, rate above it)."""
    x = np.asarray(x, float); tax = np.zeros_like(x); last = 0.0
    for line, rate in steps: tax = tax + (rate - last) * np.maximum(0, x - line); last = rate
    return tax


def surtaxes(agi, status):
    joint, survivor, separate = status == "JOINT", status == "SURVIVING_SPOUSE", status == "SEPARATE"
    half, wide = np.where(separate, 0.5, 1.0), np.where(joint | survivor, 1.5, 1.0)
    one = ladder(agi, (1e7, .05), (2.5e7, .08))
    return dict(house_2021=half * ladder(agi / half, (1e7, .05), (2.5e7, .08)), house_2021_one_line=one,
                watca=wide * ladder(agi / wide, (1e6, .05), (2e6, .10), (5e6, .12)), ten_above_5m=ladder(agi, (5e6, .10)))


def selftest():
    a, s = np.array([3e7, 3e7, 6e6, 6e6, 9e5, -5e6]), np.array(["SINGLE", "SEPARATE", "JOINT", "SINGLE", "SINGLE", "JOINT"]); t = surtaxes(a, s)
    assert np.allclose(t["house_2021_one_line"], [15e6 * .05 + 5e6 * .08] * 2 + [0] * 4)
    assert np.allclose(t["house_2021"], [15e6 * .05 + 5e6 * .08, 7.5e6 * .05 + 17.5e6 * .08, 0, 0, 0, 0])
    assert np.allclose(t["watca"][2:], [1.5e6 * .05 + 3e6 * .10, 1e6 * .05 + 3e6 * .10 + 1e6 * .12, 0, 0]); assert np.allclose(t["ten_above_5m"], [2.5e6, 2.5e6, 1e5, 1e5, 0, 0]); print("selftest passed")


def main(path, year, arm, mode, out):
    from importlib.metadata import version
    from policyengine_us import CountryTaxBenefitSystem, Microsimulation
    t0 = time.time(); assert arm in ("stored", "rental_all") and mode in ("levels", "house_2021", "gains_28") and (arm == "stored" or mode == "levels")
    def load(**kw):
        try: return Microsimulation(dataset=path, dataset_end_year=year, **kw)
        except TypeError: return Microsimulation(dataset=path, **kw)
    o, kw, change = dict(arm=arm, mode=mode, year=year), {}, {}; when = f"{year}-01-01.{year + 5}-12-31"
    if mode != "levels":
        from policyengine_core.reforms import Reform
        if mode == "house_2021":
            c = "gov.contrib.crfb.surtax."; d = {c + "in_effect": True}
            for who in ("joint", "single"):
                for i, (line, rate) in enumerate(((1e7, .05), (2.5e7, .08)), 1): d |= {f"{c}rate.{who}[{i}].threshold": line, f"{c}rate.{who}[{i}].rate": rate}
        else:
            now = CountryTaxBenefitSystem().parameters(f"{year}-01-01").gov.irs.capital_gains; c = "gov.contrib.harris.capital_gains."; d = {c + "in_effect": True}
            print("rates now", [float(now.rates[str(i)]) for i in (1, 2, 3)])
            for i in (1, 2, 3): d[f"{c}rates.{i}"] = float(now.rates[str(i)])
            for f in ("JOINT", "SINGLE", "SEPARATE", "HEAD_OF_HOUSEHOLD", "SURVIVING_SPOUSE"): d |= {f"{c}thresholds.{i}.{f}": float(now.thresholds[str(i)][f]) for i in (1, 2)} | {f"{c}thresholds.3.{f}": 5e6}
        print(json.dumps(d)); kw["reform"] = Reform.from_dict({k: {when: v} for k, v in d.items()}, country_id="us")
    if arm == "rental_all":
        from rental_size import RENTAL, apply, scaled
        s = load(); r, w = (np.asarray(s.calculate(n, 2024).values, float) for n in ("rental_income", "person_weight")); k = scaled(r, w, RENTAL); o["factor_rental"] = round(k, 4)
        change["rental_income"] = apply(np.asarray(s.calculate("rental_income", year).values, float), k).astype(np.float32); del s
    s = load(**kw); known = s.tax_benefit_system.variables
    for n, x in change.items(): s.set_input(n, year, x)
    if mode == "house_2021": assert "agi_surtax" in known; o["agi_surtax_b"] = round(float(s.calculate("agi_surtax", year).sum() / 1e9), 5)
    for n in ("income_tax", "dependent_income_tax", "state_income_tax", "capital_gains_tax", "adjusted_gross_income", "household_net_income"):
        if n in known: o[n + "_b"] = round(float(s.calculate(n, year).sum() / 1e9), 5)
    if mode == "levels":
        v = lambda n: np.asarray(s.calculate(n, year).values); agi, w, status = v("adjusted_gross_income").astype(float), v("tax_unit_weight").astype(float), v("filing_status").astype(str)
        def table(x, w):
            rows = {}
            for line in LINES:
                m = x > line; over = (x[m] - line) * w[m]
                rows[f"over_{line / 1e6:g}m"] = dict(returns_thousand=round(float(w[m].sum() / 1e3), 2), records=int(m.sum()), income_b=round(float((x[m] * w[m]).sum() / 1e9), 2), income_above_the_line_b=round(float(over.sum() / 1e9), 2),
                                                     largest_record_pct=round(100 * float(over.max() / over.sum())) if m.sum() >= 30 else None)
            return rows
        o["filers"] = table(agi, w); o["surtax_b"] = {n: round(float((t * w).sum() / 1e9), 3) for n, t in surtaxes(agi, status).items()}
        if "dependent_adjusted_gross_income" in known: x = v("dependent_adjusted_gross_income").astype(float); o["dependents"] = {k: {a: r[a] for a in ("records", "income_above_the_line_b")} for k, r in table(x, v("person_weight").astype(float)).items()}
        if "capital_gains_excluded_from_taxable_income" in known: ti = v("taxable_income").astype(float); gain = v("capital_gains_excluded_from_taxable_income").astype(float); o["gains_over_5m_b"] = round(float((np.minimum(gain, np.maximum(0, ti - 5e6)) * w).sum() / 1e9), 3)
    o |= dict(model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), seconds=round(time.time() - t0))
    json.dump(o, open(out, "w"), indent=1); print(json.dumps(o, indent=1))


if __name__ == "__main__": selftest() if sys.argv[1:] == ["--selftest"] else main(sys.argv[1], int(sys.argv[2]), *sys.argv[3:6])
