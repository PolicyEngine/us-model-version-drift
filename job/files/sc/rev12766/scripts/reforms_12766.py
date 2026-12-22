"""Before/after values for each optional reform. 'before' sets the federal
child flag True on the unrelated child; 'after' leaves the formula to run."""
import gc, sys, time, traceback
from policyengine_us import CountryTaxBenefitSystem, Simulation
from policyengine_core.reforms import Reform

FLAG = "ctc_qualifying_child_ignoring_filer_identification"
UNREL = "is_related_to_head_or_spouse"


def situation(year, state, cases):
    y = str(year)
    s = dict(people={}, tax_units={}, spm_units={}, families={}, households={}, marital_units={})
    for name, wages, kids in cases:
        ids = []
        h = f"{name}_head"
        s["people"][h] = dict(age={y: 40}, employment_income={y: wages}, is_tax_unit_head={y: True})
        ids.append(h)
        s["marital_units"][h] = dict(members=[h])
        for i, (age, kind) in enumerate(kids):
            k = f"{name}_k{i}"
            d = dict(age={y: age}, is_tax_unit_dependent={y: True}, employment_income={y: 0})
            if kind in ("unrel_after", "unrel_before"):
                d[UNREL] = {y: False}
            if kind == "unrel_before":
                d[FLAG] = {y: True}
            s["people"][k] = d
            ids.append(k)
            s["marital_units"][k] = dict(members=[k])
        s["tax_units"][name] = dict(members=ids)
        s["spm_units"][name] = dict(members=ids)
        s["families"][name] = dict(members=ids)
        s["households"][name] = dict(members=ids, state_code={y: state})
    return s


def run(title, year, params, cases, outputs, state="TX"):
    t0 = time.time()
    try:
        sim = Simulation(situation=situation(year, state, cases), reform=params or None)
        print(f"\n### {title} ({year}, {state})  [{time.time()-t0:.0f}s build]", flush=True)
        names = [c[0] for c in cases]
        pop = sim.populations["tax_unit"]
        for out in outputs:
            ent = sim.tax_benefit_system.variables[out].entity.key
            v = sim.calculate(out, year)
            v = getattr(v, "values", v)
            if ent == "person":
                v = pop.sum(v.astype(float))
            print(f"  {out:42s} " + "  ".join(f"{n}={float(x):,.0f}" for n, x in zip(names, v)), flush=True)
        del sim
    except Exception:
        print(f"\n### {title} FAILED", flush=True)
        traceback.print_exc()
    gc.collect()


def P(**kw):
    raise NotImplementedError


R = lambda d, start: {k: {f"{start}-01-01.2035-12-31": v} for k, v in d.items()}


def pair(tag, wages, kids_before, kids_after, rel=None):
    out = [(f"{tag}_B", wages, kids_before), (f"{tag}_A", wages, kids_after)]
    if rel:
        out.append((f"{tag}_R", wages, rel))
    return out


U = lambda age, tag, wages: pair(tag, wages, [(age, "unrel_before")], [(age, "unrel_after")], [(age, "rel")])
# unrelated 10 is older than the filer's own 5
UO = lambda tag, wages: pair(tag, wages, [(10, "unrel_before"), (5, "rel")], [(10, "unrel_after"), (5, "rel")])

C = "gov.contrib.congress."
which = set(sys.argv[1:]) if len(sys.argv) > 1 else None

run("AFA 2025", 2026, R({C + "afa.in_effect": True}, 2026),
    U(10, "50k", 50_000) + U(10, "200k", 200_000) + U(10, "300k", 300_000) + UO("own_200k", 200_000),
    ["ctc_child_individual_maximum_arpa", FLAG, "ctc_lower_phase_out", "ctc", "refundable_ctc", "other_dependent_credit", "income_tax"])

arpa = {
    "gov.irs.credits.ctc.amount.arpa[0].amount": 3_600,
    "gov.irs.credits.ctc.amount.arpa[1].amount": 3_000,
    "gov.irs.credits.ctc.phase_out.arpa.in_effect": True,
    "gov.irs.credits.ctc.refundable.fully_refundable": True,
    C + "delauro.american_family_act.baby_bonus": 1_700,
}
run("DeLauro AFA", 2024, R(arpa, 2024), U(0, "baby20k", 20_000) + U(10, "k20k", 20_000),
    ["ctc_child_individual_maximum_arpa", "ctc", "refundable_ctc", "income_tax"])

run("Hawley", 2025, R({C + "hawley.awra.in_effect": True}, 2025), U(10, "50k", 50_000) + UO("own50k", 50_000),
    ["american_worker_tax_rebate_child_amount", "american_worker_tax_rebate"])

rom = {
    C + "romney.family_security_act_2_0.ctc.apply_ctc_structure": True,
    C + "romney.family_security_act_2_0.ctc.phase_in.income_phase_in_end": 20_000,
    C + "romney.family_security_act_2_0.ctc.base[0].amount": 4_200,
    C + "romney.family_security_act_2_0.ctc.base[1].amount": 3_000,
    C + "romney.family_security_act_2_0.ctc.child_cap": 6,
    "gov.irs.credits.ctc.refundable.fully_refundable": True,
}
run("Romney FSA 2024", 2026, R(rom, 2026), U(10, "50k", 50_000) + UO("own50k", 50_000),
    ["ctc_child_individual_maximum", "ctc_adult_individual_maximum", "ctc", "refundable_ctc", "ctc_qualifying_children"])

run("Wyden-Smith", 2024, R({C + "wyden_smith.per_child_actc_phase_in": True, C + "wyden_smith.actc_lookback": True}, 2024),
    U(10, "10k", 10_000) + UO("own10k", 10_000),
    ["ctc_qualifying_children", "ctc", "refundable_ctc"])

G = "gov.contrib.ctc."
run("CTC additional bracket", 2026, R({
    G + "additional_bracket.in_effect": True,
    G + "additional_bracket.amount.base[0].amount": 3_600, G + "additional_bracket.amount.base[1].amount": 3_000,
    G + "additional_bracket.amount.actc[0].amount": 3_600, G + "additional_bracket.amount.actc[1].amount": 3_000}, 2026),
    U(10, "50k", 50_000), ["ctc_child_individual_maximum", "ctc_refundable_maximum", "ctc", "refundable_ctc"])

run("CTC minimum refundable", 2026, R({
    G + "minimum_refundable.in_effect": True,
    G + "minimum_refundable.amount[0].amount": 800, G + "minimum_refundable.amount[1].amount": 500}, 2026),
    U(10, "50k", 50_000) + [("odc18_A", 50_000, [(17, "rel")])],
    ["ctc_minimum_refundable_amount", "ctc", "refundable_ctc", "non_refundable_ctc", "ctc_value", "income_tax"])

run("CTC oldest child supplement", 2026, R({
    G + "oldest_child_supplement.in_effect": True, G + "oldest_child_supplement.amount": 1_000}, 2026),
    UO("own50k", 50_000) + [("only5_A", 50_000, [(5, "rel")]), ("old17_A", 50_000, [(17, "rel"), (5, "rel")]), ("rel10_A", 50_000, [(10, "rel"), (5, "rel")])],
    ["ctc_child_individual_maximum", "ctc_qualifying_children", "ctc"])

run("CTC per-child phase-in", 2026, R({G + "per_child_phase_in.in_effect": True}, 2026),
    UO("own10k", 10_000), ["ctc_phase_in_relevant_earnings", "ctc", "refundable_ctc"])

run("CTC per-child phase-out", 2026, R({G + "per_child_phase_out.in_effect": True}, 2026),
    U(10, "210k", 210_000) + U(10, "300k", 300_000) + [("odc17_A", 300_000, [(17, "rel")])],
    ["ctc_maximum", "ctc_phase_out", "ctc", "income_tax"])
run("Current law, same cases", 2026, None,
    U(10, "210k", 210_000) + U(10, "300k", 300_000) + [("odc17_A", 300_000, [(17, "rel")])],
    ["ctc_maximum", "ctc_phase_out", "ctc", "income_tax"])

RC = "gov.contrib.refundable_credit_conversion."
run("Refundable credit conversion", 2026, R({
    RC + "in_effect": True, RC + "credit.use_ctc_dependent_credit": True, RC + "credit.per_ctc_dependent": 2_000,
    RC + "credit.use_other_dependent_credit": True, RC + "credit.per_other_dependent": 300}, 2026),
    U(10, "50k", 50_000), ["ctc_qualifying_children", "flat_refundable_credit"])

run("IL SB3567", 2025, R({"gov.contrib.states.il.sb3567.in_effect": True}, 2025),
    U(10, "8k", 8_000) + UO("own8k", 8_000), ["eitc_maximum", "il_ctc"], state="IL")

run("MT flexible CTC", 2026, R({"gov.contrib.states.mt.ctc.in_effect": True}, 2026),
    U(10, "30k", 30_000) + U(17, "17_30k", 30_000), ["mt_ctc_qualifying_child", "mt_ctc", "ctc_maximum"], state="MT")

run("MT HB268", 2024, R({"gov.contrib.states.mt.hb268.in_effect": True}, 2024),
    U(4, "30k", 30_000), ["mt_hb268", "ctc_maximum"], state="MT")

run("UT CTC reform", 2026, R({"gov.contrib.states.ut.ctc.in_effect": True, "gov.contrib.states.ut.ctc.refundable.amount": 500}, 2026),
    U(4, "20k", 20_000) + U(4, "45k", 45_000),
    ["ctc_individual_maximum", "ut_ctc_eligible_children", "ut_ctc_potential", "ut_refundable_ctc", "ut_ctc"], state="UT")
print("\nDONE", flush=True)
