"""Named homes on main and on the change, and the Python tests near the change."""
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
if len(sys.argv) < 2:
    from chk_lib import BASE, HERE, OUT, REPO, git, run_all, worktree

    worktree(BASE)
    T = "policyengine_us/tests/policy/baseline/gov/"
    near = git("grep", "-lE", "is_acp_eligible|is_lifeline_eligible|part_d_lis_deemed|head_start_qualifying_months|school_meal_categorical|ny_heap|hi_liheap|pell_grant_simplified", "HEAD", "--", "policyengine_us/tests/**/*.py").split()
    near = [n.split(":", 1)[1] for n in near if "/code_health/" not in n]
    print(near)
    codes = run_all([("cases-main", BASE, HERE / "chk_cases.py", ["go"]), ("cases-new", REPO, HERE / "chk_cases.py", ["go"]),
                     ("near-python", REPO, HERE / "chk_tests.py", ["pytest", *[REPO / n for n in near]])], 3)
    a, b = [(OUT / f"cases-{x}.log").read_text().splitlines() for x in ("main", "new")]
    print("\n".join(f"{'  ' if x == y else '* '}{x}" + ("" if x == y else f"\n    -> {y.split('|', 1)[-1]}") for x, y in zip(a[1:], b[1:])))
    print(len(a), len(b), "\n", (OUT / "near-python.log").read_text()[-1500:])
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


JUNE, NOV, DEC, JULDEC, FEBDEC, JAN = [6], list(range(1, 12)), [12], list(range(7, 13)), list(range(2, 13)), [1]
old = dict(age=70, employment_income=60_000, medicare_part_d_enrolled=True)
for label, months in (("none", []), ("June", JUNE), ("Jan-Nov", NOV), ("Dec", DEC)):
    run(f"Ohio 70, $60,000 wages, 2031, MSP {label}", 2031, [old], dict(state_code="OH"), flags=[("msp_eligible", months)], outputs=["part_d_lis_deemed_eligible", "part_d_lis"])
for year in (2026, 2027, 2028):
    run(f"California 70, $14,000 Social Security, $50,000 bank, {year}", year, [dict(age=70, social_security_retirement=14_000, bank_account_assets=50_000, medicare_part_d_enrolled=True)],
        dict(state_code="CA"), outputs=[f"msp_eligible@{year}-06", f"msp_eligible@{year}-12", "part_d_lis_deemed_eligible", "part_d_lis", "household_net_income"])
for wages in (1_500, 2_200, 2_400):
    run(f"Hawaii disabled student 20 with a parent on $120,000, wages ${wages} a month, nothing else entered", 2026,
        [dict(age=20, employment_income=wages * 12, is_disabled=True, is_full_time_student=True, is_full_time_college_student=True, alone=True), dict(age=50, employment_income=120_000)],
        dict(state_code="HI", county="HONOLULU_COUNTY_HI"), dict(gas_expense=900, heating_type="NATURAL_GAS"),
        outputs=[f"ssi@2026-{m:02d}" for m in (1, 5, 6, 7, 12)] + ["ssi", "hi_liheap_eligible", "hi_liheap"])
for label, months in (("none", []), ("June", JUNE), ("Jan-Nov", NOV), ("July-Dec", JULDEC), ("Dec", DEC)):
    run(f"Hawaii 40, $24,000, SSI reported {label}", 2026, [dict(age=40, employment_income=24_000)], dict(state_code="HI", county="HONOLULU_COUNTY_HI"), dict(gas_expense=900, heating_type="NATURAL_GAS"),
        flags=[("receives_ssi", months)], outputs=["hi_liheap_eligible", "hi_liheap_disabled_member", "hi_liheap"])
for label, months in (("none", []), ("Jan", JAN), ("Feb-Dec", FEBDEC), ("Jan-Nov", NOV), ("Dec", DEC)):
    run(f"New York 40, $45,000, SSI reported {label}", 2026, [dict(age=40, employment_income=45_000)], dict(state_code="NY"), dict(gas_expense=900, heating_type="NATURAL_GAS"),
        flags=[("receives_ssi", months)], outputs=["ny_heap_categorically_eligible", "ny_heap"])
one = dict(age=40, employment_income=90_000)
fuel = dict(gas_expense=900, heating_type="NATURAL_GAS", pre_subsidy_electricity_expense=1_200, phone_cost=600, broadband_cost=600)
for state, year, output in (("AZ", 2025, "az_property_tax_credit"), ("DC", 2026, "dc_disabled_exclusion_subtraction"), ("DC", 2026, "dc_liheap_eligible"), ("CT", 2026, "ct_ceap_categorically_eligible"),
                            ("ID", 2026, "id_liheap_income_eligible"), ("IN", 2026, "in_eap"), ("LA", 2026, "la_liheap_matrix_amount"), ("NM", 2026, "nm_liheap"), ("IL", 2026, "il_ihwap_categorically_eligible"),
                            ("CA", 2026, "ca_care"), ("CA", 2022, "is_ca_cvrp_increased_rebate_eligible"), ("TX", 2026, "lifeline"), ("TX", 2022, "acp")):
    who = dict(one, employment_income=dict(AZ=1_500, IN=20_000, NM=15_000, LA=20_000).get(state, 90_000), is_permanently_and_totally_disabled=True, rent=9_600, is_blind=state == "NM")
    for label, months in (("none", []), ("June", JUNE), ("Jan-Nov", NOV), ("Dec", DEC), ("all", list(range(1, 13)))):
        run(f"{state} {year} SSI reported {label}", year, [who], dict(state_code=state), fuel, flags=[("receives_ssi", months)], outputs=[output])
for flag in ("receives_snap", "receives_tanf", "receives_wic"):
    run(f"California 2026, {flag} June", 2026, [one], dict(state_code="CA"), fuel, flags=[(flag, JUNE)], outputs=["ca_care", "lifeline"])
    run(f"Texas tribal land 2022, {flag} June", 2022, [one], dict(state_code="TX", is_on_tribal_land=True), fuel, flags=[(flag, JUNE)], outputs=["lifeline", "acp"])
run("Oklahoma 40, $10,000, in prison January to June", 2026, [dict(age=40, employment_income=10_000)], dict(state_code="OK"), flags=[("is_incarcerated", [1, 2, 3, 4, 5, 6])], outputs=["ok_stc_exemptions", "ok_stc"])
run("Pell 2023 student 20 with $1,000 wages, SSI June", 2023, [dict(age=20, employment_income=1_000, is_full_time_college_student=True)], dict(state_code="TX"), flags=[("receives_ssi", JUNE)], outputs=["pell_grant_simplified_formula_applies", "pell_grant"])
