"""Trial repairs on a copy of main: program -> [(file, old text, new text)]."""
S = "policyengine_us/variables/gov/states/"
LINKS = "from policyengine_us.variables.household.demographic.person._parent_links import (\n    co_resident_parent_indices,\n"
SPOUSE = "from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (\n    _ssi_spouse_index,\n)\n"
P = {
    "dc_ccsp": [
        (S + "dc/dhs/ccsp/eligibility/qualified_activity_or_need/dc_ccsp_caregiver.py", LINKS + "    has_parent_ids,\n)\n", LINKS + "    group_member_indices,\n    has_parent_ids,\n    linked_child_count,\n)\n" + SPOUSE),
        (S + "dc/dhs/ccsp/eligibility/qualified_activity_or_need/dc_ccsp_caregiver.py", "        use_proxy = ~person.spm_unit.any(child)", '''        # A linked parent's spouse at home, and an adult whose own child count only the
        # child with an empty second id can fill.
        year = period.this_year
        spouse = _ssi_spouse_index(person, year)
        linked = linked | ((spouse >= 0) & linked[np.maximum(spouse, 0)])
        has_room = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
        age = person("age", year)
        unnamed = ~has_parent_ids(person, year)
        rows = np.arange(person.count)
        others = np.zeros(person.count)
        for member in group_member_indices(person.spm_unit):
            others += (member >= 0) & (member != rows) & unnamed[member] & (age - age[member] >= 12)
        unfilled = person("own_children_in_household", year) - linked_child_count(person, year)
        linked = linked | ((unfilled > others) & person.spm_unit.any(found & has_room))

        use_proxy = ~person.spm_unit.any(child)'''),
    ],
    "va_tanf": [
        (S + "va/dss/tanf/eligibility/va_tanf_is_dependent_child.py", LINKS + ")\n", LINKS + "    has_parent_ids,\n    possible_parent,\n)\n"),
        (S + "va/dss/tanf/eligibility/va_tanf_is_dependent_child.py", "        relative = related & caretaker\n", '''        # Somebody in the unit who reports an own child whom no id names.
        reporter = caretaker & possible_parent(person, year)
        with_parent = with_parent | (
            ~has_parent_ids(person, year) & (person.spm_unit.sum(reporter) > reporter)
        )
        relative = related & caretaker
'''),
    ],
    "nd_tanf": [
        (S + "nd/dhs/tanf/eligibility/nd_tanf_meets_deprivation_requirement.py", "        unclear = person.tax_unit.any(support | other_parent) | (~adults & several)", '''        # A caretaker who reports fewer own children than the return has isn't the
        # parent of each of them.
        own = person("own_children_in_household", year)
        fewer = is_caretaker & (own > 0) & (own < person.tax_unit.sum(without_ids))
        other_parent = other_parent | fewer
        unclear = person.tax_unit.any(support | other_parent) | (~adults & several)'''),
    ],
    "in_ssp_rcap": [
        (S + "in/fssa/ssp/in_ssp_rcap_eligible.py", "        lives_with_spouse = spouse >= 0\n", '''        # The head and spouse of one return whose marital units are apart.
        files = person("is_tax_unit_head_or_spouse", year)
        rows = np.arange(person.count)
        pair = files & (person.tax_unit.sum(files) == 2) & person("is_ssi_married_and_co_resident", year)
        other = where(pair, person.tax_unit.sum(where(files, rows, 0)) - rows, -1).astype(int)
        spouse = where(spouse >= 0, spouse, other)
        lives_with_spouse = spouse >= 0
'''),
    ],
}


def apply(prog, tree):
    for path, old, new in P[prog]:
        text = open(f"{tree}/{path}").read()
        assert text.count(old) == 1, (path, text.count(old), old[:80])
        open(f"{tree}/{path}", "w").write(text.replace(old, new))
