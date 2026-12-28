"""fix0: the first test's trial repairs. fix1: the same with a narrower test for a couple on two returns (Iowa, Arkansas, DC),
counts that add up to the children (North Dakota) and the parent who served beside one id (Virginia)."""
import copy
import patches0
S = "policyengine_us/variables/gov/states/"
OLD, NOW = "support | other_parent)", "shown | other_parent)"
fix0 = {p: [(f, a.replace(OLD, NOW), b.replace(OLD, NOW)) for f, a, b in rows] for p, rows in patches0.P.items() if p != "in_ssp_rcap"}
fix1 = copy.deepcopy(fix0)
STATUS = "(status == status.possible_values.SEPARATE)"
COUPLE = ("(\n            ((status == status.possible_values.SEPARATE) & ~person(\"is_separated\", year))\n"
          "            | person.tax_unit(\"cohabitating_spouses\", year)\n        )")
for p in ("ia_cca", "ar_tea", "dc_ccsp"):
    assert sum(b.count(STATUS) for _, _, b in fix1[p]) == 1, p
    fix1[p] = [(f, a, b.replace(STATUS, COUPLE)) for f, a, b in fix1[p]]
f, a, b = fix1["nd_tanf"][0]
FEWER = "fewer = is_caretaker & (own > 0) & (own < person.tax_unit.sum(without_ids))"
assert b.count(FEWER) == 1
fix1["nd_tanf"] = [(f, a, b.replace(FEWER, '''count = person.tax_unit.sum(without_ids)
        counts = person.tax_unit.sum(where(is_caretaker, own, 0))
        both = person.tax_unit.sum(is_caretaker & (own > 0)) == 2
        fewer = is_caretaker & both & (count > 1) & (counts == count)'''))]
fix1["va_tanf"].append((S + "va/dss/tanf/eligibility/va_tanf_child_immigration_eligible.py", '''    parent_served = where(
        has_parent_ids(person, year),
        linked_parent_served,
        person.spm_unit.sum(served & available) > (served & available),
    )
''', '''    # One id leaves the other parent open. Someone in the unit who served and reports
    # a child whom no id names can be that parent.
    in_unit = person.spm_unit.sum(served & available) > (served & available)
    open_id = (person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0)
    parent_served = where(
        has_parent_ids(person, year),
        linked_parent_served | (open_id & in_unit),
        in_unit,
    )
'''))


def apply(which, prog, tree):
    for path, old, new in globals()[which][prog]:
        text = open(f"{tree}/{path}").read()
        assert text.count(old) == 1, (which, path, text.count(old), old[:80])
        open(f"{tree}/{path}", "w").write(text.replace(old, new))
