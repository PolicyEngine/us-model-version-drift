"""Homes to calculate alone, by the family's name and its entries."""
def e(units, counts, ids, returns, roles="full", related="not said", ssi="not said"):
    return dict(units=units, counts=counts, ids=ids, returns=returns, roles=roles, related=related, ssi=ssi)

ct, rent = "married couple of 70 and 70, one has a pension 1000, shelter help", ", rent 250 each"
ma, un, gm = "mother 18 in high school, father 21", "unmarried parents, mother 18 in high school", "daughter 18 in high school"
step, two = "mother without pay, stepfather 1500, her child 8", "mother 0, stepfather 1500, her 2 child"
coll = "daughter 23 at college full time, her child 3; daughter 20000 a year"
dep = "one return, M is a dependent"
PICKS = {
    11529: {
        "apart, ssi 0": (ct + rent, e("apart", "none", "none", "joint return", ssi="entered")),
        "shared, ssi 0": (ct + rent, e("shared", "none", "none", "joint return", ssi="entered")),
        "apart, nothing about ssi": (ct + rent, e("apart", "none", "none", "joint return")),
    },
    11624: {
        "married, joint, count father": ("married parents, " + ma, e("shared", "X", "none", "joint return")) ,
        "married, joint, counts both": ("married parents, " + ma, e("shared", "M+X", "none", "joint return")),
        "unmarried, two returns, child with mother, count father": (un, e("apart", "X", "none", "two returns, children with M")),
        "unmarried, two returns, child with mother, counts both": (un, e("apart", "M+X", "none", "two returns, children with M")),
        "grandmother, two returns, count grandmother": (gm, e("apart", "X", "none", "two returns, children with M")),
        "grandmother, two returns, counts both": (gm, e("apart", "X+M", "none", "two returns, children with M")),
    },
    11609: {
        "dependent, no counts": (coll, e("apart", "none", "none", dep)),
        "dependent, count grandmother": (coll, e("apart", "X", "none", dep)),
        "dependent, counts both": (coll, e("apart", "X+M", "none", dep)),
    },
    13192: {
        "stepfather, apart, both ids": (step, e("apart", "M", "both of the child", "joint return")),
        "stepfather, shared, both ids": (step, e("shared", "M", "both of the child", "joint return")),
        "stepfather, apart, mother's id": (step, e("apart", "M", "mother only", "joint return")),
        "two children, apart, both ids": (two, e("apart", "M", "both of the child", "joint return")),
    },
    13248: {
        "grandmother 459, dependent daughter, counts both": ("grandmother 59 with 459", e("apart", "X+M", "none", dep)),
        "grandmother 459, two returns, counts both": ("grandmother 59 with 459", e("apart", "X+M", "none", "two returns, children with M")),
    },
}
SHOW = {
    11529: ("ct_ssp_person", "uncapped_ssi", "ssi", "ct_ssp_countable_income"),
    11624: ("wa_wccc_high_school_parent", "wa_wccc_smi_rate", "wa_wccc_copay"),
    11609: ("il_pfae_countable_income", "il_pfae_is_deep_poverty", "is_parent"),
    13192: ("ms_tanf_is_family_member", "ms_tanf_case_is_unsettled", "ms_tanf_countable_income"),
    13248: ("dc_tanf_is_assistance_unit_member", "dc_tanf_countable_income"),
}
