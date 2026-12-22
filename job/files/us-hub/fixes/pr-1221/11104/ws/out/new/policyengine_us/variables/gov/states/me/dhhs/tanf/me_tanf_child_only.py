from policyengine_us.model_api import *


class me_tanf_child_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maine TANF child-only assistance unit"
    definition_period = MONTH
    reference = (
        # 10-144 C.M.R. Ch. 331, Ch. II, Section A(2)
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=2",
        # Sections C.1 and E.2
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500830404BOS",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        # The child-only rates apply once an adult leaves the unit and no
        # adult remains. When a child leaves, the adult rates still apply.
        p = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        person = spm_unit.members
        year = period.this_year
        full_time_secondary = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        age_limit = where(full_time_secondary, p.student, p.non_student)
        adult = person("age", year) >= age_limit
        member = person("me_tanf_is_assistance_unit_member", period)
        return spm_unit.any(adult & ~member) & ~spm_unit.any(adult & member)
