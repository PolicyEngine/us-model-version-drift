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
# --- Virginia: a veteran husband
def couple(vet=True, wife=None, child=None, husband=None, status="LEGAL_PERMANENT_RESIDENT"):
    return home({"husband": {"age": 40, "is_veteran": vet, "person_id": 1, **(husband or {})}, "wife": {"age": 38, "person_id": 2, **(wife or {})},
                 "child": {"age": 8, "person_id": 3, "immigration_status": status, "years_since_us_entry": 2 if status != "CITIZEN" else 8, **(child or {})}},
                "VA", ARL, marital=[["husband", "wife"], ["child"]])
va = ["va_tanf"]
add("va-vet", "wife entered as mother", couple(wife={"is_mother": True}), va)
add("va-vet", "wife with one own child", couple(wife={"own_children_in_household": 1}), va)
add("va-vet", "neither entered", couple(), va)
add("va-vet", "husband entered as father too", couple(wife={"is_mother": True}, husband={"is_father": True}), va)
add("va-vet", "child names the husband", couple(wife={"is_mother": True}, child={"parent_1_id": 2, "parent_2_id": 1}), va)
add("va-vet", "child names the mother only", couple(child={"parent_1_id": 2}), va)
add("va-vet", "NEIGHBOR husband no veteran", couple(vet=False, wife={"is_mother": True}), va)
add("va-vet", "NEIGHBOR citizen child", couple(wife={"is_mother": True}, status="CITIZEN"), va)
# --- Virginia: care by a member of the unit, and a child who turns two
def care(cost, kids, wages=9600, hours=40, extra=None):
    people = {"mother": {"age": 38, "employment_income_before_lsr": wages, "weekly_hours_worked_before_lsr": hours, "is_mother": True}, **kids}
    return home(people, "VA", ARL, spm=[{"childcare_expenses": cost}] if cost is not None else None)
v2 = ["va_tanf", "va_tanf_childcare_deduction"]
sis = {"sister": {"age": 17, "is_in_secondary_school": True}, "child": {"age": 5}}
add("va-care", "sister of 17 is paid $175 a month for the child of 5", care(2100, sis), v2)
add("va-care", "NEIGHBOR same family without care costs", care(None, sis), v2)
baby = {"sister": {"age": 17, "is_in_secondary_school": True}, "child": {"age": 1}}
add("va-care", "sister of 17 is paid $200 a month for the child of 1", care(2400, baby), v2)
add("va-care", "NEIGHBOR the same without care costs", care(None, baby), v2)
two = lambda **k: {"child": {"age": 2, **k}}
add("va-care", "child turns two in June, yearly age only", care(2400, two()), v2)
add("va-care", "child turns two in June, monthly ages entered", care(2400, two(monthly_age=monthly(1, 5, 1.5, 2.0))), v2)
add("va-care", "NEIGHBOR child of 1 all year", care(2400, {"child": {"age": 1}}), v2)
add("va-care", "NEIGHBOR child of 3 all year", care(2400, {"child": {"age": 3}}), v2)
# --- Washington: a second family
def wa(wage, loss=0, kids=(7,), units=None, daughter=True):
    p = {"mother": {"age": 42, "person_id": 1, "employment_income_before_lsr": wage * 12, "self_employment_income_before_lsr": -loss * 12}}
    for i, a in enumerate(kids):
        p[f"child{i}"] = {"age": a, "person_id": 10 + i, "parent_1_id": 1}
    if daughter:
        p["daughter"] = {"age": 18, "person_id": 2, "parent_1_id": 1}
        p["baby"] = {"age": 0, "person_id": 3, "parent_1_id": 2}
    return home(p, "WA", units=units)
w = ["wa_tanf", "wa_sfa", "wa_tanf_assistance_unit_size"]
add("wa", "mother $2,417 wages $1,139 loss, 7 and 12, daughter with baby", wa(2417, 1139, (7, 12)), w)
add("wa", "mother $2,417 wages, 7 and 12, daughter with baby", wa(2417, 0, (7, 12)), w)
add("wa", "mother $2,000 wages, child 7, daughter with baby", wa(2000), w)
add("wa", "no income, child 7, daughter with baby", wa(0), w)
add("wa", "BY LAW split units, no income", wa(0, units=[["mother", "child0"], ["daughter", "baby"]]), w)
add("wa", "BY LAW split units, $2,000", wa(2000, units=[["mother", "child0"], ["daughter", "baby"]]), w)
add("wa", "BY LAW split units, $2,417 and loss", wa(2417, 1139, (7, 12), units=[["mother", "child0", "child1"], ["daughter", "baby"]]), w)
add("wa", "NEIGHBOR mother and child 7 alone, no income", wa(0, daughter=False), w)
add("wa", "NEIGHBOR mother and child 7 alone, $2,000", wa(2000, daughter=False), w)
# --- South Dakota: a grandparent's savings
def sd(adult, savings, child=None, mark=True):
    return home({"adult": {"age": adult, "person_id": 1, "bank_account_assets": savings, **({"is_grandparent_raising_grandchild": True} if mark else {"is_mother": True})},
                 "child": {"age": 9, "person_id": 2, **(child or ({"parent_1_id": 8, "parent_2_id": 9} if mark else {"parent_1_id": 1}))}}, "SD")
s = ["sd_tanf", "sd_tanf_resources_eligible", "sd_tanf_no_parent_in_unit"]
add("sd", "grandparent with $5,000 of savings", sd(69, 5000), s)
add("sd", "grandparent with $2,000.01", sd(69, 2000.01), s)
add("sd", "NEIGHBOR grandparent with $2,000", sd(69, 2000), s)
add("sd", "NEIGHBOR grandparent without savings", sd(69, 0), s)
add("sd", "NEIGHBOR parent with $5,000", sd(35, 5000, mark=False), s)
add("sd", "NEIGHBOR child with $5,000 of its own", sd(69, 0, child={"parent_1_id": 8, "parent_2_id": 9, "bank_account_assets": 5000}), s)
# --- New York
def ny(relative=True, separate=False, paid=0, named=False, kids=(8,), take=True, enrolled=None, rent=12000):
    p = {"mother": {"age": 32, "person_id": 1, "is_mother": True, "pre_subsidy_rent": rent, "takes_up_ssi_if_eligible": False}}
    for i, a in enumerate(kids):
        p[f"child{i}"] = {"age": a, "person_id": 10 + i, "parent_1_id": 1}
    own = list(p)
    if relative:
        p["brother"] = {"age": 27, "person_id": 5}
        if named:
            p["brother"]["census_group_income_sources_received"] = "ny_safety_net_assistance"
    units = [own, ["brother"]] if separate else [list(p)]
    tax = [own, ["brother"]] if relative else None
    spm = [{}, {"ny_safety_net_assistance": paid}] if separate else [{"ny_safety_net_assistance": paid}]
    if not take:
        spm[0]["takes_up_tanf_if_eligible"] = False
    return home(p, "NY", "NEW_YORK_COUNTY_NY", units=units, spm=spm, tax=tax)
n = ["ny_tanf", "tanf", "household_state_benefits", "household_benefits", "snap"]
add("ny", "mother, child, grown brother", ny(), n)
add("ny", "the same, brother named for Safety Net Assistance of $398 a month", ny(paid=4776, named=True), n)
add("ny", "BY LAW brother in a unit of his own with the payment", ny(paid=4776, separate=True), n)
add("ny", "NEIGHBOR mother and child alone", ny(relative=False), n)
add("ny-rent", "parent and two children, $789 a month of Safety Net Assistance, Family Assistance not taken", ny(relative=False, kids=(4, 10), paid=9468, take=False), n)
add("ny-rent", "the same, $389 to the family and $400 of rent paid to the landlord left out", ny(relative=False, kids=(4, 10), paid=4668, take=False), n)
add("ny-rent", "NEIGHBOR nothing entered, Family Assistance not taken", ny(relative=False, kids=(4, 10), take=False), n)
# --- Maryland
def md(parent=None, status="CITIZEN", kids=None, cost=None, year=Y):
    p = {"parent": {"age": 30, "person_id": 1, "is_mother": True, "immigration_status": status, **(parent or {})}, **(kids or {"child": {"age": 5, "person_id": 2, "parent_1_id": 1}})}
    return home(p, "MD", year=year, spm=[{"childcare_expenses": cost}] if cost else None)
m = ["md_tca", "md_tca_maximum_benefit", "md_tca_childcare_deduction"]
for yr in (2025, 2026):
    add("md", f"{yr} undocumented parent, pension $400", md({"taxable_private_pension_income": 4800}, "UNDOCUMENTED", year=yr), m, yr)
    add("md", f"{yr} undocumented parent, pension $600", md({"taxable_private_pension_income": 7200}, "UNDOCUMENTED", year=yr), m, yr)
add("md", "undocumented parent, no income", md(status="UNDOCUMENTED"), m)
add("md", "parent with DACA, no income", md(status="DACA"), m)
add("md", "parent with TPS, no income", md(status="TPS"), m)
add("md", "NEIGHBOR citizen parent, pension $400", md({"taxable_private_pension_income": 4800}), m)
add("md", "NEIGHBOR citizen parent, no income", md(), m)
mixed = lambda second: {"child": {"age": 4, "person_id": 2, "parent_1_id": 1}, "second": {"age": 8, "person_id": 3, "parent_1_id": 1, "immigration_status": second}}
work = {"employment_income_before_lsr": 13000, "weekly_hours_worked_before_lsr": 30}
add("md", "citizen parent works, citizen child 4, undocumented child 8, $400 of care", md(work, kids=mixed("UNDOCUMENTED"), cost=4800), m)
add("md", "the same with $200 of care", md(work, kids=mixed("UNDOCUMENTED"), cost=2400), m)
add("md", "NEIGHBOR two citizen children, $400 of care", md(work, kids=mixed("CITIZEN"), cost=4800), m)
# --- North Carolina
def nc(parent=None, child=None, spm=None):
    return home({"parent": {"age": 34, "person_id": 1, "is_mother": True, **(parent or {})}, "child": {"age": 8, "person_id": 2, "parent_1_id": 1, **(child or {})}}, "NC", spm=[spm] if spm else None)
c = ["nc_tanf", "nc_tanf_household_size"]
new = {"immigration_status": "LEGAL_PERMANENT_RESIDENT", "years_since_us_entry": 2}
add("nc", "parent and child permanent residents for two years", nc(new, new), c)
add("nc", "recent parent, citizen child", nc(new), c)
add("nc", "NEIGHBOR permanent residents for six years", nc({**new, "years_since_us_entry": 6}, {**new, "years_since_us_entry": 6}), c)
add("nc", "wages of $4,800 (six months of $800)", nc({"employment_income_before_lsr": 4800}), c)
add("nc", "wages of $12,000 (six months of $2,000)", nc({"employment_income_before_lsr": 12000}), c)
add("nc", "wages entered by month, $2,000 to June", nc({"employment_income_before_lsr": monthly(1, 6, 2000)}), c)
add("nc", "support of $120 a month, enrolled from July", nc({"child_support_received": 1440}, spm={"is_tanf_enrolled": monthly(7, 12, True, False)}), c)
add("nc", "NEIGHBOR no income", nc(), c)
# --- Arizona
def az(parent=None, child=None, spm=None):
    return home({"parent": {"age": 34, "person_id": 1, "is_mother": True, "own_children_in_household": 1, "pre_subsidy_rent": 7200, **(parent or {})}, "child": {"age": 8, "person_id": 2, "parent_1_id": 1, **(child or {})}}, "AZ", spm=[spm] if spm else None)
a = ["az_tanf", "az_tanf_payment_standard", "ssi"]
add("az", "parent on SSI ($800 entered) and child", az({"ssi": 9600}), a)
add("az", "parent whom the model gives SSI", az({"is_disabled": True, "meets_ssi_disability_criteria": True}), a)
add("az", "NEIGHBOR parent without SSI", az(), a)
add("az", "ONE PERSON child-only grant", az(child={"az_tanf_child_only_applicant": monthly(1, 12, True)}), a)
# --- Kentucky
def ky(pay=None):
    return home({"parent": {"age": 34, "person_id": 1, "is_mother": True, **({"tanf_gross_earned_income": pay} if pay else {})}, "child": {"age": 5, "person_id": 2, "parent_1_id": 1}}, "KY")
k = ["ky_ktap", "ky_ktap_countable_income"]
add("ky", "$720 a month from July", ky(monthly(7, 12, 720)), k)
lost = monthly(1, 12, 720); lost.update({f"{Y}-0{x}": 0 for x in (4, 5, 6)})
add("ky", "$720 January to March and from July", ky(lost), k)
add("ky", "NEIGHBOR $720 every month", ky(monthly(1, 12, 720)), k)
add("ky", "NEIGHBOR no wages", ky(), k)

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
