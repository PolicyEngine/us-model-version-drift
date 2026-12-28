"""Trial repairs on a copy of main: program -> [(file, old text, new text)]."""
S = "policyengine_us/variables/gov/states/"
LINKS = "from policyengine_us.variables.household.demographic.person._parent_links import (\n    co_resident_parent_indices,\n"
SPOUSE = "from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (\n    _ssi_spouse_index,\n)\n"
DC = S + "dc/dhs/ccsp/eligibility/qualified_activity_or_need/dc_ccsp_caregiver.py"
VA = S + "va/dss/tanf/eligibility/va_tanf_is_dependent_child.py"
AR = S + "ar/dhs/tea/_ar_tea_family.py"
IN = S + "in/fssa/ssp/in_ssp_rcap_eligible.py"
IA = S + "ia/hhs/cca/_application_family.py"
RELATED = '''def related_or_no_filer(person, year):
    # The flag is about the return. It says nothing in a unit where nobody files.
    return person("is_related_to_head_or_spouse", year) | nobody_files(person, year)


def nobody_files(person, year):
    return ~person.spm_unit.any(person("is_tax_unit_head_or_spouse", year))


'''
P = {
    "dc_ccsp": [
        (DC, LINKS + "    has_parent_ids,\n)\n", LINKS + "    group_member_indices,\n    has_parent_ids,\n    linked_child_count,\n)\n" + SPOUSE),
        (DC, "        use_proxy = ~person.spm_unit.any(child)", '''        # A linked parent's spouse at home, in one marital unit or with a separate
        # return for each, and an adult who reports an own child whom no id and
        # nobody else at home accounts for.
        year = period.this_year
        spouse = _ssi_spouse_index(person, year)
        status = person.tax_unit("filing_status", year)
        separate = (
            proxy
            & (status == status.possible_values.SEPARATE)
            & (person.marital_unit.nb_persons() == 1)
        )
        couple = separate & (person.spm_unit.sum(separate) == 2)
        linked = (
            linked
            | ((spouse >= 0) & linked[np.maximum(spouse, 0)])
            | (couple & person.spm_unit.any(linked & couple))
        )
        age = person("age", year)
        unnamed = ~has_parent_ids(person, year)
        rows = np.arange(person.count)
        others = np.zeros(person.count)
        for member in group_member_indices(person.spm_unit):
            others += (
                (member >= 0)
                & (member != rows)
                & unnamed[member]
                & (age - age[member] >= 12)
            )
        unfilled = person("own_children_in_household", year) - linked_child_count(
            person, year
        )
        linked = linked | ((unfilled > others) & person.spm_unit.any(found))

        use_proxy = ~person.spm_unit.any(child)'''),
    ],
    "va_tanf": [
        (VA, '        related = person("is_related_to_head_or_spouse", year)\n', '''        # The flag is about the return. It says nothing in a unit where nobody files.
        related = person("is_related_to_head_or_spouse", year) | ~person.spm_unit.any(
            person("is_tax_unit_head_or_spouse", year)
        )
'''),
    ],
    "ar_tea": [
        (AR, "    co_resident_parent_indices,\n    has_parent_ids,\n    is_parent_of_any,\n", "    co_resident_parent_indices,\n    group_member_indices,\n    has_parent_ids,\n    is_parent_of_any,\n    linked_child_count,\n"),
        (AR, "def adult_filer(person, period, age_limit):\n", RELATED + "def adult_filer(person, period, age_limit):\n"),
        (AR, '''    filer = person("is_tax_unit_head_or_spouse", year)
    adult = filer & (person("age_in_month", period) >= age_limit)
''', '''    filer = person("is_tax_unit_head_or_spouse", year)
    adult = (filer | nobody_files(person, year)) & (
        person("age_in_month", period) >= age_limit
    )
'''),
        (AR, '''        & ~filer
        & person("is_related_to_head_or_spouse", year)
        & (count_in_shared_units(person, on_return) > on_return)
''', '''        & ~filer
        & related_or_no_filer(person, year)
        & (count_in_shared_units(person, on_return) > on_return)
'''),
        (AR, '''        child
        & person("is_related_to_head_or_spouse", year)
        & ~lives_with_linked_parent(person, period)
''', '''        child
        & related_or_no_filer(person, year)
        & ~lives_with_linked_parent(person, period)
'''),
        (AR, "def parent_or_stepparent(person, period, age_limit):\n", '''def reports_a_named_child(person, period):
    """Whether someone has an own child whom only another parent's id can name.

    Nobody else without ids is at least 12 years younger, so the reported child is
    one whose ids leave this parent out.
    """
    year = period.this_year
    age = person("age", year)
    unnamed = ~has_parent_ids(person, year)
    rows = np.arange(person.count)
    others = np.zeros(person.count)
    for member in group_member_indices(person.spm_unit):
        others += (
            (member >= 0)
            & (member != rows)
            & unnamed[member]
            & (age - age[member] >= 12)
        )
    own = person("own_children_in_household", year) - linked_child_count(person, year)
    return own > others


def files_apart_from_spouse(person, period):
    """The two people of a unit who file separately and whose marital units are apart."""
    year = period.this_year
    status = person.tax_unit("filing_status", year)
    separate = (
        person("is_tax_unit_head_or_spouse", year)
        & (status == status.possible_values.SEPARATE)
        & (person.marital_unit.nb_persons() == 1)
    )
    return separate & (person.spm_unit.sum(separate) == 2)


def parent_or_stepparent(person, period, age_limit):
'''),
        (AR, '''            & (person.spm_unit.sum(without_ids) > without_ids)
        )
''', '''            & (person.spm_unit.sum(without_ids) > without_ids)
        )
        | (
            reports_a_named_child(person, period)
            & person.spm_unit.any(child & ~without_ids)
        )
'''),
        (AR, '''        person.marital_unit.any(parent) | (filer & person.tax_unit.any(parent & filer))
    ) & ~linked_to_filer''', '''        person.marital_unit.any(parent)
        | (filer & person.tax_unit.any(parent & filer))
        | (couple & person.spm_unit.any(parent & couple))
    ) & ~linked_to_filer'''),
        (AR, "    # The model can pair a parent with their own parent or grown child on a\n", "    couple = files_apart_from_spouse(person, period)\n    # The model can pair a parent with their own parent or grown child on a\n"),
    ],
    "nd_tanf": [
        (S + "nd/dhs/tanf/eligibility/nd_tanf_meets_deprivation_requirement.py", "        unclear = person.tax_unit.any(support | other_parent) | (~adults & several)", '''        # A caretaker who reports fewer own children than the return has isn't the
        # parent of each of them.
        own = person("own_children_in_household", year)
        fewer = is_caretaker & (own > 0) & (own < person.tax_unit.sum(without_ids))
        other_parent = other_parent | fewer
        unclear = person.tax_unit.any(support | other_parent) | (~adults & several)'''),
    ],
    "ia_cca": [
        (IA, "    is_tied = person.tax_unit.any(family) | has_child_here\n", '''    # Two people who file separately, each in a marital unit of their own, can be a
    # couple whose units are entered apart.
    status = person.tax_unit("filing_status", year)
    separate = (
        files
        & (status == status.possible_values.SEPARATE)
        & (person.marital_unit.nb_persons() == 1)
    )
    couple = separate & (unit.sum(separate) == 2)
    is_tied = (
        person.tax_unit.any(family)
        | has_child_here
        | (couple & unit.any(couple & family))
    )
'''),
    ],
    "in_ssp_rcap": [
        (IN, "from policyengine_us.model_api import *\n", "from policyengine_us.model_api import *\nfrom policyengine_us.tools.general import has_input_for_period\n"),
        (IN, "        lives_with_spouse = spouse >= 0\n", '''        # A couple whose marital units are entered apart, if a joint return or a
        # spouse on the return is entered or both file separately.
        files = person("is_tax_unit_head_or_spouse", year)
        status = person.tax_unit("filing_status", year)
        statuses = status.possible_values
        entered = np.zeros(person.count, dtype=bool)
        if has_input_for_period(person.simulation, "filing_status", year):
            entered |= status == statuses.JOINT
        if has_input_for_period(person.simulation, "is_tax_unit_spouse", year):
            entered |= person.tax_unit.any(person("is_tax_unit_spouse", year))
        rows = np.arange(person.count)
        joint = files & entered & (person.tax_unit.sum(files) == 2)
        separate = (
            files
            & (status == statuses.SEPARATE)
            & (person.marital_unit.nb_persons() == 1)
        )
        separate &= person.household.sum(separate) == 2
        for group, pair in ((person.tax_unit, joint), (person.household, separate)):
            other = group.sum(where(pair, rows, 0)) - rows
            spouse = where((spouse < 0) & pair, other, spouse).astype(int)
        lives_with_spouse = spouse >= 0
'''),
    ],
}


def apply(prog, tree):
    for path, old, new in P[prog]:
        text = open(f"{tree}/{path}").read()
        assert text.count(old) == 1, (path, text.count(old), old[:80])
        open(f"{tree}/{path}", "w").write(text.replace(old, new))
