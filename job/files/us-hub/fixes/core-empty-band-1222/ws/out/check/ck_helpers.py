"""US and UK helper functions that loop over brackets or read them by position: random scales with closed bands against hair-wide ones."""
import collections, random, sys, warnings
import numpy as np
warnings.simplefilter("ignore"); np.seterr(all="ignore")
from policyengine_core.parameters import ParameterScale
country = sys.argv[1]; rnd = random.Random(11); n = collections.Counter(); shown = collections.Counter()
S, D = "2015-01-01", "2026-01-01"; E = 1e-7
def pair(comp, kind=None, first=0):
    size = rnd.randint(3, 6); marks = [first] + sorted(rnd.sample(range(10, 200, 7), size - 1)); vals = [rnd.choice([0, .05, .1, .2, .25, .4, .45]) for _ in marks]
    def make(moves):
        s = ParameterScale("t", {"brackets": [{"threshold": {S: t}, comp: {S: v}} for t, v in zip(marks, vals)], "metadata": {"type": kind}}, "t.yaml")
        for i, t in moves: s[i].threshold.update(start=D, value=t)
        return s(D)
    i = rnd.randrange(1, size)
    if rnd.random() < .5: closed, hair = [(i, marks[i - 1])], [(i, marks[i - 1] + E)]
    else: closed, hair = [(i - 1, marks[i])], [(i - 1, marks[i] - E)]
    if rnd.random() < .3 and i + 1 < size and closed[0][0] == i: closed.append((i + 1, marks[i - 1])); hair.append((i + 1, marks[i - 1] + 2 * E))
    return make(closed), make(hair), (marks, vals, closed)
x = np.array([-5.3, .37, 3.3, 11.3, 23.9, 47.1, 61.7, 88.8, 120.9, 171.3, 203.3, 500.1]); y = x[::-1].copy()
def check(name, f, a, b, what):
    out = []
    for s in (a, b):
        try: out.append(np.asarray(f(s), float))
        except Exception as e: out.append(f"{type(e).__name__}: {e}")
    same = all(isinstance(o, np.ndarray) for o in out) and np.allclose(*out, atol=1e-4, equal_nan=True) or (isinstance(out[0], str) and out[0] == out[1])
    n[name, "same" if same else "DIFFER"] += 1
    if not same and shown[name] < 2: shown[name] += 1; print("  ", name, what, out)
if country == "us":
    from policyengine_us.model_api import allocate_joint_amount_to_minimize_combined_tax as allocate
    from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import marginal_tax
    from policyengine_us.variables.gov.states.tx.twc.ccs.copay.tx_ccs_board_copay import board_scale_amount
    from policyengine_us.variables.gov.states.ny.tax.income.ny_supplemental_tax import get_last_finite_threshold
    from policyengine_us.variables.gov.states.ny.tax.income.supplemental.ny_supplemental_tax_high_agi import get_top_rate
    from policyengine_us.variables.gov.states.ny.tax.income.supplemental import ny_supplemental_tax_phase_in_fraction as phase
    for _ in range(4000):
        a, b, what = pair("rate")
        def joint(s):
            head = np.asarray(allocate(s, x, y, 60.0), float); return s.calc(np.maximum(x - head, 0)) + s.calc(np.maximum(y - 60 + head, 0))
        check("allocate_joint_amount: tax", joint, a, b, what); check("ny last threshold", get_last_finite_threshold, a, b, what); check("ny top rate", get_top_rate, a, b, what)
        check("ny previous threshold", lambda s: phase.get_previous_threshold(x, s.thresholds), a, b, what)
        a, b, what = pair("amount", "single_amount"); check("ar marginal_tax", lambda s: marginal_tax(s, x), a, b, what); check("tx board_scale_amount", lambda s: board_scale_amount(s, x, lambda t: t), a, b, what)
        check("np.interp", lambda s: np.interp(x, s.thresholds, s.amounts), a, b, what)
        check("searchsorted right", lambda s: np.asarray(s.amounts)[np.clip(np.searchsorted(s.thresholds, x, side="right") - 1, 0, None)], a, b, what)
        check("at or below a band's top", lambda s: np.select([x <= t for t in s.thresholds[1:]], s.amounts[:-1], default=s.amounts[-1]), a, b, what)
else:
    from policyengine_uk.utils.income_tax import calc_income_tax_with_gift_aid as gift_aid
    from policyengine_uk.utils.income_tax_allocation import _schedule, _tax
    import importlib
    top_slice = importlib.import_module("policyengine_uk.variables.gov.hmrc.pensions.private_pension_contributions_tax")._top_slice_charge
    for _ in range(4000):
        a, b, what = pair("rate"); gift = rnd.choice([0, 3.7, 41.3]); first = rnd.choice([1, 2])
        check("gift aid", lambda s: gift_aid(s, x, gift, first, len(s.thresholds)), a, b, what); check("gift aid, three limits", lambda s: gift_aid(s, x, gift), a, b, what)
        check("allocation schedule", lambda s: _tax(x, _schedule(s, gift, first, len(s.thresholds))), a, b, what)
        check("pension charge", lambda s: top_slice(np.maximum(x, 0), np.maximum(x, 0) + 37.3, s.thresholds, s.rates, gift), a, b, what)
for k, v in sorted(n.items()): print(country, *k, v)
