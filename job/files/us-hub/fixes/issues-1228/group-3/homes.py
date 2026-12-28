"""Eight older rules on today's main: each home in a simulation of its own. Prints one line a home."""
import json, os, pathlib, runpy, subprocess, sys, time

SHA = "d2855957acefa7a3fed07973c14f4ab6a887eeb6"
TREE = "/w/change-tree"


def outer():
    core = next(p for p in sys.path if "/runtime/core-" in p)
    subprocess.run(["git", "init", "-q", TREE], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", SHA]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", TREE, "checkout", "-q", "FETCH_HEAD"], check=True)
    print("commit", subprocess.run(["git", "-C", TREE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), "core", core.split("/")[-1], flush=True)
    me = str(pathlib.Path(__file__).resolve())
    code = f"import os, sys, runpy\nsys.path[:0] = [{core!r}, {TREE!r}]\nos.chdir({TREE!r})\nrunpy.run_path({me!r}, run_name='inner')"
    sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)


def months(year, value):
    return {f"{year}-{m:02d}": value for m in range(1, 13)}


def home(year, state, people, tax_units=None, spm_units=None, marital_units=None, household=None):
    """People without a year in an entry get it for the home's year. The default is one unit of each kind."""
    names = list(people)

    def dated(entries):
        return {k: v if isinstance(v, (dict, list)) else {str(year): v} for k, v in entries.items()}

    def units(given, word):
        given = given or {word: {}}
        return {k: {"members": v.get("members", names), **dated({a: b for a, b in v.items() if a != "members"})} for k, v in given.items()}

    return {
        "people": {n: dated(p) for n, p in people.items()},
        "tax_units": units(tax_units, "tax_unit"),
        "spm_units": units(spm_units, "spm_unit"),
        "families": {"family": {"members": names}},
        "marital_units": marital_units or {f"alone {n}": {"members": [n]} for n in names},
        "households": {"household": {"members": names, **dated({"state_code": state, **(household or {})})}},
    }


def homes():
    H = {}
    # 1. SNAP time limit, pupil of 18
    for label, parent in (("parent works 30 hours for $18,000", dict(age=45, employment_income=18_000, weekly_hours_worked_before_lsr=30)),
                          ("parent studies, no wages", dict(age=40, is_full_time_college_student=True))):
        for variant in ("main", "pupil exempt", "pupil of 17"):
            pupil = dict(age=17 if variant == "pupil of 17" else 18, is_in_secondary_school=True, is_tax_unit_dependent=True)
            grown = dict(parent, is_tax_unit_head=True)
            if variant == "pupil exempt":
                pupil["is_snap_work_registration_exempt_non_age"] = months(2027, True)
                grown["is_snap_work_registration_exempt_non_age"] = months(2027, True)
            H[f"1 WI {label} | {variant}"] = (2027, home(2027, "WI", {"parent": grown, "pupil": pupil}),
                                            ["snap", "tanf", "meets_snap_work_requirements_person", "is_snap_abawd_exempt"])
    # 2. SNAP student rule, somebody else's child
    for label, wages, student in (("couple earns $24,000", 24_000, {}), ("couple without wages", 0, {}),
                                  ("couple earns $24,000, student earns $12,000 in 19 hours", 24_000, dict(employment_income=12_000, weekly_hours_worked_before_lsr=19)),
                                  ("couple earns $24,000, student earns $21,000 in 19 hours", 24_000, dict(employment_income=21_000, weekly_hours_worked_before_lsr=19)),
                                  ("couple without wages, student earns $21,000 in 19 hours", 0, dict(employment_income=21_000, weekly_hours_worked_before_lsr=19))):
        for variant in ("main", "student left out", "student on the couple's return"):
            on = variant == "student on the couple's return"
            people = {"mother": dict(age=43, is_tax_unit_head=True, employment_income=wages, weekly_hours_worked_before_lsr=40 if wages else 0),
                      "father": dict(age=45, is_tax_unit_spouse=True), "child": dict(age=4, is_tax_unit_dependent=True),
                      "student": dict(age=20, is_full_time_college_student=True, **student, **(dict(is_tax_unit_dependent=True) if on else dict(is_tax_unit_head=True)))}
            if variant == "student left out":
                for n in people:
                    people[n]["is_snap_ineligible_student"] = months(2027, n == "student")
            units = None if on else {"couple": {"members": ["mother", "father", "child"]}, "student's return": {"members": ["student"]}}
            H[f"2 AR {label} | {variant}"] = (2027, home(2027, "AR", people, units, marital_units={"m": {"members": ["mother", "father"]}, "c": {"members": ["child"]}, "s": {"members": ["student"]}}),
                                            ["snap", "tanf", "meets_snap_parent_exception", "is_snap_ineligible_student"])
    # 3. Indiana energy aid
    for year in (2026, 2027):
        for label, a, b in (("$30,000 and $24,000", 30_000, 24_000), ("$24,000 together", 14_000, 10_000)):
            H[f"3 IN {year} {label}"] = (year, home(year, "IN", {"one": dict(age=30, employment_income=a, is_tax_unit_head=True), "two": dict(age=30, employment_income=b, is_tax_unit_head=True)},
                {"t1": {"members": ["one"]}, "t2": {"members": ["two"]}},
                {"s1": {"members": ["one"], "heating_type": "NATURAL_GAS", "gas_expense": 1_000, "pre_subsidy_electricity_expense": 1_000}, "s2": {"members": ["two"], "heating_type": "NATURAL_GAS"}}),
                ["in_eap", "in_eap_income"])
    # 4. ConnectorCare
    for year in (2026, 2027):
        for age, kids in ((35, 1), (40, 1), (45, 1), (40, 2)):
            for variant in ("main", "Medicaid entered for the year"):
                if variant != "main" and (age, kids) != (40, 1):
                    continue
                parent = dict(age=age, employment_income=59_000, is_tax_unit_head=True)
                people = {"parent": parent, **{f"child{i}": dict(age=8 + i, is_tax_unit_dependent=True) for i in range(kids)}}
                if variant != "main":
                    for n in people:
                        people[n]["is_medicaid_eligible"] = True
                H[f"4 MA {year} parent of {age}, {kids} child(ren), $59,000 | {variant}"] = (year, home(year, "MA", people), ["ma_connector_care", "aca_ptc", "aca_ptc_slcsp", "is_aca_ptc_eligible"])
    # 5. Additional child tax credit of 2020
    for variant in ("main", "2019 earnings used"):
        parent = dict(age={"2019": 34, "2020": 35}, employment_income={"2019": 11_000, "2020": 1_750}, is_tax_unit_head={"2019": True, "2020": True})
        unit = {"tax_unit": {"actc_earned_income": 11_000}} if variant != "main" else None
        H[f"5 US 2020 parent, child of 5, $1,750 and $11,000 | {variant}"] = (2020, home(2020, "TX", {"parent": parent, "child": dict(age={"2019": 4, "2020": 5}, is_tax_unit_dependent={"2019": True, "2020": True})}, unit),
            ["refundable_ctc", "ctc", "actc_earned_income", "eitc_earned_income", "eitc"])
    # 6. D.C. relief
    for year in (2026, 2027):
        for bill in (2_000, 4_000):
            H[f"6 DC {year} owner of 70, $30,000 pension, enters ${bill:,}"] = (year, home(year, "DC", {"owner": dict(age=70, taxable_private_pension_income=30_000, real_estate_taxes=bill, is_tax_unit_head=True)}),
                ["dc_senior_disabled_property_tax_relief", "state_property_tax_credit", "household_net_income"])
    # 7. Pennsylvania rebate
    for year in (2025, 2026):
        for label, claimant, spouse in (("$41,000 and $2,000 of wages", dict(employment_income=41_000), dict(employment_income=2_000)),
                                        ("$6,000 of pension and $2,000 of wages", dict(taxable_private_pension_income=6_000), dict(employment_income=2_000))):
            for variant, ages, one in (("main", (64, 65), False), ("claimant is the older one", (65, 64), False), ("one joint return", (64, 65), True)):
                people = {"claimant": dict(age=ages[0], real_estate_taxes=2_000, is_tax_unit_head=True, **claimant), "spouse": dict(age=ages[1], **spouse, **(dict(is_tax_unit_spouse=True) if one else dict(is_tax_unit_head=True)))}
                H[f"7 PA {year} {label} | {variant}"] = (year, home(year, "PA", people, None if one else {"t1": {"members": ["claimant"]}, "t2": {"members": ["spouse"]}}, marital_units={"m": {"members": ["claimant", "spouse"]}}),
                    ["pa_property_tax_or_rent_rebate", "pa_property_tax_or_rent_rebate_income", "pa_property_tax_or_rent_rebate_eligible"])
    # 8. Georgia
    for year in (2025, 2026):
        for label, wages, interest in (("$50,000 wages, $5,000 bond interest", 50_000, 5_000), ("$50,000 wages, no interest", 50_000, 0)):
            person = dict(age=68, employment_income=wages, is_tax_unit_head=True)
            if interest:
                person.update(taxable_interest_income=interest, us_govt_interest_person=interest)
            H[f"8 GA {year} {label}"] = (year, home(year, "GA", {"filer": person}), ["ga_income_tax", "ga_agi", "ga_retirement_exclusion", "us_govt_interest", "adjusted_gross_income"])
    return H


def inner():
    import policyengine_core, policyengine_us
    from policyengine_us import Simulation
    print("pe-us", policyengine_us.__file__, "core", policyengine_core.__file__, flush=True)
    bad = 0
    for name, (year, situation, wanted) in homes().items():
        try:
            sim = Simulation(situation=situation)
            result = {}
            for v in wanted:
                monthly = sim.tax_benefit_system.variables[v].definition_period == "month"
                if monthly:
                    by = [sim.calculate(v, f"{year}-{m:02d}") for m in range(1, 13)]
                    total = sum(x.astype(float) for x in by)
                    result[v] = [round(float(x), 2) for x in total]
                    if v == "snap":
                        result["snap by month"] = [round(float(x[0]), 2) for x in by]
                else:
                    result[v] = [round(float(x), 2) for x in sim.calculate(v, year)]
            print("HOME", name, json.dumps(result), flush=True)
        except Exception as error:
            bad += 1
            print("HOME", name, "ERROR", type(error).__name__, str(error)[:300], flush=True)
    print("done,", bad, "errors")


if __name__ == "inner":
    inner()
elif __name__ == "__main__":
    outer()
