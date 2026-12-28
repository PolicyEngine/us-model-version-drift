"""repair.py <tree>: the smallest repairs that this check proposes, applied to a copy of main."""
import pathlib, sys

T = pathlib.Path(sys.argv[1]) / "policyengine_us/variables/gov/states"


def sub(path, *pairs):
    f = T / path
    text = f.read_text()
    for a, b in pairs:
        assert text.count(a) == 1, (path, a)
        text = text.replace(a, b)
    f.write_text(text)


sub("la/ldoe/ccap/eligibility/la_ccap_household_role.py",
    ("    co_resident_parent_indices,\n", "    co_resident_parent_indices,\n    linked_child_count,\n"),
    ("        may_be_partner = (\n", """        # A child count can show more than the ids. If an adult's own children are
        # more than the ids and the adult's own return hold, another child in the
        # home is theirs too, such as the couple's baby or a stepchild. If another
        # member without ids is at least 15 years younger, the count can mean that
        # member, and the adult can be the grandparent.
        named_child = (person("parent_1_id", year) != 0) | (
            person("parent_2_id", year) != 0
        )
        own_left = person("own_children_in_household", year) - linked_child_count(
            person, year
        )
        on_return = tax_unit.sum(~grown & ~named_child)
        has_child_elsewhere = own_left > on_return
        shares_child = has_child_elsewhere | (
            (on_return > 0)
            & (own_left >= on_return)
            & spm_unit.any(head & has_child_elsewhere)
        )
        age = person("age", year)
        youngest = spm_unit.min(where(grown & ~named_child, age, np.inf))
        shares_child = shares_child & (age - youngest < 15)
        # Two adults who each file as married filing separately.
        status = tax_unit("filing_status", year)
        separate = adult & (status == status.possible_values.SEPARATE)
        separate = separate & (spm_unit.sum(separate) == 2)
        may_be_partner = (
            shares_child
            | (separate & spm_unit.any(head & separate))
            |
"""[:-1] + "\n"),
    ("            (linked & spm_unit.any(head & may_be_household_head))\n", "            (linked & spm_unit.any(head & may_be_household_head))\n"),
    ("            & (other_parents | ~tax_unit.any(child))\n", "            & (other_parents | ~tax_unit.any(child))\n            & ~spm_unit.any(head & has_child_elsewhere)\n"))
sub("ca/cdss/tanf/cash/eligibility/ca_tanf_has_other_adult.py",
    ("""        ) & (years_apart >= PARENT_AGE_GAP)
""", """        ) & ((years_apart >= PARENT_AGE_GAP) | share_a_parent)
"""),
    ("""        can_be_parent_and_child = person.marital_unit(
""", """        # Two adults whose ids name the same parent are siblings.
        ids = [person("parent_1_id", period), person("parent_2_id", period)]
        share_a_parent = np.any(
            [(mine != 0) & (mine == other[spouse]) for mine in ids for other in ids],
            axis=0,
        )
        can_be_parent_and_child = person.marital_unit(
"""))
