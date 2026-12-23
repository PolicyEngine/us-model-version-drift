"""Named homes on main and on the change, and the Python tests near the change."""
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
if len(sys.argv) < 2:
    from chk_lib import BASE, HERE, OUT, REPO, git, run_all, worktree

    worktree(BASE)
    codes = run_all([("more-main", BASE, HERE / "chk_more.py", ["go"]), ("more-new", REPO, HERE / "chk_more.py", ["go"])], 2)
    a, b = [(OUT / f"more-{x}.log").read_text().splitlines() for x in ("main", "new")]
    print("\n".join(f"{'  ' if x == y else '* '}{x}" + ("" if x == y else f"\n    -> {y.split('|', 1)[-1]}") for x, y in zip(a[1:], b[1:])))
    print(len(a), len(b))
    sys.exit()
import numpy as np
import policyengine_us
from policyengine_us import Simulation

print(policyengine_us.__file__)


def run(title, year, people, home=None, unit=None, flags=(), outputs=()):
    """people: list of inputs. flags: (variable, months true)."""
    names = [f"p{i}" for i in range(len(people))]
    y = lambda d: {k: v if isinstance(v, dict) else {str(year): v} for k, v in d.items()}
    adults = [n for n, p in zip(names, people) if p["age"] >= 18 and not p.get("alone")]
    marital = {"m": {"members": adults[:2]}} if adults else {}
    for n in names:
        if n not in adults[:2]:
            marital["m" + n] = {"members": [n]}
    s = dict(people={n: y({k: v for k, v in p.items() if k != "alone"}) for n, p in zip(names, people)}, tax_units={"t": {"members": names}}, families={"f": {"members": names}},
             spm_units={"s": {"members": names, **y(unit or {})}}, marital_units=marital, households={"h": {"members": names, **y(home or {})}})
    sim = Simulation(situation=s)
    for name, months in flags:
        count = sim.populations[sim.tax_benefit_system.get_variable(name).entity.key].count
        for m in range(1, 13):
            sim.set_input(name, f"{year}-{m:02d}", np.arange(count) == 0 if m in months else np.zeros(count, bool))
    got = []
    for o in outputs:
        name, period = (o.split("@") + [str(year)])[:2]
        try:
            got.append(f"{o}={np.round(np.asarray(sim.calculate(name, period)).astype(float), 2).tolist()}")
        except Exception as error:
            got.append(f"{o}: {type(error).__name__} {str(error)[:80]}")
    print(title, "|", "; ".join(got), flush=True)



for take in (True, False):
    for bank in (2_000, 50_000):
        run(f"California 70, $14,000 Social Security, ${bank} bank, 2027, takes up Medi-Cal {take}", 2027,
            [dict(age=70, social_security_retirement=14_000, bank_account_assets=bank, medicare_part_d_enrolled=True, takes_up_medicaid_if_eligible=take)], dict(state_code="CA"),
            outputs=["msp_eligible@2027-06", "msp_eligible@2027-07", "medicaid_enrolled", "part_d_lis_deemed_eligible", "part_d_lis"])
for wages in (900, 2_000, 2_400, 2_800):
    run(f"Hawaii blind student 20 alone, wages ${wages} a month, all inputs the same all year", 2026,
        [dict(age=20, employment_income=wages * 12, is_blind=True, is_full_time_student=True, is_full_time_college_student=True, bank_account_assets=0)],
        dict(state_code="HI", county="HONOLULU_COUNTY_HI"), dict(gas_expense=900, heating_type="NATURAL_GAS"),
        outputs=[f"ssi@2026-{m:02d}" for m in (1, 4, 5, 6, 12)] + ["hi_liheap_disabled_member", "hi_liheap_eligible", "hi_liheap"])
    run(f"New York blind student 20 alone, wages ${wages} a month, all inputs the same all year", 2026,
        [dict(age=20, employment_income=wages * 12, is_blind=True, is_full_time_student=True, is_full_time_college_student=True, bank_account_assets=0)],
        dict(state_code="NY"), dict(gas_expense=900, heating_type="NATURAL_GAS"), outputs=["ssi@2026-01", "ssi@2026-06", "ny_heap_categorically_eligible", "ny_heap"])
year = "2026"
for label, given in (("yearly answer", {"2026": True}), ("December of the year before", {"2025-12": True}), ("January only entered", {"2026-01": True}), ("June only entered, held after", {"2026-06": True}), ("December entered", {"2026-12": True})):
    run(f"Arizona renter, SSI entered as: {label}", 2026, [dict(age=40, employment_income=1_500, rent=9_600, receives_ssi=given)], dict(state_code="AZ"), outputs=["az_property_tax_credit"])
    run(f"Hawaii 40, SSI entered as: {label}", 2026, [dict(age=40, employment_income=24_000, receives_ssi=given)], dict(state_code="HI", county="HONOLULU_COUNTY_HI"), dict(gas_expense=900, heating_type="NATURAL_GAS"), outputs=["hi_liheap"])
from policyengine_us.model_api import *
from policyengine_core.reforms import Reform


def situation(state, **person):
    return dict(people={"a": {"age": {year: 40}, "employment_income": {year: 90_000}, **person}}, spm_units={"s": {"members": ["a"], "phone_cost": {year: 600}}}, households={"h": {"members": ["a"], "state_code": {year: state}}})


class receives_ssi(Variable):
    value_type = bool
    entity = Person
    label = "SSI receipt a reform works out"
    definition_period = MONTH

    def formula(person, period, parameters):
        return person("age", period) >= 40


class reform(Reform):
    def apply(self):
        self.update_variable(receives_ssi)


for title, extra in (("no reform", {}), ("a reform that works out SSI receipt", dict(reform=reform))):
    try:
        sim = Simulation(situation=situation("TX"), **extra)
        print(title, "|", [(n, float(sim.calculate(n, 2026)[0])) for n in ("is_lifeline_eligible", "lifeline")], flush=True)
    except Exception as error:
        print(title, "|", type(error).__name__, str(error)[:200], flush=True)
