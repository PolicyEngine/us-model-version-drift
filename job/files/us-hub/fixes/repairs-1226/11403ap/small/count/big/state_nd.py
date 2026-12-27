"""What is North Dakota's own in the count. Another state gets a file like this one, a law_<state>.py, a check_table_<state>.py and an anchors_<state>.py,
and COUNT_STATE=<state> picks them (see state_module in sweep_homes.py)."""
import law_nd as law

STATE, GRANT = "ND", "nd_tanf"
EXTRA = ["nd_tanf_standard_of_need", "nd_tanf_countable_income"]  # saved for January and April beside the grant
MONTHLY = {"ssi", "nd_tanf_excluded_child_support", "nd_tanf_is_full_time_student", "nd_tanf_expected_to_finish_school_before_19", "nd_tanf_work_child_care_expenses", "nd_ccap", "nd_tanf_minor_caretaker_may_live_apart", "is_tanf_enrolled"}
EXCLUDED = "nd_tanf_excluded_child_support"  # where support that an agency keeps is entered


def person_entries(q, how):
    """The state's own entries for one person. Every person gets every one of them (policyengine-core#810)."""
    student = bool(q.get("student") and how["student"])
    return {EXCLUDED: 0, "nd_tanf_is_full_time_student": 5 <= q["age"] < 18 or student, "nd_tanf_expected_to_finish_school_before_19": student}


def unit_entries(home):
    return {"nd_tanf_work_child_care_expenses": (home.get("care") or {}).get("amount", 0), "nd_ccap": 0, "is_tanf_enrolled": bool(home.get("enrolled"))}


FILE = dict(support="nd_tanf_child_support_received", unearned="nd_tanf_gross_unearned_income", pupil="nd_tanf_is_full_time_student", care_aid="nd_ccap")  # the file's columns for tally_file.py
