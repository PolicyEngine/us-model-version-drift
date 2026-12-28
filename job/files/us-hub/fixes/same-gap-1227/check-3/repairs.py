"""repairs.py <tree> <A|R>: on a copy of today's main c0e735812e. A = the first block of run 3's repair + its CA repair; R = this check's version."""
import pathlib, sys

T = pathlib.Path(sys.argv[1]) / "policyengine_us/variables/gov/states"
KIND = sys.argv[2]


def sub(path, *pairs):
    f = T / path
    text = f.read_text()
    for a, b in pairs:
        assert text.count(a) == 1, (path, text.count(a), a)
        text = text.replace(a, b)
    compile(text, path, "exec")
    f.write_text(text)


A = '''        no_ids = (person("parent_1_id", year) == 0) & (person("parent_2_id", year) == 0)
        own_left = person("own_children_in_household", year) - linked_child_count(
            person, year
        )
        head_left = max_(spm_unit.max(where(head, own_left, 0)), 0)
        not_the_heads = max_(spm_unit.sum(~grown & no_ids) - head_left, 0)
        age = person("age", year)
        youngest_grown = spm_unit.min(where(grown & no_ids, age, np.inf))
        shares_child = (own_left > not_the_heads) & (age - youngest_grown < 15)
'''
R = '''        # A child count can show more than the ids. Someone whose ids name nobody in the
        # home can be any adult's own child, a grown member only if at least 15 years
        # younger. An adult who counts more children than those whom the head doesn't
        # count shares a child with the head: a stepchild or the couple's baby.
        unlinked = (parent_rows[0] < 0) & (parent_rows[1] < 0)
        age = person("age", year)
        youngest_grown = spm_unit.min(where(grown & unlinked, age, np.inf))
        can_be_grown_child = age - youngest_grown >= 15
        own_left = person("own_children_in_household", year) - linked_child_count(
            person, year
        )
        # A grown child can use up the head's count.
        head_left = spm_unit.max(where(head & ~can_be_grown_child, own_left, 0))
        not_the_heads = max_(spm_unit.sum(~grown & unlinked) - head_left, 0)
        shares_child = (own_left > not_the_heads) & ~can_be_grown_child
'''
sub("la/ldoe/ccap/eligibility/la_ccap_household_role.py", ("        may_be_partner = (\n            (linked", (A if KIND == "A" else R) + "        may_be_partner = (\n            shares_child\n            | (linked"))
CA_A = '''        ids = [person("parent_1_id", period), person("parent_2_id", period)]
        siblings = np.any(
            [(mine != 0) & (mine == other[spouse]) for mine in ids for other in ids],
            axis=0,
        )
        partners = person.marital_unit.any(
            person("is_unmarried_partner_of_household_head", period)
        ) & ~person.spm_unit.any(child & ((ids[0] == 0) | (ids[1] == 0)))
'''
CA_R = CA_A + '''        # Ids can also name one of the two as the other's parent, step-parents included.
        rows = np.arange(person.count)
        for index in co_resident_parent_indices(person, period):
            siblings |= (spouse >= 0) & ((index == spouse) | (index[spouse] == rows))
'''
sub("ca/cdss/tanf/cash/eligibility/ca_tanf_has_other_adult.py",
    ("""        can_be_parent_and_child = person.marital_unit(
            "is_couple_inferred_from_ages", period
        ) & (years_apart >= PARENT_AGE_GAP)
""", (CA_A if KIND == "A" else CA_R) + """        can_be_parent_and_child = person.marital_unit(
            "is_couple_inferred_from_ages", period
        ) & ((years_apart >= PARENT_AGE_GAP) | siblings | partners)
"""))
