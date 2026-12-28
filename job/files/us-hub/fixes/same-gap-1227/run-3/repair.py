"""repair.py <tree> <repair|repairB>: the smallest repairs that this check proposes, applied to a copy of main."""
import pathlib, sys

T = pathlib.Path(sys.argv[1]) / "policyengine_us/variables/gov/states"
B = len(sys.argv) > 2 and sys.argv[2] == "repairB"


def sub(path, *pairs):
    f = T / path
    text = f.read_text()
    for a, b in pairs:
        assert text.count(a) == 1, (path, text.count(a), a)
        text = text.replace(a, b)
    compile(text, path, "exec")
    f.write_text(text)


COUNTS = '''        # Child counts can show more than the ids. Children under 18 without ids whom
        # the head doesn't count can be another adult's own. If that adult counts more,
        # one of the head's children is theirs too: a stepchild or the couple's baby.
        # The count can also mean a grown member at least 15 years younger.
        no_ids = (person("parent_1_id", year) == 0) & (person("parent_2_id", year) == 0)
        own_left = person("own_children_in_household", year) - linked_child_count(
            person, year
        )
        head_left = max_(spm_unit.max(where(head, own_left, 0)), 0)
        not_the_heads = max_(spm_unit.sum(~grown & no_ids) - head_left, 0)
        age = person("age", year)
        youngest_grown = spm_unit.min(where(grown & no_ids, age, np.inf))
        shares_child = (own_left > not_the_heads) & (age - youngest_grown < 15)
        # The head's count shows a child whom another adult claims.
        head_child_elsewhere = spm_unit.any(
            head & (own_left > tax_unit.sum(~grown & no_ids))
        )
'''
SEPARATE = '''        # Two adults who each file as married filing separately, unless ids make them
        # siblings.
        status = tax_unit("filing_status", year)
        separate = adult & (status == status.possible_values.SEPARATE)
        separate = separate & (spm_unit.sum(separate) == 2)
        ids = [person("parent_1_id", year), person("parent_2_id", year)]
        oldest_id = np.maximum(ids[0], ids[1])
        siblings = (
            separate
            & (oldest_id != 0)
            & (spm_unit.max(where(separate, oldest_id, -1)) == oldest_id)
            & (spm_unit.min(where(separate, oldest_id, np.iinfo(np.int32).max)) == oldest_id)
        )
        separate = separate & ~siblings
'''
sub("la/ldoe/ccap/eligibility/la_ccap_household_role.py",
    ("    co_resident_parent_indices,\n", "    co_resident_parent_indices,\n    linked_child_count,\n"),
    ("        may_be_partner = (\n            (linked", COUNTS + (SEPARATE if B else "") + "        may_be_partner = (\n            shares_child\n" + ("            | (separate & spm_unit.any(head & separate))\n" if B else "") + "            | (linked"),
    ("            & (other_parents | ~tax_unit.any(child))\n", "            & (other_parents | ~tax_unit.any(child))\n            & ~(head_child_elsewhere & no_ids)\n"))
sub("ca/cdss/tanf/cash/eligibility/ca_tanf_has_other_adult.py",
    ("""        can_be_parent_and_child = person.marital_unit(
            "is_couple_inferred_from_ages", period
        ) & (years_apart >= PARENT_AGE_GAP)
""", """        # Ids that name the same parent make them siblings. An unmarried partner of the
        # household head is not a spouse, and ids for both of each child's parents show
        # that the partner is not a parent either.
        ids = [person("parent_1_id", period), person("parent_2_id", period)]
        siblings = np.any(
            [(mine != 0) & (mine == other[spouse]) for mine in ids for other in ids],
            axis=0,
        )
        partners = person.marital_unit.any(
            person("is_unmarried_partner_of_household_head", period)
        ) & ~person.spm_unit.any(child & ((ids[0] == 0) | (ids[1] == 0)))
        can_be_parent_and_child = person.marital_unit(
            "is_couple_inferred_from_ages", period
        ) & ((years_apart >= PARENT_AGE_GAP) | siblings | partners)
"""))
