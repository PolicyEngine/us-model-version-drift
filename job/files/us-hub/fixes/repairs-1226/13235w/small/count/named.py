"""The households of the description, each in a run of its own, on one tree: named.py <tree> <core> <main|now> <file>."""
import json, os, sys

T, I, S, R, Q, X = ("tip_income_deduction", "income_tax", "self_employment_tip_income", "reported_qualified_business_tips",
                    "tip_income_deduction_occupation_requirement_met", "tip_income")
HOMES = []


def w(code, wages, consulting, tips, split=0, **more):
    p = {"treasury_tipped_occupation_code": code, "employment_income": wages, "sstb_self_employment_income": consulting, X: tips, S: split, **more}
    return {k: v for k, v in p.items() if v is not None}


def add(label, *people, year=2025, state="TX", status="SINGLE", want=(T, I), unit=None, apart=False):
    HOMES.append(dict(label=label, people=list(people), year=year, state=state, status=status, want=list(want), unit=unit or {}, apart=apart))


CODES = [*range(101, 111), 206, *range(301, 305), *range(401, 410), 603, *range(801, 811)]
for c in CODES:
    add(f"code {c}", w(c, 40_000, 900, 1_900))
for c in (103, 302, 304, 803):
    add(f"code {c}, requirement true", w(c, 40_000, 900, 1_900, **{Q: True}))
add("code 103, requirement false", w(103, 40_000, 900, 1_900, **{Q: False}))
add("waiter 2026, 400 from consulting", w(102, 40_000, 900, 1_900, 400), year=2026)
add("waiter, all 800 from consulting", w(102, 40_000, 900, 800, 800))
add("waiter without the split", w(102, 40_000, 900, 1_900, None))
for y in (2024, 2026, 2027, 2028, 2029):
    add(f"waiter {y}", w(102, 40_000, 900, 1_900), year=y)
add("waiter 85,000, 14,000 tips", w(102, 85_000, 1_200, 14_000))
add("waiter 85,000, 14,000 tips, requirement false", w(102, 85_000, 1_200, 14_000, **{Q: False}))
add("two employers, all 25,000 entered", w(102, 85_000, 1_200, 25_000))
add("two employers, only 1,000 entered", w(102, 85_000, 1_200, 1_000))
add("gains", w(102, 64_020, 100, 25_000, long_term_capital_gains=25_000))
add("gains, requirement false", w(102, 64_020, 100, 25_000, long_term_capital_gains=25_000, **{Q: False}))
add("consulting 219,000", w(102, 25_000, 219_000, 25_000), want=(T, I, "qualified_business_income_deduction"))
add("consulting 219,000, requirement false", w(102, 25_000, 219_000, 25_000, **{Q: False}), want=(T, I, "qualified_business_income_deduction"))
add("consulting 219,000 in 2026", w(102, 25_000, 219_000, 25_000), year=2026, want=(T, I, "qualified_business_income_deduction"))
add("Perry County", w(102, 40_000, 10_000, 1_900), year=2026, state="IN", want=(T, "in_tip_income_deduction", "in_county_tax"),
    unit={"in_adjacent_state_locally_taxed_income": 40_000, "in_adjacent_state_locally_taxed_qualified_tips": 1_900})
add("no business", w(102, 30_000, None, 5_000, None))
add("hospital server without a business", w(103, 40_000, None, 1_900, None))
plan = dict(s_corp_shareholder_medicare_wages=50_000, health_insurance_premiums=4_000, self_employed_health_insurance_plan_business="S_CORPORATION",
            is_self_employed=True, self_employment_income=4_000)
partner = dict(s_corp_income=-200, partnership_self_employment_net_earnings=16_000)
low = dict(s_corp_income=-200, partnership_self_employment_net_earnings=2_000)
total = dict(partnership_s_corp_income=9_000, partnership_income=-6_000)
for label, wages, tips, more, entry, state, year in (
        ("health plan", 54_000, 3_000, plan, 3_000, "TX", 2025), ("health plan, Hawaii 2026", 54_000, 3_000, plan, 3_000, "HI", 2026),
        ("K-1 2,000, S loss", None, 2_100, low, 1_858.70, "TX", 2025), ("K-1 16,000, S loss", 85_000, 14_000, partner, 14_000, "TX", 2025),
        ("total 300, S loss, K-1 2,000", None, 1_500, dict(partnership_s_corp_income=300, **low), 358.70, "TX", 2025),
        ("K-1 6,000, S loss 1,000", None, 3_000, dict(s_corp_income=-1_000, partnership_self_employment_net_earnings=6_000), 3_000, "TX", 2025),
        ("partnership_income 16,000, S loss", 85_000, 14_000, dict(partnership_income=16_000, **partner), 14_000, "TX", 2025),
        ("total 9,000, partnership loss", 85_000, 14_000, total, 14_000, "TX", 2025),
        ("C 200, S 4,000", None, 1_500, dict(self_employment_income=200, s_corp_income=4_000), 200, "TX", 2025),
        ("C loss 500, S 4,000", 68_000, 1_500, dict(self_employment_income=-500, s_corp_income=4_000), 0, "TX", 2025),
        ("C loss 1,000, farm 5,000", None, 800, dict(self_employment_income=-1_000, farm_operations_income=5_000), 0, "TX", 2025),
        ("driving 10,000, consulting 900", None, 2_000, dict(self_employment_income=10_000, sstb_self_employment_income=900), 2_000, "TX", 2025)):
    want = (T, I) + (("hi_tip_income_deduction",) if state == "HI" else ())
    for name, extra in (("no entry", {}), ("entry of zero", {R: 0}), ("entry", {R: entry})):
        add(f"{label}: {name}", w(102, wages, more.get("sstb_self_employment_income"), tips, tips, **{k: v for k, v in more.items() if k != "sstb_self_employment_income"}, **extra),
            year=year, state=state, want=want)
add("1,200 of tips, no split, entry of zero", w(102, None, None, 1_200, None, **{R: 0}))
add("job 1,000 and driving 2,000, no entry", w(102, 40_000, 900, 3_000, 2_000, self_employment_income=10_000))
add("job 1,000 and driving 2,000, entry", w(102, 40_000, 900, 3_000, 2_000, self_employment_income=10_000, **{R: 2_000}))
a, b = w(102, 40_000, 900, 1_900), w(102, 30_000, None, 500, None)
add("unmarried partners", a, b, apart=True)
add("unmarried partners, one enters the requirement", a, {**b, Q: True}, apart=True)
add("Georgia 2026", a, year=2026, state="GA", want=(T, "ga_cash_tip_exclusion", "ga_income_tax"))
add("Georgia 2026, requirement true", {**a, Q: True}, year=2026, state="GA", want=(T, "ga_cash_tip_exclusion", "ga_income_tax"))
add("Hawaii 2026", a, year=2026, state="HI", want=(T, "hi_tip_income_deduction"))
add("Oregon", a, state="OR", want=(T, "or_kicker", "or_income_tax"))
add("Oregon, prior year entered", a, state="OR", want=(T, "or_kicker", "or_income_tax"), unit={"or_tax_before_credits_in_prior_year": 3_000})
add("Alabama", w(102, 60_000, 900, 6_500), state="AL", want=(T, I, "al_income_tax"))
add("Missouri", w(102, 60_000, 900, 6_500), state="MO", want=(T, I, "mo_income_tax"))
add("Washington, all entered", w(102, 85_000, 1_200, 25_000), state="WA", want=(T, "wa_employee_long_term_care_contribution"))
add("Washington, 1,000 entered", w(102, 85_000, 1_200, 1_000), state="WA", want=(T, "wa_employee_long_term_care_contribution"))
add("parent of a child of 8", w(102, 38_000, 900, 8_000), {"age": 8, "is_tax_unit_dependent": True}, status="HEAD_OF_HOUSEHOLD", want=(T, I, "refundable_ctc", "non_refundable_ctc"))
add("legacy flag", w(102, 40_000, None, 1_900, business_is_sstb=True))

if __name__ == "__main__":
    tree, core, which, path = sys.argv[1:]
    sys.path[:0] = [core, tree]
    os.chdir(tree)
    from policyengine_us import Simulation

    out = {}
    for h in HOMES:
        y = str(h["year"])
        people = [{"age": 38, **p} for p in h["people"]]
        if which == "main":
            people = [{k: v for k, v in p.items() if k != R} for p in people]
        names = [f"p{i}" for i in range(len(people))]
        groups = [[n] for n in names] if h["apart"] else [names]
        s = {"people": {n: {k: {y: v} for k, v in p.items()} for n, p in zip(names, people)}}
        s["marital_units"] = {f"m{i}": {"members": [n]} for i, n in enumerate(names)}
        s["tax_units"] = {f"t{i}": {"members": g, "filing_status": {y: h["status"]}, **{k: {y: v} for k, v in h["unit"].items()}} for i, g in enumerate(groups)}
        s["families"] = {f"f{i}": {"members": g} for i, g in enumerate(groups)}
        s["spm_units"] = {"s": {"members": names}}
        s["households"] = {"h": {"members": names, "state_code": {y: h["state"]}, **({"county_str": {y: "PERRY_COUNTY_IN"}} if h["state"] == "IN" else {})}}
        try:
            sim = Simulation(situation=s)
            out[h["label"]] = {v: [round(float(x), 2) for x in sim.calculate(v, h["year"])] for v in h["want"]}
        except Exception as error:
            out[h["label"]] = {"error": f"{type(error).__name__}: {str(error)[:200]}"}
    json.dump(out, open(path, "w"))
