"""One-line breaks: (file, original text, broken text, tests to run)."""
BREAKS = {
    'spouse row recomputed per caller': (
        'gov/ssa/ssi/eligibility/resources/deemed/_ssi_spouses.py',
        'return person("ssi_co_resident_spouse_index", period.this_year)',
        "return _ssi_established_spouse_indices(person, period.this_year, person('co_resident_parent_1_index', period.this_year), person('co_resident_parent_2_index', period.this_year))",
        'share_the_relationship',
    ),
    'marriage recomputed per caller': (
        'gov/ssa/ssi/eligibility/resources/deemed/_ssi_spouses.py',
        'return person(name, period.this_year)',
        'return _ssi_established_marriage(person, period.this_year, co_resident=co_resident)',
        'share_the_relationship',
    ),
    'parent rows recomputed per caller': (
        'household/demographic/person/_parent_links.py',
        '    year = period.this_year\n    return (\n',
        '    year = period.this_year\n    return _parent_indices(person, year, person.household)\n    return (\n',
        'share_the_relationship',
    ),
    'allocations resolved for everyone': (
        'gov/ssa/ssi/eligibility/income/deemed/from_ineligible_parent/_ssi_parental_child_allocation_scope.py',
        'own = np.flatnonzero(recipients)',
        'own = np.arange(person.count)',
        'allocations',
    ),
    'allocations calculated with no recipient': (
        'gov/ssa/ssi/eligibility/income/deemed/from_ineligible_parent/_ssi_parental_child_allocation_scope.py',
        'if not own.size:',
        'if False:',
        'allocations',
    ),
    'sibling student earnings recomputed': (
        'gov/ssa/ssi/eligibility/income/deemed/ssi_ineligible_child_allocation_monthly.py',
        'lambda month: person("ssi_student_earned_income", month)',
        'lambda month: __import__("policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion", fromlist=["x"]).ssi_student_earnings(person, month, parameters, ssi_earned_in_month(person, month))',
        'share_the_relationship',
    ),
    'spouse student earnings recomputed': (
        'gov/ssa/ssi/eligibility/income/deemed/from_ineligible_spouse/ssi_earned_income_deemed_from_ineligible_spouse_monthly.py',
        'lambda month: person("ssi_ineligible_spouse_student_earned_income", month)',
        'lambda month: min_(person("ssi_student_earned_income", month)[np.maximum(person("ssi_co_resident_spouse_index", month.this_year), 0)], ineligible_spouse_income_after_support(person, month)[1])',
        'share_the_relationship',
    ),
    'parent student earnings recomputed': (
        'gov/ssa/ssi/eligibility/income/deemed/from_ineligible_parent/_ssi_parental_deemed_income.py',
        'return person("ssi_student_earned_income", month)',
        'return ssi_student_earnings(person, month, parameters, _earned_for(month))',
        'share_the_relationship',
    ),
    'Medicaid parent student earnings recomputed': (
        'gov/hhs/medicaid/income/deemed/from_ineligible_parent/medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly.py',
        'lambda month: parent_total(person("ssi_student_earned_income", month)),',
        'lambda month: parent_total(__import__("policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion", fromlist=["x"]).ssi_student_earnings(person, month, parameters, ssi_earned_in_month(person, month))),',
        'share_the_relationship',
    ),
    'Virginia Medicaid parent student earnings recomputed': (
        'gov/hhs/medicaid/income/deemed/from_ineligible_parent/medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly.py',
        'rows, person("ssi_student_earned_income", month)',
        'rows, __import__("policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion", fromlist=["x"]).ssi_student_earnings(person, month, parameters, ssi_earned_in_month(person, month))',
        'share_the_relationship',
    ),
    'supplement Medicaid read with no candidate': (
        'gov/ssa/ssi/_ssi_state_supplement.py',
        'if not np.any(candidate):',
        'if False:',
        'multiply or supplements',
    ),
    'KS reads Medicaid directly': (
        'gov/states/ks/kdhe/sspp/ks_sspp_eligible.py',
        'supplement_medicaid_enrolled(person, period, candidate, "KS")',
        'candidate & person("medicaid_enrolled_for_ssi_state_supplement", period.this_year)',
        'supplements',
    ),
    'UT reads Medicaid directly': (
        'gov/states/ut/dhhs/ssp/ut_dhhs_ssp_eligible.py',
        'supplement_medicaid_enrolled(person, period, candidate, "UT")',
        'candidate & person("medicaid_enrolled_for_ssi_state_supplement", period.this_year)',
        'multiply or supplements',
    ),
    'IN SAPN reads Medicaid directly': (
        'gov/states/in/fssa/ssp/in_ssp_sapn_eligible.py',
        'supplement_medicaid_enrolled(person, period, candidate, "IN")',
        'candidate & person("medicaid_enrolled_for_ssi_state_supplement", period.this_year)',
        'supplements',
    ),
    'IN RCAP reads Medicaid directly': (
        'gov/states/in/fssa/ssp/in_ssp_rcap_eligible.py',
        'person, period, candidate & ~receives_ssi, "IN"\n        )',
        'person, period, candidate & ~receives_ssi, "IN"\n        ) | (candidate & person("medicaid_enrolled_for_ssi_state_supplement", period.this_year))',
        'supplements',
    ),
    'OH reads Medicaid directly': (
        'gov/states/oh/dbh/rss/oh_rss_eligible.py',
        'person, period, candidate & ~state_supplement_only, "OH"\n        )',
        'person, period, candidate & ~state_supplement_only, "OH"\n        ) | (candidate & person("medicaid_enrolled_for_ssi_state_supplement", period.this_year))',
        'supplements',
    ),
}
