"""Made-up households in the form in which the household API takes them: one request is one home and one year, {name: {year: value}}, null for what is asked.
The shapes (which inputs are sent, which results are asked, axes) follow the API's public documentation examples and public smoke requests; every value here is drawn. Same seed, same homes."""
import random

STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
YEARS = [2025, 2026, 2027]
PLURAL = {"person": "people", "tax_unit": "tax_units", "spm_unit": "spm_units", "family": "families", "marital_unit": "marital_units", "household": "households"}
SHAPES = ["single", "parent_1", "couple_2", "elder", "disabled", "couple", "couple_3", "couple_4", "parent_2", "elder_couple", "three_generations", "expecting"]
STYLES = ["documentation", "screener", "portal", "detailed"]

# what is asked of every home
ASK = """household_net_income household_benefits household_market_income income_tax state_income_tax employee_payroll_tax eitc eitc_eligible ctc refundable_ctc cdcc aca_ptc premium_tax_credit is_aca_ptc_eligible
income_tax_before_credits income_tax_before_refundable_credits income_tax_refundable_credits income_tax_non_refundable_credits income_tax_capped_non_refundable_credits
snap is_snap_eligible tanf ssi is_ssi_eligible wic wic_category medicaid is_medicaid_eligible medicaid_category chip is_chip_eligible free_school_meals reduced_price_school_meals school_meal_tier school_meal_daily_subsidy
lifeline is_lifeline_eligible liheap child_care_subsidies housing_assistance commodity_supplemental_food_program head_start early_head_start msp basic_health_program state_supplement""".split()
# results that the public shapes ask in single states, and the usual endings of a state's own programs
ASK_STATE = {"CA": "ca_care ca_care_eligible ca_fera ca_fera_eligible ca_tanf ca_tanf_eligible la_general_relief la_general_relief_eligible ca_riv_general_relief ca_riv_general_relief_eligible ca_riv_share_payment ca_riv_share_eligible ca_ala_general_assistance ca_ala_general_assistance_eligible_person ca_ala_general_assistance_income_eligible ca_calworks_child_care ca_calworks_child_care_eligible ca_state_supplement ca_state_supplement_eligible_person ca_eitc ca_eitc_eligible ca_yctc ca_renter_credit ca_cdcc ca_foster_youth_tax_credit ca_income_tax_before_credits ca_income_tax_before_refundable_credits ca_la_ez_save ca_la_ez_save_eligible".split(),
             "CO": "co_state_supplement co_oap co_chp_eligible co_family_affordability_credit co_tanf co_eitc co_ctc".split()}
ENDINGS = "tanf tanf_eligible eitc ctc cdcc income_tax income_tax_before_refundable_credits refundable_credits child_care_subsidies ccap liheap ssp state_supplement property_tax_credit renter_credit".split()
MONTHLY_TOO = {"snap", "ca_la_ez_save", "ca_la_ez_save_eligible"}  # asked for one month as well
# every name that the public shapes send or ask, to see whether each version still takes it
NAMES = sorted(set(ASK) | {n for v in ASK_STATE.values() for n in v} | set("""age employment_income state_name state_code state_code_str zip_code tenant_pays_utilities household_vehicles_owned household_vehicles_value lives_in_vehicle ca_tanf_region1
living_arrangements_allow_for_food_preparation in_la in_riv in_ala immigration_status_str is_disabled rent is_aca_eshi_eligible is_pregnant ca_calworks_child_care_time_category receives_medicaid heating_cooling_expense pre_subsidy_electricity_expense phone_cost tax_unit_is_joint is_ssi_aged
snap_assets snap_excess_shelter_expense_deduction basic_standard_deduction ssi_countable_resources self_employment_income rental_income taxable_pension_income social_security unemployment_compensation capital_gains taxable_ira_distributions is_optional_senior_or_disabled_for_medicaid ssi_reported is_blind
ssi_earned_income ssi_unearned_income is_tax_unit_spouse is_tax_unit_head is_tax_unit_dependent current_pregnancies child_support_expense real_estate_taxes other_medical_expenses is_snap_ineligible_student is_full_time_college_student ctc_value school_meal_countable_income snap_unearned_income snap_earned_income
snap_emergency_allotment housing_cost has_phone_expense has_heating_cooling_expense spm_unit_pre_subsidy_childcare_expenses water_expense phone_expense homeowners_association_fees homeowners_insurance co_tanf_countable_gross_earned_income co_tanf_countable_gross_unearned_income broadband_cost
social_security_retirement social_security_disability social_security_dependents childcare_expenses pre_subsidy_childcare_expenses pre_subsidy_rent marital_unit_id health_insurance_premiums childcare_hours_per_week is_full_time_student spm_unit_cash_assets""".split()))


def draw(state, number):
    """A home: people (age, role and what they have) and what the home pays. Nothing here is a real family."""
    r = random.Random(f"household api {state} {number}")
    shape = SHAPES[number % len(SHAPES)]
    q = r.random()
    wages = 0 if q < 0.12 else r.randrange(3000, 40001, 100) if q < 0.6 else r.randrange(40000, 80001, 500) if q < 0.82 else r.randrange(80000, 150001, 1000)
    child = lambda: dict(age=r.choice([0, 1, 2, 3, 4, 5, 7, 9, 11, 13, 15, 17]), role="child")
    adult = lambda role, low=22, high=58: dict(age=r.randint(low, high), role=role)
    people = {"single": lambda: [adult("head")], "parent_1": lambda: [adult("head"), child()], "parent_2": lambda: [adult("head"), child(), child()], "couple": lambda: [adult("head"), adult("spouse")],
              "couple_2": lambda: [adult("head"), adult("spouse"), child(), child()], "couple_3": lambda: [adult("head"), adult("spouse"), child(), child(), child()],
              "couple_4": lambda: [adult("head"), adult("spouse"), child(), child(), child(), child()], "elder": lambda: [adult("head", 65, 88)], "elder_couple": lambda: [adult("head", 65, 84), adult("spouse", 62, 84)],
              "disabled": lambda: [adult("head", 30, 63)], "three_generations": lambda: [adult("head"), child(), adult("grandparent", 62, 86)], "expecting": lambda: [adult("head", 19, 38)]}[shape]()
    head = people[0]
    if shape in ("elder", "elder_couple"):
        for p in people:
            p["social_security_retirement"] = r.randrange(6000, 33001, 100)
        wages = 0 if r.random() < 0.7 else r.randrange(2000, 20001, 100)
        if r.random() < 0.4:
            head["taxable_pension_income"] = r.randrange(1000, 24001, 100)
    if shape == "disabled":
        head["is_disabled"] = True; wages = 0 if r.random() < 0.6 else r.randrange(1200, 15001, 100)
        if r.random() < 0.6:
            head["social_security_disability"] = r.randrange(4800, 24001, 100)
    if shape == "three_generations":
        people[2]["social_security_retirement"] = r.randrange(5000, 22001, 100)
    if shape == "expecting":
        head["is_pregnant"] = True
        if r.random() < 0.35:
            head["is_full_time_college_student"] = True
    head["employment_income"] = wages
    if shape.startswith("couple") and r.random() < 0.6:
        people[1]["employment_income"] = r.randrange(2000, max(2101, min(60001, 150001 - wages)), 100)
    if shape in ("couple_3", "parent_2") and r.random() < 0.3:
        next(p for p in people if p["role"] == "child")["is_disabled"] = True
    if shape in ("single", "couple", "couple_2") and r.random() < 0.2:
        head["unemployment_compensation"] = r.randrange(1000, 12001, 100)
    if shape in ("single", "couple_2") and r.random() < 0.2:
        head["self_employment_income"] = r.randrange(1000, 30001, 100)
    small = [p for p in people if p["role"] == "child" and p["age"] < 13]
    bill = r.randrange(2400, 18001, 100) if small and head["employment_income"] and r.random() < 0.7 else 0
    owns = r.random() < 0.25
    return dict(id=f"{state}{number}", state=state, number=number, shape=shape, people=people, childcare=bill, rent=0 if owns else r.randrange(3600, 26001, 100), property_tax=r.randrange(600, 7001, 100) if owns else 0,
                heating=r.choice([0, 0, 600, 1200, 1800, 2400]), electricity=r.choice([0, 600, 900, 1500]), phone=r.choice([0, 360, 600]), water=r.choice([0, 0, 300, 600]), assets=r.choice([0, 0, 200, 1500, 2500, 6000, 20000]),
                medical=r.choice([0, 0, 0, 600, 2400]) if any(p["age"] >= 60 or p.get("is_disabled") for p in people) else 0, green_card=r.random() < 0.12, county=r.choice(["in_la", "in_riv", "in_ala"]), covered=r.random() < 0.15)


def homes(states=STATES, each=12, axes=2):
    """each ordinary homes for a state, one style after the other, and some with an axis over wages."""
    found = []
    for s in states:
        for n in range(each):
            found.append((STYLES[(n + STATES.index(s)) % len(STYLES)], draw(s, n)))
        for n in range(axes):
            found.append(("axes", draw(s, [0, 1, 2, 8][n] + 100 * len(SHAPES))))
    return found


def request(style, home, year, known, entity, state_results):
    """The request, and the names left out because one of the two versions doesn't know them. known(name): both versions take it; entity(name): where it belongs."""
    y, people, left = str(year), home["people"], set()
    total = lambda *names: sum(p.get(n, 0) for p in people for n in names)
    security = lambda p: p.get("social_security_retirement", 0) + p.get("social_security_disability", 0)
    name = {i: (["you", "your partner"][i] if p["role"] in ("head", "spouse") else "your parent" if p["role"] == "grandparent" else f"your {['', 'first', 'second', 'third', 'fourth'][i - sum(q['role'] == 'spouse' for q in people)]} dependent") for i, p in enumerate(people)}
    ids = [name[i] for i in range(len(people))]
    body = {"people": {n: {"age": {y: p["age"]}} for n, p in zip(ids, people)}}
    unit = {"tax_units": "your tax unit", "spm_units": "your household", "families": "your family", "households": "your household"}
    for plural, one in unit.items():
        body[plural] = {one: {"members": list(ids)}}
    grown = [i for i, p in enumerate(people) if p["role"] in ("head", "spouse")]
    if style == "screener":
        body["marital_units"] = {}
    elif style in ("documentation", "detailed", "axes"):
        body["marital_units"] = {"your marital unit": {"members": [ids[i] for i in grown]}, **{f"{ids[i]}'s marital unit": {"members": [ids[i]]} for i in range(len(people)) if i not in grown}}
    if home["shape"] == "three_generations":  # the grandparent files alone
        body["tax_units"] = {"your tax unit": {"members": ids[:-1]}, "your parent's tax unit": {"members": ids[-1:]}}

    def put(key, value, who=None, period=y):
        if not known(key):
            left.add(key); return
        e = entity(key)
        if e == "person":
            for i in ([who] if who is not None else range(len(people))):
                body["people"][ids[i]][key] = {period: value(people[i]) if callable(value) else value}
        elif PLURAL[e] in body and body[PLURAL[e]]:
            next(iter(body[PLURAL[e]].values()))[key] = {period: value}

    put({"documentation": "state_name", "detailed": "state_name", "axes": "state_name", "screener": "state_code", "portal": "state_code_str"}[style], home["state"])
    if style != "axes":
        put("employment_income", lambda p: p.get("employment_income", 0))
    for i, p in enumerate(people):
        if p.get("is_disabled") or style in ("screener", "portal"):
            put("is_disabled", bool(p.get("is_disabled")), i)
        if p.get("is_pregnant") or style == "screener":
            put("is_pregnant", bool(p.get("is_pregnant")), i)
        if p["role"] == "child" and style in ("documentation", "axes", "screener"):
            put("is_tax_unit_dependent", True, i)
    if style == "screener":
        for key in ("self_employment_income", "unemployment_compensation", "taxable_pension_income"):
            put(key, lambda p, key=key: p.get(key, 0))
        for key in ("rental_income", "capital_gains", "taxable_ira_distributions", "ssi_reported", "child_support_expense"):
            put(key, 0)
        put("social_security", security); put("is_blind", False); put("current_pregnancies", lambda p: int(bool(p.get("is_pregnant"))))
        put("is_tax_unit_head", lambda p: p["role"] == "head"); put("is_tax_unit_spouse", lambda p: p["role"] == "spouse")
        put("is_full_time_college_student", lambda p: bool(p.get("is_full_time_college_student"))); put("is_snap_ineligible_student", False)
        put("real_estate_taxes", home["property_tax"], 0); put("other_medical_expenses", home["medical"], 0)
        put("ssi_countable_resources", home["assets"] // max(1, len(grown)) if home["assets"] < 4000 else home["assets"])
        put("ssi_earned_income", lambda p: p.get("employment_income", 0) + p.get("self_employment_income", 0)); put("ssi_unearned_income", lambda p: security(p) + p.get("taxable_pension_income", 0) + p.get("unemployment_compensation", 0))
        earned, unearned = total("employment_income", "self_employment_income"), total("social_security_retirement", "social_security_disability", "taxable_pension_income", "unemployment_compensation")
        put("snap_earned_income", earned); put("snap_unearned_income", unearned); put("school_meal_countable_income", earned + unearned); put("snap_assets", home["assets"])
        put("housing_cost", home["rent"] + home["property_tax"]); put("has_phone_expense", home["phone"] > 0); put("has_heating_cooling_expense", home["heating"] > 0); put("heating_cooling_expense", home["heating"])
        put("spm_unit_pre_subsidy_childcare_expenses", home["childcare"]); put("water_expense", home["water"]); put("phone_expense", home["phone"]); put("homeowners_association_fees", 0); put("homeowners_insurance", 0); put("broadband_cost", 480)
        if home["state"] == "CO":
            put("co_tanf_countable_gross_earned_income", earned); put("co_tanf_countable_gross_unearned_income", unearned)
    else:
        for i, p in enumerate(people):
            for key in ("social_security_retirement", "social_security_disability", "unemployment_compensation", "self_employment_income", "taxable_pension_income", "is_full_time_college_student"):
                if key in p:
                    put(key, p[key], i)
    if style == "portal":
        put("immigration_status_str", lambda p: "LEGAL_PERMANENT_RESIDENT" if home["green_card"] and p["role"] != "child" else "CITIZEN"); put("is_aca_eshi_eligible", False)
        if home["covered"]:
            put("receives_medicaid", True, 0)
        put("rent", home["rent"], 0); put("tenant_pays_utilities", True); put("household_vehicles_owned", 1); put("household_vehicles_value", "4000"); put("lives_in_vehicle", False); put("living_arrangements_allow_for_food_preparation", True)
        put("heating_cooling_expense", home["heating"]); put("pre_subsidy_electricity_expense", home["electricity"]); put("phone_cost", home["phone"]); put("tax_unit_is_joint", len(grown) == 2)
        if home["childcare"]:
            put("childcare_expenses", home["childcare"])
        if home["state"] == "CA":
            put(home["county"], True); put("ca_tanf_region1", True)
    if style == "detailed":
        put("pre_subsidy_rent", home["rent"], 0); put("real_estate_taxes", home["property_tax"], 0); put("pre_subsidy_electricity_expense", home["electricity"]); put("heating_cooling_expense", home["heating"]); put("phone_expense", home["phone"])
        put("snap_assets", float(home["assets"]))
        if home["medical"]:
            put("other_medical_expenses", home["medical"], 0)
        small = [i for i, p in enumerate(people) if p["role"] == "child" and p["age"] < 13]
        for i in small if home["childcare"] else []:
            put("pre_subsidy_childcare_expenses", home["childcare"] // len(small), i); put("childcare_hours_per_week", 40, i)
    if style == "axes":
        body["axes"] = [[{"name": "employment_income", "period": y, "min": 0, "max": 150000, "count": 16}]]

    for key in [*ASK, *state_results]:
        if not known(key):
            left.add(key); continue
        records = body.get(PLURAL[entity(key)]) or {}
        for record in records.values():
            if key not in record:   # an entered value is never asked as well
                record[key] = {y: None}
                if key in MONTHLY_TOO and style in ("screener", "portal"):
                    record[key][f"{y}-01"] = None
    return body, left


if __name__ == "__main__":
    import collections
    H = homes()
    print(len(H), "homes,", len(H) * len(YEARS), "requests;", collections.Counter(s for s, _ in H), collections.Counter(len(h["people"]) for _, h in H), "wages", min(h["people"][0]["employment_income"] for _, h in H), max(h["people"][0]["employment_income"] for _, h in H))
    print("Social Security", sum(any("social_security_retirement" in p or "social_security_disability" in p for p in h["people"]) for _, h in H), "disability", sum(any(p.get("is_disabled") for p in h["people"]) for _, h in H), "child care bill", sum(h["childcare"] > 0 for _, h in H), "rent", sum(h["rent"] > 0 for _, h in H))
