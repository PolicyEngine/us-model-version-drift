"""Filers whom the model marks as dependents on a New Mexico return."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_positive_income,
)

# The 40% deduction for net capital gains and the deduction for certain
# dependents start in tax year 2019 (2019 HB6, sections 14, 15 and 59(A)).
FIRST_YEAR = 2019

# The rule for couples takes someone this much younger than the older of two spouses
# for a dependent. The law has no such number. Beside a spouse of 17 it leaves children
# of up to 5, and the filer of a joint return is married or was in that year. Beside an
# adult it can leave a filer, so there the spouses' income has to settle it too.
YEARS_YOUNGER_THAN_SPOUSE = 12


def filers_marked_as_dependents(tax_unit, period, parameters):
    """The return's filers among the members marked as dependents.

    The model takes heads and spouses from adults only, so it marks a minor
    who files their own return, and a spouse under 18, as dependents. An entry
    has to show who the filers are. Otherwise nobody is named here, and the
    return keeps the model's roles. So does every return before tax year 2019.

    Returns one value for each person, whether they are such a filer, and one
    for each tax unit, whether the state return is right once they count as
    filers in every New Mexico rule.
    """
    person = tax_unit.members
    filer = ~person("is_tax_unit_dependent", period)
    if period.start.year < FIRST_YEAR:
        return np.zeros_like(filer), np.zeros_like(tax_unit.any(filer))
    adult_filer = person("is_tax_unit_head_or_spouse", period)
    status = tax_unit("filing_status", period)
    joint = status == status.possible_values.JOINT
    separate = status == status.possible_values.SEPARATE

    # Start from the adults with a role, or else from the oldest member. A
    # spouse shares a two-person marital unit with that person on this return.
    has_adult = tax_unit.any(adult_filer)
    age = person("age", period)
    greatest_age = tax_unit.project(tax_unit.max(age))
    oldest = age == greatest_age
    first = where(tax_unit.project(has_adult), adult_filer, oldest)
    marital_unit = person.marital_unit
    married = marital_unit.nb_persons() == 2
    tax_unit_id = tax_unit.members_entity_id
    couple = (
        married
        & marital_unit.any(first)
        & (marital_unit.min(tax_unit_id) == marital_unit.max(tax_unit_id))
    )
    # A spouse marked as a dependent counts as a filer if the return is a joint one,
    # nobody else on it shares a two-person marital unit, and everybody else is much
    # younger than the oldest person, who is one of the two spouses. Otherwise the
    # couple can be the dependents of another filer, such as one whose spouse died in
    # the year, and the return keeps the model's roles. A head under 18 has an entered
    # role, because the model takes heads from adults only. That role settles it. An
    # adult entered as the head looks like one whom the model picks, so that entry
    # doesn't.
    any_couple = tax_unit.any(couple)
    only_couple = tax_unit.sum(married) == 2
    much_younger = greatest_age - age >= YEARS_YOUNGER_THAN_SPOUSE
    others_can_file = ~only_couple | tax_unit.any(~couple & ~much_younger)
    # Beside an adult, a much younger person can still be the filer: one of 16 whose
    # spouse died can claim a parent of 40 and the parent's spouse of 17. A qualifying
    # relative has gross income below the exemption amount (IRC 152(d)(1)(B)), so one
    # of the two spouses needs at least that much if the return has other members. A
    # qualifying child, such as a sibling of 17 of a filer of 18, has no such limit.
    irs = parameters(period).gov.irs
    income = dependent_positive_income(person, period, parameters)
    enough_income = tax_unit.any(couple & (income >= irs.income.exemption.amount))
    others_can_file |= has_adult & tax_unit.any(~couple) & ~enough_income
    head_entered = tax_unit.any(adult_filer & person("is_child", period))
    two_filers = any_couple & joint & (head_entered | ~others_can_file)
    # Without that marital unit, another member of a joint return can be the
    # spouse or, in the year a spouse died, a dependent (IRS Publication 501:
    # "you can file a joint return for yourself and your deceased spouse").
    one_filer = (tax_unit.nb_persons() == 1) | (
        ~joint & ~any_couple & (tax_unit.sum(first) == 1)
    )
    # The oldest member can be the dependent of a younger filer, whatever the
    # years between them. IRC 152(c)(3)(B) waives the age test for a disabled
    # child, and 152(d)(1) has none for a person with gross income below the
    # exemption amount. Someone entered as unrelated to the filer isn't the
    # filer. The same entries fit a parent under 18 with little income, so that
    # return keeps the model's roles too. So does the return of an adult entered
    # as a dependent beside other members. Entered roles make the filer a head,
    # whatever their age.
    can_be_dependent = (
        person("is_permanently_and_totally_disabled", period)
        | ~person("is_related_to_head_or_spouse", period)
        | (person("dependent_gross_income", period) < irs.income.exemption.amount)
    )
    oldest_can_be_dependent = (tax_unit.nb_persons() > 1) & tax_unit.any(
        oldest & can_be_dependent
    )
    one_filer = one_filer & ~oldest_can_be_dependent
    named = where(
        tax_unit.project(two_filers), couple, first & tax_unit.project(one_filer)
    )
    no_filer = ~tax_unit.any(filer)
    spouse_missing = joint & (tax_unit.sum(filer) == 1)
    minor_spouse = tax_unit.project(spouse_missing) & person("is_child", period)
    named = named & ~filer & (tax_unit.project(no_filer) | minor_spouse)

    # Another separate return in the household can be the spouse's. Only a
    # shared marital unit settles that, and only if both returns show who files.
    # The child income tax credit counts a disabled minor as a child of their
    # own return and doesn't pair them with their spouse, so it isn't the lawful
    # one where the couple has a child.
    on_separate_return = tax_unit.project(separate)
    separate_filer = on_separate_return & (person("is_tax_unit_head", period) | named)
    spouses = (marital_unit.nb_persons() == 2) & (marital_unit.sum(separate_filer) == 2)
    other_return = person.household.sum(on_separate_return) > tax_unit.project(
        tax_unit.nb_persons()
    )
    spouse_on_other_return = (
        (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(on_separate_return) == 2)
        & (marital_unit.min(tax_unit_id) != marital_unit.max(tax_unit_id))
    )
    unpaired = ~spouses & (other_return | spouse_on_other_return)
    with_child = spouses & marital_unit.any(tax_unit.project(tax_unit.nb_persons() > 1))
    disabled = marital_unit.any(
        named & person("is_permanently_and_totally_disabled", period)
    )
    named = named & ~(separate_filer & (unpaired | (with_child & disabled)))

    # The rest of the return also reads the model's roles. It leaves the
    # income of these filers out of adjusted gross income unless that is
    # entered, works out the earned income credit without their earnings and
    # with them as children, and doesn't see that another return can claim
    # them, which changes the standard deduction.
    unseen = named & ~adult_filer
    claimable = tax_unit.any(
        unseen & person("claimable_as_dependent_on_another_return", period)
    )
    # A dependent with enough earnings has the full standard deduction (IRC
    # 63(c)(5)), so the return is right. With other members it isn't: a
    # dependent has no dependents (IRC 152(b)(1)), and the model counts them.
    standard_deduction = tax_unit("standard_deduction", period)
    dependent = irs.deductions.standard.dependent
    earnings = tax_unit.sum(
        unseen * person("standard_deduction_worksheet_earned_income_person", period)
    )
    full_deduction = (tax_unit.nb_persons() == 1) & (
        earnings + dependent.additional_earned_income >= standard_deduction
    )
    # The model also leaves out their larger standard deduction if they are blind or
    # 65, and works out a filer's taxable Social Security, which New Mexico
    # exempts, without their income.
    senior = person("is_senior", period)
    left_out = tax_unit.any(
        unseen & (person("is_blind", period) | senior)
        | (filer | named) & (person("social_security", period) > 0)
    )
    # New Mexico's medical care expense deduction counts the premiums they pay
    # on a settled return. Premiums can also make itemizing the better choice,
    # or give a filer of 65 the medical expense exemption and credit.
    premiums = tax_unit.sum(
        named * person("medical_expense_health_insurance_premiums", period)
    )
    itemized = premiums + tax_unit("total_itemized_taxable_income_deductions", period)
    itemizes = (premiums > 0) & (itemized > standard_deduction)
    left_out |= itemizes | ((premiums > 0) & tax_unit.any(senior))
    agi = tax_unit("adjusted_gross_income", period)
    agi_entered = has_input_for_period(
        tax_unit.simulation, "adjusted_gross_income", period
    )
    # New Mexico's working families credit also goes to a taxpayer who would be
    # eligible "but for the identification number requirement" (2021 HB291,
    # section 2), but the model leaves children without a number out of it. A
    # claimed filer without one has the lower limit for no children, and the
    # model still gives them an exemption and a rebate above it. Settling such a
    # return could move its state tax further from the law.
    child = ~(filer | named) & person("is_eitc_qualifying_child", period)
    claimed = unseen & person("claimable_as_dependent_on_another_return", period)
    no_number = tax_unit.any(
        (child | claimed) & ~person("eitc_identification_accepted", period)
    )
    filers = tax_unit.sum(filer | named)
    settled = (
        agi_entered
        & (agi > tax_unit("eitc_agi_limit", period))
        & where(joint, filers == 2, (filers == 1) & ~separate)
        & (~claimable | full_deduction)
        & ~left_out
        & ~no_number
    )
    # A larger deduction must not lower a state tax that is already too low.
    # It can't where the standard deduction covers all income. On a return
    # without any filer, the missing credits only make the tax too high,
    # unless the child income tax credit counts a disabled filer as a child.
    # Where that credit stays, or hides an amount left out, nothing moves.
    untaxed = agi <= standard_deduction
    others = tax_unit.nb_persons() > tax_unit.sum(named)
    own_child = tax_unit.any(
        named & person("is_permanently_and_totally_disabled", period)
    ) & (others | left_out | (premiums > 0))
    # A spouse who files separately has no standard deduction if the other
    # itemizes (IRC 63(c)(6)(A)), which the model doesn't see here.
    usable = (
        settled
        | untaxed
        | (no_filer & ~claimable & ~own_child & ~(separate & itemizes))
    )
    return named & tax_unit.project(usable), settled


def minor_spouses_with_joint_amounts(tax_unit, period, parameters):
    """Filers under 18 whose separate return is worked out with their spouse's.

    A separate return gets half of the child income tax credit of the joint
    return. That takes both adjusted gross incomes, so they have to be entered.
    A couple with a capital loss is left out, because a joint return nets it
    against the other spouse's gains.
    """
    named, _ = filers_marked_as_dependents(tax_unit, period, parameters)
    person = tax_unit.members
    status = tax_unit("filing_status", period)
    separate = tax_unit.project(status == status.possible_values.SEPARATE)
    marital_unit = person.marital_unit
    spouses = (marital_unit.nb_persons() == 2) & (
        marital_unit.sum(separate & (person("is_tax_unit_head", period) | named)) == 2
    )
    loss = tax_unit.any(person("capital_losses", period) > 0)
    agi_entered = has_input_for_period(
        tax_unit.simulation, "adjusted_gross_income", period
    )
    return named & spouses & ~marital_unit.any(tax_unit.project(loss)) & agi_entered


def filers_not_children(tax_unit, period, parameters):
    """Filers marked as dependents whom no child credit may count as a child."""
    named, settled = filers_marked_as_dependents(tax_unit, period, parameters)
    only_filers = tax_unit.sum(named) == tax_unit("tax_unit_dependents", period)
    return (named & tax_unit.project(settled | only_filers)) | (
        minor_spouses_with_joint_amounts(tax_unit, period, parameters)
    )


def premiums_of_marked_filers(tax_unit, period, parameters):
    """Health insurance premiums that filers marked as dependents pay.

    Counts settled returns only, and leaves out what the self-employed health
    insurance deduction took (IRC 162(l)(3)).
    """
    named, settled = filers_marked_as_dependents(tax_unit, period, parameters)
    person = tax_unit.members
    premiums = person("medical_expense_health_insurance_premiums", period) - person(
        "self_employed_health_insurance_ald_excluded_premiums", period
    )
    return settled * tax_unit.sum(named * premiums)
