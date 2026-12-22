"""Close a band with a reform, run made-up households through the country model, and compare with a hair-wide band."""
import itertools, math, multiprocessing as mp, sys, time, warnings
import numpy as np
warnings.simplefilter("ignore"); np.seterr(all="ignore")
country, limit = sys.argv[1], float(sys.argv[2])
import policyengine_core
from policyengine_core.parameters import ParameterScale
from policyengine_core.reforms import Reform
Y = 2026; M = "2026-01"
if country == "uk":
    from policyengine_uk import CountryTaxBenefitSystem, Simulation
    day, span = "2026-06-01", "2025-01-01.2100-12-31"; people, benunits, households = {}, {}, {}
    def add(region, adults, kids=0, **house):
        n = len(households); names = []
        for j, a in enumerate(adults): people[f"p{n}_{j}"] = {"age": {Y: a.pop("age", 41)}, **{k: {Y: v} for k, v in a.items()}}; names.append(f"p{n}_{j}")
        for j in range(kids): people[f"p{n}_k{j}"] = {"age": {Y: 6 + j}}; names.append(f"p{n}_k{j}")
        benunits[f"b{n}"] = {"members": names, "is_married": {Y: len(adults) == 2}}; households[f"h{n}"] = {"members": names, "region": {Y: region}, **{k: {Y: v} for k, v in house.items()}}
    for region in ("LONDON", "SCOTLAND", "WALES"):
        for pay in (9_111, 13_111, 41_111, 51_511, 66_611, 131_111, 251_111): add(region, [dict(employment_income=pay)]); add(region, [dict(self_employment_income=pay)])
        for other, pay in itertools.product((3_111, 63_111, 143_111), (0, 14_111, 61_111)): add(region, [dict(employment_income=pay, savings_interest_income=other)]); add(region, [dict(employment_income=pay, dividend_income=other)]); add(region, [dict(employment_income=pay, capital_gains=other)]); add(region, [dict(employment_income=pay, property_income=other)])
        add(region, [dict(age=70, state_pension=9_111, private_pension_income=23_111)]); add(region, [dict(employment_income=54_111, gift_aid_grossed_up=5_111)]); add(region, [dict(employment_income=154_111, personal_pension_contributions=91_111)])
        for a, b in ((31_111, 0), (63_111, 11_111)): add(region, [dict(employment_income=a), dict(employment_income=b)], kids=2)
        for price in (133_111, 333_111, 1_111_111, 2_111_111): add(region, [dict(employment_income=41_111)], main_residential_property_purchased=price); add(region, [dict(employment_income=41_111)], additional_residential_property_purchased=price); add(region, [dict(employment_income=41_111)], non_residential_property_purchased=price)
    SITUATION = {"people": people, "benunits": benunits, "households": households}
    GROUPS = {"gov.hmrc": """income_tax earned_income_tax savings_income_tax dividend_income_tax property_income_tax capital_gains_tax national_insurance ni_employee ni_employer ni_self_employed ni_class_1_employee savings_allowance marriage_allowance tax_band
        personal_pension_contributions_tax stamp_duty_land_tax land_and_buildings_transaction_tax land_transaction_tax high_value_council_tax_surcharge child_benefit_HITC CB_HITC higher_rate_earned_income basic_rate_earned_income add_rate_earned_income basic_rate_savings_income
        higher_rate_savings_income add_rate_savings_income sdlt_on_non_residential_property_transactions household_net_income""".split()}
else:
    from policyengine_us import CountryTaxBenefitSystem, Simulation
    day, span = "2026-01-01", "2026-01-01.2026-12-31"; people, units, households = {}, {}, {}
    def add(state, income, joint, kids, gains=0, person=None, child=None, unit=None):
        n = len(households); names = [f"a{n}"] + ([f"s{n}"] if joint else []) + [f"k{n}_{j}" for j in range(kids)]
        for name in names: people[name] = {"age": {Y: 7 if name[0] == "k" else 41}, **((child or {}) if name[0] == "k" else {})}
        people[f"a{n}"].update({"employment_income": {Y: income}, "long_term_capital_gains": {Y: gains}, **(person or {})})
        units[f"u{n}"] = {"members": names}; households[f"h{n}"] = {"members": names, "state_code": {Y: state}}; EXTRA[f"u{n}"] = unit or {}
    EXTRA = {}
    for state in ("NY", "AR", "HI", "MT", "WI"):
        for income, joint in itertools.product((9_111, 23_111, 47_311, 88_111, 141_111, 333_111, 1_300_111, 6_111_111, 27_111_111), (False, True)): add(state, income, joint, 0 if income % 2 else 1, gains=income * .4)
        for income in (17_111, 33_111, 67_111, 111_111): add(state, income, False, 1)
    chip = {"is_chip_eligible_child": {Y: True}, "chip_enrolled": {Y: True}}
    for level in (.7, 1.2, 1.44, 1.5, 1.7, 2.07, 2.2, 2.35, 2.45, 2.55, 2.65, 2.8, 2.95, 3.03, 3.4): add("WI", 40_000, False, 2, child=chip, unit={"tax_unit_medicaid_income_level": {Y: level}}); add("AL", 40_000, False, 2, child=chip, unit={"tax_unit_medicaid_income_level": {Y: level}})
    for income in range(3_111, 75_000, 5_003):
        add("WY", income, False, 1, unit={"wy_lieap_eligible": {Y: True}, "wy_lieap_countable_income": {Y: income}, "heating_type": {Y: "NATURAL_GAS"}}); add("VT", income, False, 1, unit={"vt_liheap_income": {Y: income}}); add("MA", income, False, 1, unit={"ma_liheap_income": {Y: income}})
        add("TX", income, False, 2, child={"tx_ccs_eligible_child": {M: True}}, unit={"tx_ccs_eligible": {M: True}, "tx_ccs_countable_income": {M: income / 12}})
    GROUPS = {"gov.states.ny.tax.income.main.": "ny_main_income_tax ny_supplemental_tax ny_supplemental_tax_phase_in_fraction ny_supplemental_tax_high_agi".split(),
        "gov.states.ar.tax.income.rates.main": "ar_income_tax_before_non_refundable_credits_indiv ar_income_tax_before_non_refundable_credits_joint".split(),
        "gov.states.hi.tax.income.rates.": "hi_income_tax_before_non_refundable_credits hi_taxable_income_for_alternative_tax hi_alternative_tax_on_capital_gains".split(),
        "gov.states.mt.tax.income": "mt_capital_gains_tax_joint mt_capital_gains_tax_applicable_threshold_joint mt_income_tax_before_non_refundable_credits_joint".split(),
        "gov.irs.income.amt.brackets": "amt_higher_base_tax amt_lower_base_tax alternative_minimum_tax".split(),
        "gov.states.wi.tax.income.deductions.standard.phase_out": ["wi_standard_deduction"], "gov.states.wi.hhs.chip.premium": ["wi_chip_premium"], "gov.states.al.hhs.chip": ["al_chip_premium"], "gov.states.wy.dfs.lieap.payment": ["wy_lieap"],
        "gov.states.vt.dcf.liheap.payment": ["vt_liheap_heat_cost_percentage"], "gov.states.ma.doer.liheap.benefit_level": ["ma_liheap_benefit_level"], "gov.states.tx.twc.ccs.copay.rate": ["tx_ccs_copay"]}
SYSTEM = CountryTaxBenefitSystem(); known = SYSTEM.variables; dropped = set()
if country == "us":
    entity = {k: v.entity.key for k, v in known.items()}; SITUATION = {"people": people, "households": households}
    for plural, key in (("tax_units", "tax_unit"), ("spm_units", "spm_unit"), ("families", "family")): SITUATION[plural] = {u: {"members": units[u]["members"], **{k: v for k, v in EXTRA[u].items() if entity.get(k) == key}} for u in units}
    dropped |= {k for e in EXTRA.values() for k in e if k not in known}
    SITUATION["marital_units"] = {f"m{i}": {"members": g} for i, g in enumerate(g for u in units.values() for g in [[p for p in u["members"] if p[0] != "k"]] + [[p] for p in u["members"] if p[0] == "k"])}
for group in SITUATION.values():
    for unit in group.values():
        for k in [k for k in unit if k not in known and k != "members"]: del unit[k]; dropped.add(k)
KEYS = ("amount", "average_rate", "rate"); pairs = []; none = []
SCALES = [s for s in SYSTEM.parameters.get_descendants() if isinstance(s, ParameterScale) and not s.name.startswith("baseline")]
for prefix, wanted in GROUPS.items():
    wanted_known = [v for v in wanted if v in known]; dropped |= set(wanted) - set(wanted_known); found = [s for s in SCALES if s.name.startswith(prefix)]; none += [] if found and wanted_known else [prefix]
    for s in found:
        rows = [(b.threshold(day), i) for i, b in enumerate(s.brackets) if "threshold" in b.children and any(k in b.children and b.children[k](day) is not None for k in KEYS)]
        rows = sorted(r for r in rows if isinstance(r[0], (int, float)))
        for (a, i), (b, j) in zip(rows, rows[1:]):
            if a == b or b == math.inf: continue
            if a == -math.inf: pairs.append((s.name, "down to minus infinity", {j: a}, {j: -1e15}, wanted_known)); continue
            e = .01 if abs(b) >= 100 else 1e-6
            pairs.append((s.name, f"{b} down to {a}", {j: a}, {j: a + e}, wanted_known)); pairs.append((s.name, f"{a} up to {b}", {i: b}, {i: b - e}, wanted_known))
def work(task):
    name, moves, wanted = task
    if name is not None and time.time() > STOP: return "out of time"
    try:
        reform = Reform.from_dict({f"{name}[{i}].threshold": {span: t} for i, t in moves.items()}, country_id=country) if name else None
        sim = Simulation(situation=SITUATION, reform=reform); out = {}
        for v in wanted:
            r = sim.calculate(v, M if known[v].definition_period == "month" else Y)
            out[v] = np.asarray(r.decode_to_str() if hasattr(r, "decode_to_str") else r)
        if name:
            s = sim.tax_benefit_system.parameters(day); live = sim.tax_benefit_system.parameters.get_child(name)
            assert all(live[i].threshold(day) == t for i, t in moves.items()), "the reform did not reach the scale"
        return out
    except Exception as e: return f"{type(e).__name__}: {str(e)[:160]}"
def close(a, b): return bool(np.all(a == b)) if a.dtype.kind in "OUSb" else np.allclose(a.astype(float), b.astype(float), atol=1, rtol=3e-6) and (np.max(np.abs(b.astype(float))) > 50 or np.allclose(a.astype(float), b.astype(float), atol=1e-3))
if __name__ == "__main__":
    print(policyengine_core.__file__, "households", len(households), "| not in the model:", sorted(dropped), "| no scale or variable:", none, "| closings", len(pairs), flush=True)
    began = time.time(); STOP = began + limit * 60; groups = sorted({tuple(p[4]) for p in pairs})
    order = sorted(range(len(pairs)), key=lambda k: (k * 7919) % 104729) if country == "uk" else range(len(pairs))
    tasks = [(None, {}, g) for g in groups] + [t for k in order for t in ((pairs[k][0], pairs[k][2], pairs[k][4]), (pairs[k][0], pairs[k][3], pairs[k][4]))]
    with mp.get_context("fork").Pool(4 if country == "uk" else 3, maxtasksperchild=6) as pool: results = list(pool.imap(work, tasks, chunksize=1))
    law = {g: r for g, r in zip(groups, results)}
    for g, r in law.items():
        if isinstance(r, str): print("current law", g, r)
    done = moved = wrong = errors = late = 0; touched = set(); seen = set()
    for m, k in enumerate(order):
        name, what, _, _, wanted = pairs[k]; a, b = results[len(groups) + 2 * m], results[len(groups) + 2 * m + 1]; base = law[tuple(wanted)]
        if any(isinstance(r, str) and r == "out of time" for r in (a, b)): late += 1; continue
        done += 1; seen.add(name)
        if isinstance(a, str) or isinstance(b, str):
            errors += 1; print("ERROR", name, "|", what, "| closed:", a if isinstance(a, str) else "answers", "| hair-wide:", b if isinstance(b, str) else "answers", flush=True); continue
        if isinstance(base, dict) and any(not close(a[v], base[v]) for v in a): moved += 1; touched.add(name)
        off = {v: (a[v][~(a[v] == b[v])][:3].tolist(), b[v][~(a[v] == b[v])][:3].tolist()) for v in a if not close(a[v], b[v])}
        if off: wrong += 1; print("DIFFERS", name, "|", what, "|", str(off)[:400], flush=True)
    print(f"{country}: {done} closings run ({late} out of time), {moved} change a result, {wrong} differ from the hair-wide band, {errors} raise; {time.time() - began:.0f} s")
    print("scales whose closing changes a result:", len(touched), sorted(touched)); print("scales closed with no effect on these people:", sorted(seen - touched))
