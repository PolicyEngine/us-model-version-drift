"""Trial repairs on a copy of main. 'program' = run 1's repair for Washington, 'repaired' = a closer one, and one for Illinois."""
import pathlib

WCCC = "policyengine_us/variables/gov/states/wa/dcyf/wccc/eligibility/wa_wccc_high_school_parent.py"
IL = "policyengine_us/variables/gov/states/il/isbe/pfae/income/il_pfae_countable_income.py"
OLD = """        caregiver = parent | (
            ~known_parent & person("is_tax_unit_head_or_spouse", year)
        )
"""
OPEN = """        both_named = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        open_child = person("wa_wccc_eligible_child", period) & ~both_named
"""


def sub(tree, path, old, new):
    p = pathlib.Path(tree) / path
    t = p.read_text()
    assert t.count(old) == 1, (path, t.count(old))
    p.write_text(t.replace(old, new))


def apply(tree, form, pr):
    if form == "program" and pr == 11624:
        sub(tree, WCCC, OLD, OPEN + """        caregiver = parent | (
            person("is_tax_unit_head_or_spouse", year)
            & (~known_parent | person.tax_unit.any(open_child))
        )
""")
        return True
    if form == "repaired" and pr == 11624:
        # The husband or wife of a known parent, and the head of the return that claims an open child.
        sub(tree, WCCC, OLD, OPEN + """        spouse = person("ssi_co_resident_spouse_index", year)
        parents_spouse = (spouse >= 0) & parent[spouse]
        claims_open_child = person("is_tax_unit_head", year) & person.tax_unit.any(
            open_child
        )
        caregiver = (
            parent
            | parents_spouse
            | claims_open_child
            | (~known_parent & person("is_tax_unit_head_or_spouse", year))
        )
""")
        return True
    if form == "repaired" and pr == 11609:
        sub(tree, IL, """            | person("is_parent", period)
        )
""", """            | person("is_parent", period)
        )
        # A dependent who is married to a parent counts, too.
        spouse = person("ssi_co_resident_spouse_index", period)
        parent_or_guardian |= (spouse >= 0) & person("is_parent", period)[spouse]
""")
        return True
    return False
