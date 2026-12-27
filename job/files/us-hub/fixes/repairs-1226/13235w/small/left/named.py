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


add("South Carolina, 22, 10,000 of wages", dict(w(102, 10_000, None, 7_000, None), age=22), state="SC", want=(T, "taxable_income", "sc_income_tax"))
for status, wages in (("JOINT", 300_999.99), ("JOINT", 301_000), ("SINGLE", 399_999.99), ("JOINT", 549_999.99)):
    more = [dict(age=40)] if status == "JOINT" else []
    add(f"{status} {wages}", w(102, wages, None, 25_000, None), *more, status=status, want=(T,))
add("total 500, all S corporation, K-1 3,000", w(102, None, None, 1_500, None, partnership_s_corp_income=500, s_corp_income=0, partnership_self_employment_net_earnings=3_000))
add("hospital server, 150,000 of wages, 25,000 of tips", w(103, 150_000, None, 25_000, None))
add("the same, requirement false", w(103, 150_000, None, 25_000, None, **{Q: False}))
add("waiter, 145,000 of wages, 25,000 of tips, 1,200 from consulting", w(102, 145_000, 1_200, 25_000))
add("the same, requirement entered as false", w(102, 145_000, 1_200, 25_000, **{Q: False}))
BLANK = dict(business_is_sstb=False, self_employment_income=0, farm_operations_income=0, partnership_income=0, s_corp_income=0,
             partnership_self_employment_net_earnings=0, is_self_employed=False)
add("every plain entry at its default, no split", w(102, 40_000, 900, 1_900, -1, **BLANK, **{R: -1}))
add("every plain entry at its default, split of zero", w(102, 40_000, 900, 1_900, 0, **BLANK, **{R: -1}))
add("couple, every plain entry at its default", w(102, 40_000, 900, 1_900, 0, **BLANK, **{R: -1}), w(0, 0, 0, 0, -1, **BLANK, **{R: -1}), status="JOINT")
add("couple, nothing left at its default", w(102, 40_000, 900, 1_900, 0), dict(age=38), status="JOINT")
add("code 103, 1,500 from a hotel, 400 from consulting, true", w(103, 40_000, 900, 1_900, 400, **{Q: True}))
add("the same with zero as reported business tips", w(103, 40_000, 900, 1_900, 400, **{Q: True, R: 0}))
add("the same with only 1,500 entered", w(103, 40_000, 900, 1_500, 0, **{Q: True}))
add("C 4,000, plan of an S corporation with a loss of 500, tips of 3,000", w(102, 54_000, None, 3_000, 3_000, s_corp_shareholder_medicare_wages=50_000, health_insurance_premiums=4_000,
    self_employed_health_insurance_plan_business="S_CORPORATION", is_self_employed=True, self_employment_income=4_000, s_corp_income=-500))
add("driver, 150,000 of profit, 25,000 of tips", w(802, None, None, 25_000, 25_000, self_employment_income=150_000), want=(T, I, "qualified_business_income_deduction", "adjusted_gross_income"))
add("Oklahoma, student of 20", w(102, 30_000, 900, 8_000), {"age": 20, "is_full_time_student": True, "is_tax_unit_dependent": True}, state="OK", status="HEAD_OF_HOUSEHOLD",
    want=(T, I, "ok_child_care_child_tax_credit", "ok_income_tax"))
add("Georgia 2026, no business", w(102, 40_000, None, 1_900, None), year=2026, state="GA", want=(T, "ga_cash_tip_exclusion", "ga_income_tax"))
add("married filing separately", w(102, 40_000, 900, 1_900), status="SEPARATE")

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
