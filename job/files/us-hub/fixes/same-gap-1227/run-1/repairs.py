"""Trial repairs on a copy of main, for run 3. 'repaired' = the shared spouse index, 'program' = inside one program."""
import pathlib

SPOUSES = "policyengine_us/variables/gov/ssa/ssi/eligibility/resources/deemed/_ssi_spouses.py"
WCCC = "policyengine_us/variables/gov/states/wa/dcyf/wccc/eligibility/wa_wccc_high_school_parent.py"
MS = "policyengine_us/variables/gov/states/ms/dhs/tanf/ms_tanf_is_family_member.py"
INPUT = "from policyengine_us.model_api import *\n"


def sub(tree, path, old, new):
    p = pathlib.Path(tree) / path
    t = p.read_text()
    assert t.count(old) == 1, (path, t.count(old))
    p.write_text(t.replace(old, new))


def apply(tree, form, pr):
    if form == "repaired" and pr in (11529, 13192):
        # Two filers of one return who live together are spouses when somebody entered the spouse's place, also when their marital units are apart.
        sub(tree, SPOUSES, INPUT, INPUT + "from policyengine_us.tools.general import has_input_for_period\n")
        sub(tree, SPOUSES, """    joint = head_or_spouse & person.tax_unit("tax_unit_married", period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    couple = person.marital_unit.nb_persons() == 2
    marital_unit =""", """    joint = head_or_spouse & person.tax_unit("tax_unit_married", period)
    place_entered = has_input_for_period(
        person.simulation, "is_tax_unit_spouse", period
    ) & person.tax_unit.any(person("is_tax_unit_spouse", period))
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    couple = person.marital_unit.nb_persons() == 2
    marital_unit =""")
        sub(tree, SPOUSES, """            & same_marital_unit
            & (couple | (joint & head_or_spouse[safe] & same_tax_unit))
""", """            & (
                (same_marital_unit & couple)
                | (
                    (same_marital_unit | place_entered)
                    & joint
                    & head_or_spouse[safe]
                    & same_tax_unit
                )
            )
""")
        return True
    if form == "program" and pr == 11624:
        # A filer also stands in for the parent of a child on the own return whom the ids leave open. Somebody else's count or id doesn't change that.
        sub(tree, WCCC, """        caregiver = parent | (
            ~known_parent & person("is_tax_unit_head_or_spouse", year)
        )
""", """        both_named = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        open_child = person("wa_wccc_eligible_child", period) & ~both_named
        caregiver = parent | (
            person("is_tax_unit_head_or_spouse", year)
            & (~known_parent | person.tax_unit.any(open_child))
        )
""")
        return True
    if form == "program" and pr == 13192:
        sub(tree, MS, INPUT, INPUT + "from policyengine_us.tools.general import has_input_for_period\n")
        sub(tree, MS, """        parents_spouse = (spouse >= 0) & named_parent[spouse]
""", """        parents_spouse = (spouse >= 0) & named_parent[spouse]
        # An entered spouse's place on the return shows the marriage when the
        # marital units are entered apart.
        if has_input_for_period(person.simulation, "is_tax_unit_spouse", year):
            filer = person("is_tax_unit_head_or_spouse", year)
            entered = person.tax_unit.any(person("is_tax_unit_spouse", year))
            parents_spouse |= (
                filer & entered & person.tax_unit.any(filer & named_parent)
            )
""")
        return True
    return False
