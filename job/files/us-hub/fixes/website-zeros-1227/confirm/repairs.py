"""The single repairs tried in this check. apply(tree, names) puts them into a checkout of policyengine-us main (a3f3034a03)."""
import pathlib


def change(tree, path, old, new, times=1):
    f = pathlib.Path(tree) / "policyengine_us" / path
    t = f.read_text()
    assert t.count(old) == times, (path, t.count(old))
    f.write_text(t.replace(old, new))


LTC = "variables/gov/hhs/medicaid/eligibility/long_term_care/financial/"


def gate(tree):  # a data year of 0, an amount of 0 and an age of 0 ask for nothing
    change(tree, "tools/social_security/stage1_gate.py", """    return any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in DATA_YEAR_INPUTS
    )
""", """    branch = simulation.branch_name
    return any(
        simulation.get_holder(name).get_array(stored, branch).any()
        for name in DATA_YEAR_INPUTS
        for stored in simulation.get_holder(name).get_input_periods(branch)
    )
""")


def montana(tree):  # the default number of years is not a report
    change(tree, "variables/gov/states/mt/dhs/tanf/eligibility/mt_tanf_immigration_status_eligible_person.py",
           "        reported.append(value is not None)\n",
           "        reported.append(value is not None and value != default)\n")
    change(tree, "variables/gov/states/mt/dhs/tanf/eligibility/mt_tanf_immigration_status_eligible_person.py",
           "    reported = []\n",
           "    default = simulation.tax_benefit_system.get_variable(name).default_value\n    reported = []\n")


def ohio(tree):  # false for everybody is not an answer
    change(tree, "variables/gov/states/oh/odjfs/liheap/oh_liheap.py",
           "        if not has_input_or_carry_over(spm_unit.simulation, flag, period):\n",
           "        if not (\n            has_input_or_carry_over(spm_unit.simulation, flag, period)\n            and disabled.any()\n        ):\n")


def ltss(tree):  # -1 entered for a year is -1 in each month, not -1/12
    general = pathlib.Path(tree) / "policyengine_us/tools/general.py"
    general.write_text(general.read_text() + '''

def set_input_divide_reports(holder, period, array, branch_name="default"):
    """Divide a yearly report over its months, and keep a negative "not reported"."""
    from policyengine_core.holders import set_input_divide_by_period

    array = np.asarray(array)
    if array.dtype.kind in "fiu" and np.any(array < 0):
        array = np.where(array < 0, array * to_period(period).size_in_months, array)
    return set_input_divide_by_period(holder, period, array)
''')
    if "import numpy as np" not in general.read_text():
        general.write_text("import numpy as np\n" + general.read_text())
    for name in ("gross_unearned", "gross_earned", "interest", "dividend"):
        path = f"{LTC}medicaid_ltss_reported_{name}_income.py"
        change(tree, path, "    default_value = -1\n", "    default_value = -1\n    set_input = set_input_divide_reports\n")
        f = pathlib.Path(tree) / "policyengine_us" / path
        f.write_text(f.read_text().replace("from policyengine_us.model_api import *\n", "from policyengine_us.model_api import *\nfrom policyengine_us.tools.general import set_input_divide_reports\n", 1))


def stock(tree):  # the hub's rule for markers: quantity_type = STOCK
    for name in ("gross_unearned", "gross_earned", "interest", "dividend"):
        change(tree, f"{LTC}medicaid_ltss_reported_{name}_income.py", "    default_value = -1\n", "    default_value = -1\n    quantity_type = STOCK\n")


def shared(tree):  # the shared repair: an input without a formula whose values all equal its default was not entered
    general = pathlib.Path(tree) / "policyengine_us/tools/general.py"
    change(tree, "tools/general.py", "            return (variable, branch_name, period) in input_keys\n", """            if (variable, branch_name, period) not in input_keys:
                return False
            if not holder.variable.is_input_variable():
                return True
            values = holder.get_array(period, branch_name)
            return bool((values != holder.default_array()).any())
""")


def ltsszero(tree):  # the other way: any negative is "not reported"
    for path, times in (("medicaid_ltss_gross_unearned_income.py", 1), ("medicaid_ltss_gross_earned_income.py", 1)):
        change(tree, LTC + path, "(reported == -1)", "(reported < 0)", times)


def leaves(tree):  # leaves of 0 don't switch off an entered total
    change(tree, "tools/section_911.py", """        input_period.start <= period.start
        for variable in SECTION_911_LEAF_INPUTS""", """        input_period.start <= period.start
        and np.any(tax_unit(variable, input_period))
        for variable in SECTION_911_LEAF_INPUTS""")


def msp(tree):  # a 0 from outside says nothing about the model's own records
    change(tree, "tools/part_d_lis_payment_inputs.py", """        loaded = _LOADED_RECORDS.get()
        if loaded is not None and holder.variable.name in (_DATED, _UNDATED):
            loaded.add(_record_key(holder, to_period(period), branch_name))
""", """        loaded = _LOADED_RECORDS.get()
        if holder.variable.name in (_DATED, _UNDATED):
            if loaded is not None:
                loaded.add(_record_key(holder, to_period(period), branch_name))
            elif not np.any(array):
                return None
""")


def markers(tree):  # a false marker in the household is the default, not a statement
    change(tree, "system.py", """        situation = infer_missing_marital_units(situation, default_period, self)
        people = situation.get("people")
""", """        situation = infer_missing_marital_units(situation, default_period, self)
        situation = drop_false_markers(situation)
        people = situation.get("people")
""")
    change(tree, "system.py", "\n\n_INITIAL_DEFAULT_FLAG_MARKERS = {\n", '''


def drop_false_markers(situation):
    """Leave out markers entered as false: the model sets them itself, and a
    household that fills every blank with its default would clear them."""
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation

    def says_nothing(name, value):
        values = value.values() if isinstance(value, dict) else [value]
        return name.endswith("_marker") and not any(values)

    kept = {
        person: {n: x for n, x in inputs.items() if not says_nothing(n, x)}
        if isinstance(inputs, dict)
        else inputs
        for person, inputs in people.items()
    }
    return {**situation, "people": kept}


_INITIAL_DEFAULT_FLAG_MARKERS = {
''')



def markers4(tree):  # the same, only for the four markers that were seen to matter
    change(tree, "system.py", """        situation = infer_missing_marital_units(situation, default_period, self)
        people = situation.get("people")
""", """        situation = infer_missing_marital_units(situation, default_period, self)
        situation = drop_false_markers(situation)
        people = situation.get("people")
""")
    change(tree, "system.py", "\n\n_INITIAL_DEFAULT_FLAG_MARKERS = {\n", '''


_FILLED_MARKERS = {
    "medicaid_ltss_initial_determination_explicit_marker",
    "medicaid_ltss_home_ownership_share_explicit_marker",
    "medicaid_ltss_home_ownership_share_numerator_explicit_marker",
    "medicaid_ltss_home_ownership_share_denominator_explicit_marker",
}


def drop_false_markers(situation):
    """Leave out markers entered as false: the model sets them itself, and a
    household that fills every blank with its default would clear them."""
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation

    def says_nothing(name, value):
        values = value.values() if isinstance(value, dict) else [value]
        return name in _FILLED_MARKERS and not any(values)

    kept = {
        person: {n: x for n, x in inputs.items() if not says_nothing(n, x)}
        if isinstance(inputs, dict)
        else inputs
        for person, inputs in people.items()
    }
    return {**situation, "people": kept}


_INITIAL_DEFAULT_FLAG_MARKERS = {
''')


ALL = {"gate": gate, "montana": montana, "ohio": ohio, "ltss": ltss, "ltsszero": ltsszero, "stock": stock, "shared": shared, "leaves": leaves, "msp": msp, "markers": markers, "markers4": markers4}


def apply(tree, names):
    for name in names:
        ALL[name](tree)
