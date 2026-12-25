"""Monthly Reach Up grants with main's two rules and with the changed rules."""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from policyengine_core.reforms import Reform
from policyengine_us import Simulation

from main_vt_eligible import vt_reach_up_eligible
from main_vt_earned import vt_reach_up_countable_earned_income_person


class main_rules(Reform):
    def apply(self):
        self.replace_variable(vt_reach_up_eligible)
        self.replace_variable(vt_reach_up_countable_earned_income_person)


RENT = {"pre_subsidy_rent": 3_696}
STUDENT = {"is_in_secondary_school": True, "is_full_time_student": True}
NO_SCHOOL = {"is_in_secondary_school": False, "is_full_time_student": False}
MOTHER = {"age": 17, "person_id": 3, "employment_income_before_lsr": 9_600, **STUDENT}
FATHER = {"age": 19, "person_id": 4, **RENT}
INFANT = {"age": 1, "person_id": 5, "parent_1_id": 3, "parent_2_id": 4}
COLLEGE = {"age": 30, "is_part_time_college_student": True, "employment_income_before_lsr": 9_600}


def student(age, wages=14_400, **more):
    return {"age": age, "person_id": 2, "parent_1_id": 1, "employment_income_before_lsr": wages, **STUDENT, **more}


PARENT = {"age": 45, "person_id": 1, **RENT}
CASES = [
    ("Parent, full-time student of 15, $1,200 wages", 2026, ["2026-01"], [[PARENT, student(15)]]),
    ("The same in September 2023", 2023, ["2023-09"], [[PARENT, student(15)]]),
    ("Parent, full-time student of 20, $1,200 wages", 2026, ["2026-01"], [[PARENT, student(20)]]),
    ("Parent, full-time student of 20, no wages, December 2023", 2023, ["2023-12"], [[PARENT, student(20, 0)]]),
    ("Parent, full-time student of 20, no wages, January 2024", 2024, ["2024-01"], [[PARENT, student(20, 0)]]),
    ("Parent, child out of school, 18 in June", 2026, ["2026-05", "2026-06", "2026-07"], [[PARENT, {"age": 18, "person_id": 2, "parent_1_id": 1, "monthly_age": {"2026-05": 17.9167, "2026-06": 18, "2026-07": 18.0833}, **NO_SCHOOL}]]),
    ("Parent, secondary student of 18, full time not entered, no wages", 2026, ["2026-01"], [[PARENT, {"age": 18, "person_id": 2, "parent_1_id": 1, "is_in_secondary_school": True}]]),
    ("Mother 17 with $800, father 19, child 1, IDs", 2026, ["2026-01"], [[MOTHER, FATHER, INFANT]]),
    ("Mother 17 with $800, her own mother, child 1, IDs", 2026, ["2026-01"], [[{"age": 42, "person_id": 8, **RENT}, {**MOTHER, "parent_1_id": 8}, {"age": 1, "person_id": 5, "parent_1_id": 3}]]),
    ("Mother 17 with $800, father 19, child 1, nothing about parents", 2026, ["2026-01"], [[{k: v for k, v in MOTHER.items() if k != "person_id"}, {"age": 19, **RENT}, {"age": 1}]]),
    ("Grandmother 60, child 8, absent parents' IDs", 2026, ["2026-01"], [[{"age": 60, "person_id": 1, **RENT}, {"age": 8, "person_id": 2, "parent_1_id": 6, "parent_2_id": 7}]]),
    ("Student mother 30 with $800, father 35, child 8", 2026, ["2026-01"], [[COLLEGE, {"age": 35, **RENT}, {"age": 8}]]),
    ("The same beside a family whose child has a monthly age", 2026, ["2026-01"], [[{"age": 36, **RENT}, {"age": 10, "monthly_age": {"2026-01": 10.5}}], [COLLEGE, {"age": 35, **RENT}, {"age": 8}]]),
]


def situation(families):
    people, groups = {}, {name: {} for name in ("marital_units", "tax_units", "spm_units", "households")}
    for number, family in enumerate(families):
        names = [f"person_{number}_{place}" for place in range(len(family))]
        people.update(zip(names, (dict(person) for person in family)))
        for name in names:
            groups["marital_units"][name] = {"members": [name]}
        groups["tax_units"][f"tax_{number}"] = {"members": names}
        groups["spm_units"][f"unit_{number}"] = {"members": names, "spm_unit_cash_assets": 0}
        groups["households"][f"home_{number}"] = {"members": names, "state_code": "VT", "county": "WASHINGTON_COUNTY_VT"}
    return {"people": people, **groups}


failed = 0
for label, year, months, families in CASES:
    for rules, reform in (("main", main_rules), ("changed", None)):
        try:
            simulation = Simulation(situation=situation(families), default_input_period=year, **({"reform": reform} if reform else {}))
            grants = {month: [round(float(x), 2) for x in simulation.calculate("vt_reach_up", month)] for month in months}
            wages = [round(float(x), 2) for x in simulation.calculate("vt_reach_up_countable_earned_income_person", months[0])]
            print(f"{label} | {rules} | {grants} | countable wages {wages}", flush=True)
        except Exception:
            failed = 1
            print(f"{label} | {rules} | error", flush=True)
            traceback.print_exc()
sys.exit(failed)
