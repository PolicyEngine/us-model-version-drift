"""Made-up households, each in a simulation of its own, 2026 unless a year is named."""
import sys, traceback
import policyengine_us, policyengine_core
from importlib.metadata import version
from policyengine_us import Simulation

Y = 2026
MONTHS = [f"{Y}-{m:02d}" for m in range(1, 13)]
print("package", policyengine_us.__file__, "core", policyengine_core.__file__, flush=True)


def home(people, state, county=None, year=Y, units=None, spm=None, marital=None, hh=None, tax=None):
    """units: list of groups that are both tax units and SPM units; marital: list of groups."""
    everyone = list(people)
    wrap = lambda d: {k: (v if isinstance(v, dict) else {str(year): v}) for k, v in d.items()}
    groups = units or [everyone]
    s = {"people": {n: wrap(d) for n, d in people.items()}}
    s["tax_units"] = {f"t{i}": {"members": g} for i, g in enumerate(tax or groups)}
    s["spm_units"] = {f"s{i}": {"members": g} for i, g in enumerate(groups)}
    for i, extra in enumerate(spm or []):
        s["spm_units"][f"s{i}"].update(wrap(extra))
    s["families"] = {f"f{i}": {"members": g} for i, g in enumerate(groups)}
    s["marital_units"] = {f"m{i}": {"members": g} for i, g in enumerate(marital or [[n] for n in everyone])}
    place = {"members": everyone, "state_code": {str(year): state}}
    if county:
        place["county_str"] = {str(year): county}
    place.update(wrap(hh or {}))
    s["households"] = {"h": place}
    return s


def monthly(first, last, amount, other=0, year=Y):
    return {f"{year}-{m:02d}": (amount if first <= m <= last else other) for m in range(1, 13)}


H = []
def add(row, name, situation, variables, year=Y):
    H.append((row, name, situation, variables, year))

ARL = "ARLINGTON_COUNTY_VA"
def couple(wife=None, child=None, husband=None):
    lpr = {"immigration_status": "LEGAL_PERMANENT_RESIDENT"}
    return home({"husband": {"age": 40, "is_veteran": True, "person_id": 1, "years_since_us_entry": 15, **lpr, **(husband or {})}, "wife": {"age": 38, "person_id": 2, "years_since_us_entry": 2, **lpr, **(wife or {})},
                 "child": {"age": 8, "person_id": 3, "years_since_us_entry": 2, **lpr, **(child or {})}}, "VA", ARL, marital=[["husband", "wife"], ["child"]])
va = ["va_tanf"]
add("va-vet", "permanent residents, wife entered as mother", couple(wife={"is_mother": True}), va)
add("va-vet", "permanent residents, wife with one own child", couple(wife={"own_children_in_household": 1}), va)
add("va-vet", "permanent residents, neither entered", couple(), va)
add("va-vet", "permanent residents, both entered", couple(wife={"is_mother": True}, husband={"is_father": True}), va)
add("va-vet", "permanent residents, child names both", couple(wife={"is_mother": True}, child={"parent_1_id": 2, "parent_2_id": 1}), va)
def care(cost, kids, income="self_employment_income_before_lsr", hours=40):
    return home({"mother": {"age": 38, income: 9600, "weekly_hours_worked_before_lsr": hours, "is_mother": True}, **kids}, "VA", ARL, spm=[{"childcare_expenses": cost}] if cost is not None else None)
v2 = ["va_tanf", "va_tanf_childcare_deduction"]
s5 = {"sister": {"age": 17, "is_in_secondary_school": True}, "child": {"age": 5}}
s1 = {"sister": {"age": 17, "is_in_secondary_school": True}, "child": {"age": 1}}
add("va-care", "self-employed, sister paid $175 for child of 5", care(2100, s5), v2)
add("va-care", "self-employed, no care costs, child of 5", care(None, s5), v2)
add("va-care", "self-employed, sister paid $200 for child of 1", care(2400, s1), v2)
add("va-care", "self-employed, child turns two in June, yearly age", care(2400, {"child": {"age": 2}}), v2)
add("va-care", "self-employed, child turns two in June, monthly ages", care(2400, {"child": {"age": 2, "monthly_age": monthly(1, 6, 1.5, 2.0)}}), v2)
add("va-care", "self-employed, child of 1 all year", care(2400, {"child": {"age": 1}}), v2)
def wa(wage, kids=(7,), split=False):
    p = {"mother": {"age": 42, "person_id": 1, "employment_income_before_lsr": wage * 12}}
    for i, a in enumerate(kids):
        p[f"child{i}"] = {"age": a, "person_id": 10 + i, "parent_1_id": 1}
    own = list(p)
    p["daughter"] = {"age": 18, "person_id": 2, "parent_1_id": 1}
    p["baby"] = {"age": 0, "person_id": 3, "parent_1_id": 2}
    return home(p, "WA", units=[own, ["daughter", "baby"]] if split else None)
w = ["wa_tanf", "wa_sfa", "wa_tanf_assistance_unit_size"]
add("wa", "$2,417 wages, 7 and 12, one unit", wa(2417, (7, 12)), w)
add("wa", "$2,417 wages, 7 and 12, split units", wa(2417, (7, 12), True), w)
add("wa", "no income, no younger child, one unit", wa(0, ()), w)
def sd(savings, benefit):
    return home({"adult": {"age": 69, "person_id": 1, "bank_account_assets": savings, "social_security_retirement": benefit, "is_grandparent_raising_grandchild": True},
                 "child": {"age": 9, "person_id": 2, "parent_1_id": 8, "parent_2_id": 9}}, "SD")
s = ["sd_tanf", "sd_tanf_resources_eligible"]
add("sd", "Social Security $1,200 a month, $5,000 of savings", sd(5000, 14400), s)
add("sd", "Social Security $1,200 a month, $2,000 of savings", sd(2000, 14400), s)
def md(wage, hours, kids, cost):
    p = {"parent": {"age": 30, "person_id": 1, "is_mother": True, "immigration_status": "CITIZEN", "employment_income_before_lsr": wage, "weekly_hours_worked_before_lsr": hours, "hours_worked_last_week": hours}, **kids}
    return home(p, "MD", spm=[{"childcare_expenses": cost}])
m = ["md_tca", "md_tca_maximum_benefit", "md_tca_childcare_deduction"]
four = {"child": {"age": 4, "person_id": 2, "parent_1_id": 1}}
both = lambda status: {**four, "second": {"age": 8, "person_id": 3, "parent_1_id": 1, "immigration_status": status}}
for wage, hours in ((19500, 25), (15600, 20)):
    add("md", f"${wage} at {hours} h, citizen 4, undocumented 8, $400 of care", md(wage, hours, both("UNDOCUMENTED"), 4800), m)
    add("md", f"${wage} at {hours} h, citizen 4 only, $200 of care", md(wage, hours, four, 2400), m)
    add("md", f"${wage} at {hours} h, two citizen children, $400 of care", md(wage, hours, both("CITIZEN"), 4800), m)

print("homes", len(H), flush=True)
bad = 0
for row, name, situation, variables, year in H:
    out = []
    try:
        sim = Simulation(situation=situation)
        for v in variables:
            var = sim.tax_benefit_system.variables[v]
            if var.definition_period == "month" and var.value_type is float:
                by_month = [[float(x) for x in sim.calculate(v, f"{year}-{mm:02d}")] for mm in range(1, 13)]
                total = [round(sum(col), 2) for col in zip(*by_month)]
                one = [round(sum(r), 2) for r in by_month]
                shown = f"{total if len(total) > 1 else total[0]}" + ("" if len(set(one)) == 1 else f" by month {one}")
            elif var.definition_period == "month":
                shown = [str(x) for x in sim.calculate(v, f"{year}-01")]
            else:
                shown = [str(x) for x in sim.calculate(v, year)]
            out.append(f"{v}={shown}")
    except Exception as error:
        bad += 1
        out.append("ERROR " + repr(error)[:300])
        traceback.print_exc(limit=-2)
    print(f"[{row}] {name} | " + " | ".join(out), flush=True)
print("SUMMARY homes", len(H), "errors", bad)
