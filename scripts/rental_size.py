"""How much federal tax rests on rental and business income above the IRS totals (microcosm#1228, fixed on main by microcosm#1230)?

    python -B rental_size.py BUILD.h5 YEAR ARM OUT.json      needs policyengine-us. Totals only; one arm for each process
    python -B rental_size.py --selftest

Arms, all current law at the build's own weights:
  stored        the file as it is
  rental_all    every rental amount, gains and losses alike, scaled so the 2024 net equals the calibration target
  rental_gains  only the gains scaled, to the same net
  business_all  both self-employment columns (ordinary and specified service) scaled so their 2024 sum equals the Schedule C target
  both          rental_all and business_all
Scale factors come from the file's own 2024 weighted totals over everybody, so the same factor applies in YEAR.
A 39.6% top rate raises 2.6% of `above` from filers: checked against full reform runs on two builds to within $0.01bn.
What this is not: a rebuilt file. Calibration would also move weights and every other income, so these are sizes, not corrected results.
"""
import datetime, json, os, sys
import numpy as np
RENTAL, BUSINESS = 95.9, 472.3  # $bn, 2024 national targets in the build's own calibration report
SE = ["self_employment_income_before_lsr", "sstb_self_employment_income_before_lsr"]
ARMS = ("stored", "rental_all", "rental_gains", "business_all", "both")
BANDS = [-np.inf, 2e5, 5e5, 1e6, 5e6, np.inf]; NAMES = ["under 200k", "200-500k", "500k-1m", "1-5m", "over 5m"]


def scaled(x, w, target_b, gains_only=False):
    """x with its weighted net brought to target_b; also the factor. Gains only: losses stay."""
    gain, loss = (np.maximum(x, 0) * w).sum() / 1e9, (np.minimum(x, 0) * w).sum() / 1e9
    k = (target_b - loss) / gain if gains_only else target_b / (gain + loss)
    assert 0 < k < 1.5, k
    return k


def apply(x, k, gains_only=False): return np.where(x > 0, x * k, x) if gains_only else x * k


def main(path, year, arm, out):
    from importlib.metadata import version
    from policyengine_us import Microsimulation
    def load():
        try: return Microsimulation(dataset=path, dataset_end_year=year)
        except TypeError: return Microsimulation(dataset=path)
    assert arm in ARMS; s = load(); val = lambda n, y=year, **k: np.asarray(s.calculate(n, y, **k).values, float)
    w24 = val("person_weight", 2024); tot = lambda x, w: round(float((x * w).sum() / 1e9), 3)
    r24 = val("rental_income", 2024); b24 = [val(c, 2024) for c in SE]
    facts = dict(rental_2024_net=tot(r24, w24), rental_2024_gains=tot(np.maximum(r24, 0), w24), rental_2024_losses=tot(np.minimum(r24, 0), w24), business_2024=[tot(b, w24) for b in b24],
                 people_with_rental_gain_m=round(float(w24[r24 > 0].sum() / 1e6), 3), people_with_rental_loss_m=round(float(w24[r24 < 0].sum() / 1e6), 3))
    kr = scaled(r24, w24, RENTAL, arm == "rental_gains"); kb = BUSINESS / sum(tot(b, w24) for b in b24)
    r, b = val("rental_income"), [val(c) for c in SE]; new = {}
    if arm in ("rental_all", "rental_gains", "both"): new["rental_income"] = apply(r, kr, arm == "rental_gains")
    if arm in ("business_all", "both"): new |= {c: x * kb for c, x in zip(SE, b)}
    del s; s = load(); w = val("person_weight")
    for c, x in new.items(): s.set_input(c, year, x.astype(np.float32)); assert np.allclose(val(c), x, rtol=1e-5, atol=0.01), c
    tw = val("tax_unit_weight"); known = s.tax_benefit_system.variables; o = dict(facts, factor_rental=round(kr, 4), factor_business=round(kb, 4))
    o["rental_net"], o["business_net"] = tot(val("rental_income"), w), [tot(val(c), w) for c in SE]
    for n in ("income_tax", "dependent_income_tax", "self_employment_tax", "net_investment_income_tax", "state_income_tax", "adjusted_gross_income"):
        if n in known: o[n] = round(float(s.calculate(n, year).sum() / 1e9), 3)
    status = s.calculate("filing_status", year).values.astype(str); br = s.tax_benefit_system.parameters(f"{year}-01-01").gov.irs.income.bracket.thresholds["6"]
    line = np.array([float(br[k]) for k in np.unique(status)])[np.unique(status, return_inverse=True)[1]]
    ti = val("taxable_income_plus_section_911_exclusion" if "taxable_income_plus_section_911_exclusion" in known else "taxable_income")
    above = np.maximum(0, np.maximum(0, ti - val("capital_gains_excluded_from_taxable_income")) - line); o["above"] = tot(above, tw); o["top_rate_39_6_from_filers"] = round(0.026 * o["above"], 3)
    agi = val("adjusted_gross_income"); own = ~s.calculate("is_tax_unit_dependent", year).values.astype(bool)
    ids = val("tax_unit_id"); order = np.argsort(ids); at = order[np.searchsorted(ids[order], val("person_tax_unit_id"))]; f = val("rental_income") * own * w
    band = np.digitize(agi, BANDS[1:-1]); o["rental_by_agi"] = {n: round(float(f[band[at] == i].sum() / 1e9), 3) for i, n in enumerate(NAMES)}
    o["tax_by_agi"] = {n: round(float((val("income_tax") * tw)[band == i].sum() / 1e9), 3) for i, n in enumerate(NAMES)}
    c = np.sort(f / 1e9)[::-1]; o["largest_rental_records_b"] = [round(float(c[:k].sum()), 2) for k in (1, 10, 100)]
    o |= dict(arm=arm, year=year, model=f"policyengine-us {version('policyengine-us')}, policyengine-core {version('policyengine-core')}", dataset=os.path.basename(os.path.dirname(os.path.abspath(path))), run_date=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
    json.dump(o, open(out, "w"), indent=1); print(json.dumps(o, indent=1))


def selftest():
    x, w = np.array([100e9, -40e9, 0]), np.array([2.0, 1, 1])
    k = scaled(x, w, 80); assert np.isclose((x * k * w).sum(), 80e9); g = scaled(x, w, 80, True); y = apply(x, g, True); assert np.isclose((y * w).sum(), 80e9) and y[1] == x[1]; print("selftest ok")


if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4])
