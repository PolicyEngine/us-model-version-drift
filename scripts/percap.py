"""The 2024-to-2025 poverty change on policyengine-us 2.2.1 with only policyengine-us#9526 applied. A size, not a corrected result.

    python -B percap.py BUILD.h5 YEAR OUT_PREFIX plain|percap stored|later_level [held]     beside sep.py, kinds.py and moves.py

2.2.1 grows most dollar inputs, the main incomes included, by a national total and the weights by population, so weighted totals count population growth twice after 2024.
9526-on-2.2.1.patch is that pull request's change to the package, and nothing else. This script changes no number itself: it checks
which package it is on, runs sep.py for one arm under current law, and stamps the result. It stops unless:
  - the package is the one named (plain: no patch; percap: patched), in the uprating the model uses and in the wages it reads: their
    weighted total must grow with the national total (percap), or with that times population growth (plain);
  - with "held", the held thresholds were used.
"held" keeps 2025 SPM thresholds at 2024 values plus 2.6%, by tenure, as run_decomp.py does for the published split (spm-threshold-paper,
analysis/prediction-grade-2025). Its constants are copied from there.
"""
import hashlib, json, os, sys
import numpy as np

T25 = {"OWNER_WITH_MORTGAGE": 41322.707394, "OWNER_WITHOUT_MORTGAGE": 34325.99772, "RENTER": 41700.555713}
T24 = {"OWNER_WITH_MORTGAGE": 39230.994457, "OWNER_WITHOUT_MORTGAGE": 32878.594848, "RENTER": 39219.893902}
FACTORS = {k: T24[k] * (32649 / 31812) / T25[k] for k in T25}
WAGES, WAGE_TOTAL, POPULATION = "employment_income_before_lsr", "calibration.gov.irs.soi.employment_income", "calibration.gov.census.populations.total"
THRESHOLD, FILE_YEAR = "spm_unit_spm_threshold", 2024
LOOK = ("social_security_retirement", "taxable_sep_distributions", "spm_unit_pre_subsidy_childcare_expenses")


def value(parameters, path, year):
    for part in path.split("."): parameters = getattr(parameters, part)
    return float(parameters(f"{year}-01-01"))


def hold_thresholds(sim, first, calls):
    """Swap the threshold formula in this simulation's own rules, before anything reads it. `first` keeps the original."""
    from policyengine_core.model_api import YEAR, Variable
    rules = sim.tax_benefit_system
    if THRESHOLD not in first: first[THRESHOLD] = type(rules.variables[THRESHOLD])
    base = first[THRESHOLD]; original, of = base.formula, base.entity

    class spm_unit_spm_threshold(Variable):
        value_type = float; entity = of; definition_period = YEAR; label = "SPM threshold, 2024 values plus CPI-U"; unit = "currency-USD"

        def formula(unit, period, parameters):
            amount = np.asarray(original(unit, period, parameters), dtype=np.float64); tenure = np.asarray(unit("spm_unit_tenure_type", period).decode_to_str())
            f = np.select([tenure == k for k in FACTORS], list(FACTORS.values()), default=np.nan); assert not np.isnan(f).any(), "unknown tenure"
            calls.append((period.start.year, float(f.min()), float(f.max()))); return amount * f

    rules.update_variable(spm_unit_spm_threshold)


def main(path, year, out, package, arm, held):
    assert package in ("plain", "percap") and arm in ("stored", "later_level"), (package, arm); assert not held or year == 2025, "thresholds are held for 2025 only"
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import kinds, sep
    load, first, calls, checks = kinds.load, {}, [], []

    def checked_load(path, year, **kw):
        sim = load(path, year, **kw); rules = sim.tax_benefit_system; uprating = rules.variables[WAGES].uprating
        assert uprating == WAGE_TOTAL + ("_per_capita" if package == "percap" else ""), f"{package}: wages uprate by {uprating}"
        held_already = sim.get_holder(THRESHOLD).get_known_periods(); assert not held_already, f"thresholds are set already: {held_already}"
        if year > FILE_YEAR:
            grew = float(sim.calculate(WAGES, year).sum()) / float(sim.calculate(WAGES, FILE_YEAR).sum())
            total, people = (value(rules.parameters, p, year) / value(rules.parameters, p, FILE_YEAR) for p in (WAGE_TOTAL, POPULATION)); want = total * (1 if package == "percap" else people)
            checks.append(dict(wages_grew=grew, national_total_grew=total, population_grew=people)); print("growth since 2024:", checks[-1], flush=True); assert abs(grew / want - 1) < 5e-4, f"{package}: wages grew {grew}, not {want}"
            for name in LOOK:  # printed for the reader, never a reason to stop
                try: print("  ", name, "grew", round(float(sim.calculate(name, year).sum()) / float(sim.calculate(name, FILE_YEAR).sum()), 5), "by", rules.variables[name].uprating, flush=True)
                except Exception as e: print("  ", name, "not read:", type(e).__name__, flush=True)
        if held: hold_thresholds(sim, first, calls)
        return sim

    kinds.load = checked_load; code = 0
    try: sep.main(path, year, out, [arm, "current_law"])
    except SystemExit as e: code = e.code or 0
    assert code == 0, f"sep.py stopped with {code}"
    if held: assert [c for c in calls if c[0] == year], "the held thresholds were never used"
    j = json.load(open(out + ".json")); assert j["complete"] and len(j["runs"]) == 1 and j["runs"][0]["arm"] == arm
    j["stamp"].update(package=package, patch="policyengine-us#9526 on 2.2.1, 9526-on-2.2.1.patch" if package == "percap" else None, thresholds="2024 values plus CPI-U" if held else "the model's own", growth_checks=checks, threshold_calls=calls,
                      extra_sha256={f: hashlib.sha256(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f), "rb").read()).hexdigest() for f in ("percap.py", "9526-on-2.2.1.patch")})
    json.dump(j, open(out + ".json", "w"), indent=1); print("done", package, year, arm, "held" if held else "", flush=True)


if __name__ == "__main__":
    a = sys.argv[1:]; assert len(a) in (5, 6) and a[5:] in ([], ["held"]), __doc__
    main(a[0], int(a[1]), a[2], a[3], a[4], a[5:] == ["held"])
