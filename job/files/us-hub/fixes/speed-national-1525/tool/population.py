"""A made-up population that looks like a national run: households spread over the states by rough population, drawn once with a fixed seed.
Nothing here comes from a survey or from any person. Every amount is a random draw."""
import numpy as np

# state FIPS code: rough population in millions
STATES = {1: 5.1, 2: .7, 4: 7.5, 5: 3.1, 6: 39, 8: 5.9, 9: 3.6, 10: 1, 11: .7, 12: 23, 13: 11, 15: 1.4, 16: 2, 17: 12.6, 18: 6.9, 19: 3.2, 20: 2.9, 21: 4.5, 22: 4.6, 23: 1.4, 24: 6.2, 25: 7,
          26: 10, 27: 5.7, 28: 2.9, 29: 6.2, 30: 1.1, 31: 2, 32: 3.2, 33: 1.4, 34: 9.3, 35: 2.1, 36: 19.6, 37: 10.8, 38: .8, 39: 11.8, 40: 4.1, 41: 4.2, 42: 13, 44: 1.1, 45: 5.4, 46: .9, 47: 7.1,
          48: 30.5, 49: 3.4, 50: .65, 51: 8.7, 53: 7.8, 54: 1.8, 55: 5.9, 56: .58}
CODES = dict(zip(STATES, "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()))


def v_income(name):
    """The amounts that would lift a home's income above the band."""
    return name in ("employment_income_before_lsr self_employment_income_before_lsr farm_operations_income tip_income fsla_overtime_premium taxable_interest_income tax_exempt_interest_income qualified_dividend_income "
                    "non_qualified_dividend_income long_term_capital_gains_before_response short_term_capital_gains rental_income taxable_private_pension_income tax_exempt_private_pension_income unemployment_compensation "
                    "veterans_benefits workers_compensation disability_benefits child_support_received alimony_income social_security_survivors claim_of_right_repayment").split()


def draw(n, seed=20261230, only=None, edge=False, band=False):
    """Tables by entity: {"person": {column: array}, "household": ..., "tax_unit": ..., "spm_unit": ..., "family": ..., "marital_unit": ...}"""
    r = np.random.default_rng(seed)
    some = lambda size, share: r.random(size) < share
    money = lambda size, median, spread: np.round(r.lognormal(np.log(median), spread, size), 0).astype("float32")
    states = np.array(list(STATES)); p = np.array(list(STATES.values())); p = p / p.sum()
    fips = r.choice(states, n, p=p)
    fips[:len(states)] = states[:n]  # at least one home in every state
    if only:
        fips = r.choice([f for f, c in CODES.items() if c in only], n)
    old = some(n, .27)
    couple = some(n, .5)
    kids = np.where(old, np.where(some(n, .03), 1, 0), r.choice(5, n, p=[.55, .19, .17, .07, .02]))
    grown = some(n, .12)       # an adult child or relative with an own tax return
    elder = some(n, .03) & ~old  # a parent of the head who lives there
    size = 1 + couple + kids + grown + elder
    hh = np.repeat(np.arange(n), size)
    start = np.concatenate([[0], np.cumsum(size)[:-1]])
    place = np.arange(len(hh)) - start[hh]
    P = len(hh)
    head = place == 0
    spouse = (place == 1) & couple[hh]
    first_kid = 1 + couple[hh]
    kid = (place >= first_kid) & (place < first_kid + kids[hh])
    grown_p = (place == first_kid + kids[hh]) & grown[hh]
    elder_p = ~(head | spouse | kid | grown_p)
    head_age = np.where(old, r.integers(65, 90, n), r.integers(20, 65, n))
    head_age = np.where((kids > 0) & ~old, np.clip(head_age, 20, 58), head_age)
    age = np.where(head, head_age[hh], 0)
    age = np.where(spouse, np.clip(head_age[hh] + r.integers(-6, 6, P), 18, 95), age)
    age = np.where(kid, np.clip(r.integers(0, 19, P), 0, np.maximum(head_age[hh] - 17, 0)), age)
    age = np.where(grown_p, r.integers(19, 40, P), age)
    age = np.where(elder_p, np.clip(head_age[hh] + r.integers(20, 30, P), 50, 95), age)
    adult = ~kid
    retired = adult & (age >= 65)
    disabled = adult & (age < 65) & some(P, .07)
    works = adult & np.where(age >= 65, some(P, .17), some(P, .77)) & ~(disabled & some(P, .7))
    f = lambda mask, values: np.where(mask, values, 0).astype("float32")
    self_employed = works & some(P, .1)
    wages = f(works & ~(self_employed & some(P, .6)), money(P, 42_000, .85))
    tipped = (wages > 0) & (wages < 60_000) & some(P, .04)
    itemizer = head & some(P, .22)
    owner = np.repeat(some(n, .64), size)
    student = adult & (age < 26) & some(P, .35)
    first_adult = head
    person = dict(
        person_id=np.arange(P), person_household_id=hh, person_spm_unit_id=hh, person_family_id=hh,
        age=age.astype("int32"), is_female=np.where(spouse, ~some(n, .5)[hh], some(P, .51)), is_disabled=disabled | (kid & some(P, .03)) | (retired & some(P, .2)), is_blind=some(P, .004),
        is_full_time_college_student=student, is_pregnant=adult & (age < 45) & some(P, .012),
        is_household_head=head,
        employment_income_before_lsr=wages, weekly_hours_worked_before_lsr=f(works, np.clip(r.normal(38, 10, P), 5, 70)),
        hours_worked_last_week=f(works, np.clip(r.normal(38, 10, P), 5, 70)),
        self_employment_income_before_lsr=f(self_employed, money(P, 17_000, 1.2)) - f(self_employed & some(P, .06), money(P, 25_000, .6)),
        farm_operations_income=f(works & some(P, .006), money(P, 12_000, 1)),
        tip_income=f(tipped, wages * .25), fsla_overtime_premium=f((wages > 20_000) & some(P, .12), wages * .04),
        taxable_interest_income=f(adult & some(P, .35), money(P, 150, 2)), tax_exempt_interest_income=f(adult & some(P, .03), money(P, 1_500, 1.3)),
        qualified_dividend_income=f(adult & some(P, .14), money(P, 900, 1.8)), non_qualified_dividend_income=f(adult & some(P, .12), money(P, 250, 1.6)),
        long_term_capital_gains_before_response=f(adult & some(P, .09), money(P, 3_000, 2)) - f(adult & some(P, .02), money(P, 2_500, .8)), short_term_capital_gains=f(adult & some(P, .05), money(P, 600, 1.6)),
        rental_income=f(adult & some(P, .045), money(P, 6_500, 1.1)),
        social_security_retirement=f(retired & some(P, .88), money(P, 21_000, .35)), social_security_disability=f(disabled & some(P, .45), money(P, 15_500, .3)),
        social_security_survivors=f((kid | (retired & ~couple[hh])) & some(P, .02), money(P, 11_000, .3)), social_security_dependents=f(kid & some(P, .01), money(P, 5_500, .3)),
        taxable_private_pension_income=f(retired & some(P, .36), money(P, 14_000, 1)), tax_exempt_private_pension_income=f(retired & some(P, .05), money(P, 5_000, 1)),
        unemployment_compensation=f(adult & (age < 65) & some(P, .02), money(P, 5_500, .6)), veterans_benefits=f(adult & some(P, .012), money(P, 14_000, .8)),
        workers_compensation=f(adult & (age < 65) & some(P, .004), money(P, 8_000, .7)), disability_benefits=f(disabled & some(P, .04), money(P, 9_000, .6)),
        child_support_received=f(head & (kids[hh] > 0) & ~couple[hh] & some(P, .25), money(P, 4_800, .6)), child_support_expense=f(adult & some(P, .015), money(P, 5_200, .6)),
        alimony_income=f(adult & some(P, .002), money(P, 9_000, .6)),
        real_estate_taxes=f(first_adult & owner, money(P, 2_900, .8)), home_mortgage_interest=f(first_adult & owner & some(P, .58), money(P, 7_500, .8)),
        charitable_cash_donations=f(first_adult & some(P, .3), money(P, 700, 1.4)), charitable_non_cash_donations=f(first_adult & some(P, .12), money(P, 350, 1.1)),
        student_loan_interest=f(adult & (age < 50) & some(P, .1), money(P, 900, .7)), educator_expense=f(works & some(P, .015), np.full(P, 250.)),
        health_insurance_premiums_without_medicare_part_b=f(adult & some(P, .55), money(P, 2_200, .9)), other_medical_expenses=f(some(P, .7), money(P, 420, 1.4)), over_the_counter_health_expenses=f(some(P, .5), money(P, 110, .8)),
        pre_subsidy_rent=f(first_adult & ~owner, money(P, 14_500, .45)),
        traditional_401k_contributions=f((wages > 25_000) & some(P, .35), wages * .05),
        bank_account_assets=f(adult & some(P, .8), money(P, 2_500, 1.8)), stock_assets=f(adult & some(P, .16), money(P, 12_000, 1.8)), bond_assets=f(adult & some(P, .04), money(P, 5_000, 1.5)),
        has_esi=some(P, .5), immigration_status_str=np.where(some(P, .055), r.choice(["LEGAL_PERMANENT_RESIDENT", "UNDOCUMENTED", "REFUGEE"], P, p=[.5, .45, .05]), "CITIZEN").astype(object),
    )
    # a tax unit for the head, the spouse and the children; one each for a grown relative and an elder
    unit = np.cumsum(head | grown_p | elder_p) - 1
    own = np.where(kid | spouse, 0, 0)
    first_unit = unit[start]
    person["person_tax_unit_id"] = np.where(head | spouse | kid, first_unit[hh], unit) + own
    marital = np.cumsum(~spouse) - 1
    person["person_marital_unit_id"] = marital
    units, maritals = int(unit.max()) + 1, int(marital.max()) + 1
    young = np.bincount(hh, kid & (age < 13), n)
    earns = np.bincount(hh, wages + person["self_employment_income_before_lsr"], n) > 0
    care = (young > 0) & earns & some(n, .33)
    owner_h = owner[start]
    household = dict(household_id=np.arange(n), household_weight=np.full(n, 6_500., "float32"), state_fips=fips.astype("int32"), state_code_str=np.array([CODES[s] for s in fips], object),
                     household_vehicles_owned=r.choice(4, n, p=[.09, .34, .37, .2]).astype("int32"), household_vehicles_value=money(n, 11_000, .8), auto_loan_interest=np.where(some(n, .2), money(n, 1_100, .6), 0).astype("float32"),
                     tenure_type=np.where(owner_h, "OWNED_WITH_MORTGAGE", "RENTED").astype(object), net_worth=money(n, 90_000, 1.9))
    spm = dict(spm_unit_id=np.arange(n), spm_unit_pre_subsidy_childcare_expenses=np.where(care, money(n, 5_500, .8), 0).astype("float32"), receives_housing_assistance=~owner_h & some(n, .11),
               pre_subsidy_electricity_expense=money(n, 1_450, .4), gas_expense=np.where(some(n, .5), money(n, 750, .5), 0).astype("float32"), phone_expense=money(n, 900, .4),
               spm_unit_tenure_type=np.where(owner_h, "OWNER_WITH_MORTGAGE", "RENTER").astype(object))
    more = {}
    if edge:  # what a shortcut can get wrong: losses, charges below zero, one or both parents named, own children counted, people on SSI, aid enrolment
        for name, share, low, high in (("child_support_expense", .15, -900, 9_000), ("self_employment_income_before_lsr", .25, -30_000, 30_000), ("rental_income", .12, -9_000, 9_000), ("child_support_received", .2, -600, 9_000),
                                       ("real_estate_taxes", .1, -400, 4_000), ("charitable_cash_donations", .3, 0, 9_000), ("alimony_expense", .05, 0, 6_000), ("home_mortgage_interest", .2, 0, 60_000), ("employment_income_before_lsr", .4, 0, 40_000)):
            old = person.get(name, np.zeros(P, "float32"))
            person[name] = np.where(some(P, share) & adult, np.round(r.uniform(low, high, P), 2), old).astype("float32")
        rich = head & some(P, .1); person["employment_income_before_lsr"] = np.where(rich, 700_000, person["employment_income_before_lsr"]).astype("float32")
        person["claim_of_right_repayment"] = f(adult & some(P, .05), np.full(P, 4_000.))
        person["person_id"] = np.arange(P) + 1
        kind = r.integers(0, 4, P)
        person["parent_1_id"] = np.where(kid & (kind > 0), start[hh] + 1, 0).astype("int32")
        person["parent_2_id"] = np.where(kid & (kind == 2) & couple[hh], start[hh] + 2, np.where(kid & (kind == 3), 900_000 + hh, 0)).astype("int32")
        person["own_children_in_household"] = np.where((head | spouse) & some(P, .7), kids[hh], 0).astype("int32")
        person["receives_ssi"] = some(P, .05)
        person["is_permanently_and_totally_disabled"] = some(P, .05)
        more = dict(claim_of_right_prior_year_tax_decrease=f(some(units, .2), np.full(units, 900.)))
        spm["spm_unit_pre_subsidy_childcare_expenses"] = np.where(some(n, .03), -500, spm["spm_unit_pre_subsidy_childcare_expenses"]).astype("float32")
        # drawn last, so that the entries above stay as they were: Colorado's disability credit, disabled workers and their work expenses, counties of Wisconsin
        person["co_dac_disability_qualified"] = adult & some(P, .3); person["co_dac_resident_qualified"] = adult & some(P, .8); more["co_dac_elected"] = some(units, .5)
        person["is_disabled"] = person["is_disabled"] | some(P, .25)
        person["medicaid_ltss_impairment_related_work_expenses"] = f(some(P, .1), np.round(r.uniform(-50, 400, P), 2))
        wi = r.choice(["55025", "55079", "55001", "55003", "55009", ""], n)
        household["county_fips"] = np.where(household["state_code_str"] == "WI", wi, "").astype(object)
    if band:  # many people on Medicare around the limits of the Medicare Savings Programs, some with a second or third way into Medicaid
        q = np.random.default_rng(seed + 1); few = lambda share: q.random(P) < share
        ssdi = adult & (age < 65) & few(.25); cash = few(.7)
        person["social_security_disability"] = np.where(ssdi, np.round(q.uniform(9_000, 50_000, P), 2), person["social_security_disability"]).astype("float32")
        person["is_disabled"] = person["is_disabled"] | ssdi
        person["months_receiving_social_security_disability"] = np.where(ssdi, np.where(few(.85), 30, 10), 0).astype("int32")
        person["social_security_retirement"] = np.where(retired & few(.8), np.round(q.uniform(12_000, 48_000, P), 2), person["social_security_retirement"]).astype("float32")
        person["employment_income_before_lsr"] = np.where(ssdi & few(.75), 0, person["employment_income_before_lsr"]).astype("float32")
        person["meets_medicare_esrd_entitlement"] = kid & few(.12)
        person["is_pregnant"] = person["is_pregnant"] | (adult & (age < 45) & few(.12))
        person["bank_account_assets"] = np.where(cash, np.round(q.uniform(0, 1_900, P)), person["bank_account_assets"]).astype("float32")
        for name in ("stock_assets", "bond_assets"):
            person[name] = np.where(cash, 0, person[name]).astype("float32")
        person["other_medical_expenses"] = np.where(few(.2), np.round(q.uniform(4_000, 40_000, P), 2), person["other_medical_expenses"]).astype("float32")
        person["medicaid_transitional_coverage_months"] = np.where(adult & few(.05), np.where(few(.5), 12, 6), 0).astype("int32")
        person["mother_had_medicaid_at_birth"] = kid & (age < 1) & few(.5)
        person["count_days_postpartum"] = np.where(adult & (age < 45) & few(.05), 200, 10_000).astype("int32")
        more["would_file_taxes_voluntarily"] = q.random(units) < .3; more["would_file_if_eligible_for_refundable_credit"] = q.random(units) < .7
    if band == 2:  # the head of every home is on Medicare with an income in or near the expanded band, and has several ways into Medicaid by chance
        q = np.random.default_rng(seed + 2); few = lambda share: q.random(P) < share; free = ~couple[hh]
        young = head & free & (kids[hh] == 0) & few(.2)
        ages = np.where(young, q.integers(19, 21, P), np.where(head & (age >= 65) & few(.5), 40, person["age"])); person["age"] = np.where(head, ages, person["age"]).astype("int32")
        on = head | (spouse & few(.35)); aged = on & (person["age"] >= 65); disabled_now = on & ~aged
        person["is_disabled"] = np.where(on, disabled_now, person["is_disabled"]).astype(bool)
        person["months_receiving_social_security_disability"] = np.where(disabled_now, 30, 0).astype("int32")
        benefit = np.round(np.where(free, q.uniform(1.25, 2.6, P) * 15_960, q.uniform(.7, 1.5, P) * 21_640), 2)
        person["social_security_disability"] = np.where(on, np.where(disabled_now, benefit, 0), person["social_security_disability"]).astype("float32")
        person["social_security_retirement"] = np.where(on, np.where(aged, benefit, 0), person["social_security_retirement"]).astype("float32")
        plain = (head | spouse) & few(.85)
        for name in list(person):
            if person[name].dtype.kind == "f" and v_income(name):
                person[name] = np.where(plain, 0, person[name]).astype("float32")
        person["is_pregnant"] = np.where(on & (person["age"] < 45), few(.35), person["is_pregnant"]).astype(bool)
        person["medicaid_transitional_coverage_months"] = np.where(on & few(.15), np.where(few(.6), 12, 6), 0).astype("int32")
        person["other_medical_expenses"] = np.where(on, np.where(few(.4), np.round(q.uniform(5_000, 45_000, P), 2), 0), person["other_medical_expenses"]).astype("float32")
        person["immigration_status_str"] = np.where(on & few(.93), "CITIZEN", person["immigration_status_str"]).astype(object)
        person["bank_account_assets"] = np.where(on, np.round(q.uniform(0, 2_500, P)), person["bank_account_assets"]).astype("float32")
        for name in ("stock_assets", "bond_assets"):
            person[name] = np.where(on, 0, person[name]).astype("float32")
    return dict(person=person, household=household, tax_unit=dict(tax_unit_id=np.arange(units), **more), spm_unit=spm, family=dict(family_id=np.arange(n)), marital_unit=dict(marital_unit_id=np.arange(maritals)))


if __name__ == "__main__":
    t = draw(2_000)
    P = t["person"]; print({k: len(next(iter(v.values()))) for k, v in t.items()}, "ages", P["age"].min(), P["age"].max())
    assert set(P["person_tax_unit_id"]) == set(t["tax_unit"]["tax_unit_id"]) and set(P["person_marital_unit_id"]) == set(t["marital_unit"]["marital_unit_id"])
    assert (np.bincount(P["person_marital_unit_id"]) <= 2).all()
