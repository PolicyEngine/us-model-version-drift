"""Close each band of the UK scales inside whole simulations and compare every result with a hair-wide band."""
import itertools, math, multiprocessing as mp, sys, time, warnings
import numpy as np
warnings.simplefilter("ignore"); np.seterr(all="ignore")
from policyengine_core.parameters import ParameterScale
import policyengine_core, policyengine_uk
from policyengine_uk import CountryTaxBenefitSystem, Simulation
Y = 2026; D = "2015-01-01"; day = "2026-06-01"
people, benunits, households = {}, {}, {}
def add(region, adults, kids=0, **house):
    n = len(households); names = []
    for j, a in enumerate(adults): people[f"p{n}_{j}"] = {"age": {Y: a.pop("age", 41)}, **{k: {Y: v} for k, v in a.items()}}; names.append(f"p{n}_{j}")
    for j in range(kids): people[f"p{n}_k{j}"] = {"age": {Y: 6 + j}}; names.append(f"p{n}_k{j}")
    benunits[f"b{n}"] = {"members": names, "is_married": {Y: len(adults) == 2}}; households[f"h{n}"] = {"members": names, "region": {Y: region}, **{k: {Y: v} for k, v in house.items()}}
for region in ("LONDON", "SCOTLAND", "WALES"):
    for pay in (0, 9_111, 13_111, 21_111, 41_111, 51_511, 66_611, 101_111, 131_111, 251_111): add(region, [dict(employment_income=pay)])
    for savings, pay in itertools.product((3_111, 23_111, 63_111, 143_111), (0, 14_111, 31_111, 61_111)): add(region, [dict(employment_income=pay, savings_interest_income=savings)])
    for dividends, pay in itertools.product((1_211, 23_111, 63_111, 143_111), (0, 14_111, 31_111, 61_111)): add(region, [dict(employment_income=pay, dividend_income=dividends)])
    for gains, pay in itertools.product((5_111, 33_111, 153_111), (0, 14_111, 31_111, 61_111)): add(region, [dict(employment_income=pay, capital_gains=gains)])
    for profit in (6_111, 13_111, 33_111, 63_111, 133_111): add(region, [dict(self_employment_income=profit)])
    for pension in (9_111, 23_111, 63_111): add(region, [dict(age=70, state_pension=9_111, private_pension_income=pension)])
    for gift in (511, 5_111): add(region, [dict(employment_income=54_111, gift_aid_grossed_up=gift)])
    for a, b in ((31_111, 0), (41_111, 5_111), (63_111, 11_111)): add(region, [dict(employment_income=a), dict(employment_income=b)], kids=2)
    for price in (133_111, 261_111, 333_111, 611_111, 1_111_111, 2_111_111): add(region, [dict(employment_income=41_111)], main_residential_property_purchased=price); add(region, [dict(employment_income=41_111)], additional_residential_property_purchased=price)
    for rent in (133_111, 2_111_111): add(region, [dict(employment_income=41_111)], cumulative_residential_rent=rent)
SITUATION = {"people": people, "benunits": benunits, "households": households}
known = set(CountryTaxBenefitSystem().variables); dropped = set()
for group in SITUATION.values():
    for unit in group.values():
        for k in [k for k in unit if k not in known and k != "members"]: del unit[k]; dropped.add(k)
WANTED = """income_tax earned_income_tax savings_income_tax dividend_income_tax capital_gains_tax national_insurance ni_employee ni_employer ni_self_employed savings_allowance marriage_allowance personal_allowance
stamp_duty_land_tax land_and_buildings_transaction_tax land_transaction_tax expected_sdlt expected_lbtt expected_ltt child_benefit child_benefit_HITC CB_HITC universal_credit pension_credit
adjusted_net_income higher_rate_earned_income basic_rate_earned_income add_rate_earned_income basic_rate_savings_income higher_rate_savings_income add_rate_savings_income council_tax_benefit household_tax household_benefits household_net_income""".split()
VARS = [v for v in WANTED if v in known]
SIM = Simulation(situation=SITUATION); SYSTEM = SIM.tax_benefit_system
SCALES = {s.name: s for s in SYSTEM.parameters.get_descendants() if isinstance(s, ParameterScale) and type(s) is ParameterScale}
def work(task):
    name, moves = task
    for i, t in moves: SCALES[name][i].threshold.update(start=D, value=t)
    SYSTEM._parameters_at_instant_cache = {}
    try: return {v: np.asarray(SIM.calculate(v, Y), float) for v in VARS}
    except Exception as e: return f"{type(e).__name__}: {str(e)[:200]}"
KEYS = ("amount", "average_rate", "rate")
def live(s):
    out = [(b.threshold(day), i) for i, b in enumerate(s.brackets) if "threshold" in b.children and any(k in b.children and b.children[k](day) is not None for k in KEYS)]
    return sorted(r for r in out if isinstance(r[0], (int, float)))
pairs = []
for name, s in SCALES.items():
    rows = live(s)
    for (a, i), (b, j) in zip(rows, rows[1:]):
        if a == b or b == math.inf: continue
        if a == -math.inf: pairs.append((name, "down to minus infinity", [(j, a)], [(j, -1e15)])); continue
        e = 0.01 if abs(b) >= 100 else 1e-4
        pairs.append((name, f"{b} down to {a}", [(j, a)], [(j, a + e)])); pairs.append((name, f"{a} up to {b}", [(i, b)], [(i, b - e)]))
if __name__ == "__main__":
    print(policyengine_core.__file__, "households", len(households), "dropped inputs", dropped, "variables", len(VARS), "scales", len(SCALES), "closings", len(pairs), flush=True)
    tasks = [(None, [])] + [t for name, _, closed, hair in pairs for t in ((name, closed), (name, hair))]
    began = time.time()
    with mp.get_context("fork").Pool(4, maxtasksperchild=1) as pool: results = list(pool.imap(work, tasks, chunksize=1))
    law = results[0]; assert isinstance(law, dict), law
    moved = wrong = failed = 0; touched = set()
    for k, (name, what, closed, hair) in enumerate(pairs):
        a, b = results[1 + 2 * k], results[2 + 2 * k]
        if isinstance(a, str) or isinstance(b, str):
            failed += a != b; failed and a != b and print("ERROR", name, what, a if isinstance(a, str) else "answers", b if isinstance(b, str) else "answers"); continue
        if any(not np.allclose(a[v], law[v], atol=1) for v in VARS): moved += 1; touched.add(name)
        off = {v: round(float(np.max(np.abs(a[v] - b[v]))), 2) for v in VARS if not np.allclose(a[v], b[v], atol=1.0, rtol=3e-6)}
        if off: wrong += 1; print("DIFFERS", name, "|", what, "|", off, flush=True)
    print(f"closings {len(pairs)}: {moved} change a result, in {len(touched)} scales; {wrong} differ from the hair-wide band; {failed} raise where the other does not; {time.time() - began:.0f} s")
    print("scales whose closing changes a result:", sorted(touched))
