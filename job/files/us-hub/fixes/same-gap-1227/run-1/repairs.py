"""Trial repairs on a copy of main. 'repaired' is the wider form (the shared spouse index), 'program' the form inside one program."""
import pathlib

SPOUSES = "policyengine_us/variables/gov/ssa/ssi/eligibility/resources/deemed/_ssi_spouses.py"
WCCC = "policyengine_us/variables/gov/states/wa/dcyf/wccc/eligibility/wa_wccc_high_school_parent.py"
MS = "policyengine_us/variables/gov/states/ms/dhs/tanf/ms_tanf_is_family_member.py"


def sub(tree, path, old, new):
    p = pathlib.Path(tree) / path
    t = p.read_text()
    assert t.count(old) == 1, (path, t.count(old))
    p.write_text(t.replace(old, new))


def apply(tree, form, pr):
    if form == "repaired":
        # The two filers of a joint return who live together are spouses, also when their marital units are entered apart.
        sub(tree, SPOUSES, """            & same_marital_unit
            & (couple | (joint & head_or_spouse[safe] & same_tax_unit))
""", """            & (
                (same_marital_unit & couple)
                | (joint & head_or_spouse[safe] & same_tax_unit)
            )
""")
        return True
    if form == "program" and pr == 11624:
        # A filer stands in for the parent of a child on the own return whom no id names. Somebody else's count doesn't change that.
        sub(tree, WCCC, """        known_parent = person.spm_unit.any(parent)
        caregiver = parent | (
            ~known_parent & person("is_tax_unit_head_or_spouse", year)
        )
""", """        first, second = person("parent_1_id", year), person("parent_2_id", year)
        both_named = (first != 0) & (second != 0)
        open_child = person("wa_wccc_eligible_child", period) & ~both_named
        caregiver = parent | (
            person("is_tax_unit_head_or_spouse", year)
            & person.tax_unit.any(open_child)
        )
""")
        return True
    if form == "program" and pr == 13192:
        sub(tree, MS, """        parents_spouse = (spouse >= 0) & named_parent[spouse]
""", """        parents_spouse = (spouse >= 0) & named_parent[spouse]
        # A joint return shows the spouse when the marital units are entered apart.
        filer = person("is_tax_unit_head_or_spouse", year)
        parents_spouse |= filer & person.tax_unit.any(filer & named_parent)
""")
        return True
    return False
