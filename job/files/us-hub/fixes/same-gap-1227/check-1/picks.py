"""Homes to calculate alone, for the full year, with blanks and with every default stored."""
def e(units, counts, ids, returns, roles="full", related="not said", ssi="not said"):
    return dict(units=units, counts=counts, ids=ids, returns=returns, roles=roles, related=related, ssi=ssi)

step, son, il = "her husband 19 in high school", "her son 19 in high school", "their child 3"
dep = "one return, the young couple are dependents"
PICKS = {
    11624: {
        "stepfather pupil, joint, shared, count mother": (step, e("shared", "M", "none", "joint return")),
        "stepfather pupil, joint, shared, both ids": (step, e("shared", "M", "both of the child", "joint return")),
        "stepfather pupil, joint, shared, nothing entered": (step, e("shared", "none", "none", "joint return")),
        "son pupil, one return, count mother": (son, e("apart", "M", "none", "one return, nothing said about the son", "none")),
        "son pupil, dependent, count mother": (son, e("apart", "M", "none", "one return, the son is a dependent")),
    },
    11609: {
        "couple as dependents, shared, count wife": (il, e("shared", "M", "none", dep)),
        "couple as dependents, shared, all counts": (il, e("shared", "G+M+X", "none", dep)),
        "couple as dependents, shared, count wife, wife's id": (il, e("shared", "M", "mother only", dep)),
        "couple files, count wife": (il, e("shared", "M", "none", "two returns, the couple files jointly")),
    },
    11529: {f"blind child, father {w}": (f"father {w} a month", e("shared", "M+X", "both of the child", "joint return")) for w in (0, 5100, 5400, 9000)},
}
SHOW = {
    11624: ("wa_wccc_high_school_parent", "wa_wccc_smi_rate", "is_tax_unit_head_or_spouse", "wa_wccc_copay"),
    11609: ("il_pfae_countable_income", "il_pfae_is_deep_poverty", "is_parent", "is_tax_unit_head_or_spouse", "spm_unit_fpg"),
    11529: ("ct_ssp_person", "ct_ssp_eligible_person", "ssi", "uncapped_ssi", "ssi_unearned_income_deemed_from_ineligible_parent_monthly", "ct_ssp_countable_income", "ct_ssp_need_standard"),
}
