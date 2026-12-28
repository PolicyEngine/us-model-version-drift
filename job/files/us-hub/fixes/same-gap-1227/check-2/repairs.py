"""Edit the checked-out tree: the narrow repairs that run 2 names but didn't run, and a guarded one for New York."""
import pathlib, sys
T = pathlib.Path(sys.argv[1]) / "policyengine_us/variables"


def edit(path, *pairs):
    f = T / path
    s = f.read_text()
    for old, new in pairs:
        assert s.count(old) == 1, (path, old, s.count(old))
        s = s.replace(old, new)
    compile(s, path, "exec")
    f.write_text(s)


HELP = '''

def may_be_childs_parent(person, period):
    """A filer who shares a marital unit, or whom the two ids of every child don't rule out."""
    tax_unit = person.tax_unit
    pair = person.marital_unit.nb_persons() == 2
    child = person("is_tax_unit_dependent", period)
    first, second = tax_unit_parent_indices(person, period)
    id_1, id_2 = person("parent_1_id", period), person("parent_2_id", period)
    known = child & (id_1 != 0) & (id_2 != 0) & (id_1 != id_2)
    parents = np.concatenate((first[known], second[known]))
    named = np.bincount(parents[parents >= 0], minlength=person.count)
    return pair | (tax_unit.sum(child & ~known) + named > 0)
'''
ui = "gov/states/_ui_dependent_allowance.py"
f = T / ui
f.write_text(f.read_text() + HELP)
edit("gov/states/ct/dol/unemployment_insurance/ct_ui.py",
     ("    filers,\n    weeks_without_other_filer,\n", "    filers,\n    may_be_childs_parent,\n    weeks_without_other_filer,\n"),
     ('shared = where(spouse, person("ct_ui_shared_children", period), 0)', 'shared = where(spouse & may_be_childs_parent(person, period), person("ct_ui_shared_children", period), 0)'),
     ('filer & tax_unit("tax_unit_married", period) & other_disabled_or_pregnant', "filer & (person.marital_unit.nb_persons() == 2) & other_disabled_or_pregnant"))
edit("gov/states/me/dol/unemployment_insurance/me_ui.py",
     ("    weeks_without_other_filer,\n)", "    may_be_childs_parent,\n    weeks_without_other_filer,\n)"),
     ("            spouse\n            & allowance_passes_to_spouse", "            spouse\n            & may_be_childs_parent(person, period)\n            & allowance_passes_to_spouse"))
edit("gov/usda/snap/eligibility/student/meets_snap_parent_exception.py",
     ("from policyengine_us.model_api import *\n", "from policyengine_us.model_api import *\nfrom policyengine_us.variables.household.demographic.person._parent_links import (\n    co_resident_parent_indices,\n)\n"),
     ("        return is_parent & (exception_5 | exception_8)", '''        first, second = co_resident_parent_indices(person, year)
        id_1, id_2 = person("parent_1_id", year), person("parent_2_id", year)
        both_known = (id_1 != 0) & (id_2 != 0) & (id_1 != id_2)
        young = spm_unit_ages < p.child_age_limit.single_parent
        only = np.maximum(first, second)
        unit = spm_unit.reference_entity.members_entity_id
        one_here = both_known & young & ((first >= 0) != (second >= 0)) & (unit[only] == unit)
        has_child = np.zeros(person.count, dtype=bool)
        has_child[only[one_here]] = True
        no_spouse = person("ssi_co_resident_spouse_index", year) < 0
        exception_8 = exception_8 | (has_child & no_spouse & is_full_time_student)
        return is_parent & (exception_5 | exception_8)'''))
edit("gov/states/ny/otda/heap/eligibility/ny_heap_is_excluded_person.py",
     ("from policyengine_us.model_api import *\n", "from policyengine_us.model_api import *\nfrom policyengine_us.variables.household.demographic.person._parent_links import (\n    co_resident_parent_indices,\n)\n"),
     ('        return person("is_in_foster_care", period.first_month)', '''        first, second = co_resident_parent_indices(person, period)
        own = (first >= 0) | (second >= 0)
        later = person.filled_array(False)
        for month in period.get_subperiods(MONTH):
            later = later | person("is_in_foster_care", month)
        return person("is_in_foster_care", period.first_month) | (later & ~own)'''))
print("repairs written")
