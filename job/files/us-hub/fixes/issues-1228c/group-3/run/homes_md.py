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
work = {"employment_income_before_lsr": 13000, "weekly_hours_worked_before_lsr": 30, "hours_worked_last_week": 30}
add("md", "citizen parent works, citizen child 4, undocumented child 8, $400 of care", md(work, kids=mixed("UNDOCUMENTED"), cost=4800), m)
add("md", "the same with $200 of care", md(work, kids=mixed("UNDOCUMENTED"), cost=2400), m)
add("md", "BY LAW size: citizen parent works, citizen child 4 only, $200 of care", md(work, cost=2400), m)
add("md", "NEIGHBOR two citizen children, $400 of care", md(work, kids=mixed("CITIZEN"), cost=4800), m)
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
