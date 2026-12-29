"""The households of the release check. Same seed, same households, whatever the version; only an input that a version lacks is left out.
Each kind of entered input is a kind of its own. Homes that enter a variable which has a formula run apart from the others (policyengine-core#810)."""
import random, re

STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
ALL_SHAPES = ["single", "single", "couple", "single_parent", "single_parent", "couple_kids", "couple_kids", "single_elder", "couple_elder"]
FAMILY = ["single_parent", "single_parent", "couple_kids", "couple_kids"]
OLDER = ["single_elder", "single_elder", "couple_elder", "couple_elder", "single", "couple"]
W = "employment_income_before_lsr"


def money(r, low, high):
    x = r.uniform(low, high); q = r.random()
    return float(round(x, -2)) if q < 0.5 else (float(round(x)) if q < 0.85 else round(x, 2))


def wage(r, size):
    line = 15960 + 5680 * (size - 1); q = r.random()
    if q < 0.72:
        return money(r, 0.05 * line, 2.5 * line)
    if q < 0.92:
        return money(r, 2.5 * line, 5 * line)
    return money(r, 5 * line, 700000)


def family(r, shape):
    """people as (age, role), tax units, marital units"""
    kid = lambda: r.choice([0, 1, 2, 3, 4, 5, 6, 8, 10, 11, 12, 13, 14, 15, 16, 17])
    adult = lambda: r.randint(21, 58)
    old = lambda: r.choice([60, 62, 64, 65, 65, 66, 67, 70, 74, 78, 83, 88])
    kids = [(kid(), "child") for _ in range(r.choice([1, 1, 2, 2, 3, 4]))]
    head = adult()
    people = {"single": [(head, "head")], "single_elder": [(old(), "head")], "couple": [(head, "head"), (max(19, head + r.randint(-8, 8)), "spouse")],
              "couple_elder": [(old(), "head"), (old(), "spouse")], "single_parent": [(head, "head")] + kids, "young": [(r.choice([18, 19, 20, 21, 22]), "head")],
              "couple_kids": [(head, "head"), (max(19, head + r.randint(-8, 8)), "spouse")] + kids,
              "three_gen": [(head, "head")] + ([(head, "spouse")] if r.random() < 0.4 else []) + kids + [(r.choice([62, 65, 66, 70, 75, 81, 87]), "elder")],
              "grown_sibling": [(head, "head")] + ([(head, "spouse")] if r.random() < 0.3 else []) + (kids if r.random() < 0.6 else []) + [(r.randint(19, 60), "sibling")],
              "grown_child": [(r.randint(42, 63), "head")] + ([(r.randint(42, 63), "spouse")] if r.random() < 0.5 else []) + (kids[:1] if r.random() < 0.4 else []) + [(r.randint(18, 27), "grown")]}[shape]
    first, others = [], []
    for i, (_, role) in enumerate(people):
        apart = role in ("sibling", "elder") and r.random() < 0.75 or role == "grown" and r.random() < 0.5
        (others if apart else first).append(i)
    pair = [i for i, (_, role) in enumerate(people) if role in ("head", "spouse")]
    return people, [first] + [[i] for i in others], [pair] + [[i] for i in range(len(people)) if i not in pair]


def build(r, state, shape, wages=0.65):
    people, units, marital = family(r, shape)
    home = {"people": [{"age": a} for a, _ in people], "tax_unit": units, "marital_unit": marital, "given": {"household": {"state_code": state}}}
    if r.random() < wages:
        home["people"][0][W] = wage(r, len(people))
    return home, [role for _, role in people]


# kind -> shapes, share with wages, how it is entered. Each entry: (who, name, chance, value); who is a role, "adult", "old", "any", "tax_unit", "spm_unit", "household".
m = lambda low, high: (lambda r: money(r, low, high))
pick = lambda *options: (lambda r: r.choice(options))
yes = lambda r: True
loss = lambda low, high: (lambda r: -money(r, low / 3, high / 3) if r.random() < 0.3 else money(r, low, high))
IMMIGRATION = pick("LEGAL_PERMANENT_RESIDENT", "REFUGEE", "ASYLEE", "DEPORTATION_WITHHELD", "CUBAN_HAITIAN_ENTRANT", "CONDITIONAL_ENTRANT", "PAROLED_ONE_YEAR", "DACA", "TPS", "UNDOCUMENTED", "UNDOCUMENTED")
KINDS = {
    "wages": (ALL_SHAPES, 0.9, []),
    "second_income": (["couple", "couple_kids", "couple_kids", "grown_child"], 1, [("spouse", W, 0.9, m(1000, 70000)), ("grown", W, 0.9, m(500, 45000)), ("teen", W, 0.4, m(300, 16000))]),
    "private_pension": (OLDER + ["three_gen"], 0.3, [("old", "taxable_private_pension_income", 0.7, m(500, 60000)), ("old", "taxable_ira_distributions", 0.25, m(500, 40000)), ("old", "taxable_401k_distributions", 0.2, m(500, 40000)), ("old", "social_security_retirement", 0.6, m(6000, 36000))]),
    "public_pension": (OLDER, 0.3, [("old", "taxable_public_pension_income", 0.5, m(500, 60000)), ("old", "taxable_federal_pension_income", 0.2, m(500, 60000)), ("old", "taxable_other_state_public_pension_income", 0.2, m(500, 50000)), ("old", "military_retirement_pay", 0.25, m(5000, 50000)), ("old", "social_security_retirement", 0.5, m(6000, 36000))]),
    "survivor_pension": (OLDER + ["single_parent"], 0.4, [("head", "military_retirement_pay_survivors", 0.35, m(1000, 30000)), ("head", "social_security_survivors", 0.5, m(2000, 30000)), ("child", "social_security_survivors", 0.6, m(1000, 14000)), ("head", "pension_survivors", 0.3, m(1000, 30000)), ("head", "survivor_benefits", 0.2, m(1000, 20000))]),
    "social_security": (OLDER + ["three_gen", "single_parent"], 0.3, [("old", "social_security_retirement", 0.75, m(3000, 40000)), ("adult", "social_security_disability", 0.4, m(3000, 34000)), ("child", "social_security_dependents", 0.3, m(1000, 12000))]),
    "savings": (ALL_SHAPES, 0.6, [("adult", "taxable_interest_income", 0.6, m(5, 9000)), ("adult", "tax_exempt_interest_income", 0.2, m(5, 9000)), ("adult", "qualified_dividend_income", 0.3, m(10, 12000)), ("adult", "non_qualified_dividend_income", 0.2, m(10, 5000)), ("adult", "long_term_capital_gains_before_response", 0.25, loss(100, 60000)), ("adult", "short_term_capital_gains", 0.15, loss(100, 9000)), ("spm_unit", "spm_unit_cash_assets", 0.6, m(0, 20000)), ("adult", "bank_account_assets", 0.4, m(0, 9000))]),
    "self_employment": (ALL_SHAPES, 0.4, [("head", "self_employment_income_before_lsr", 0.85, loss(500, 90000)), ("spouse", "self_employment_income_before_lsr", 0.4, loss(500, 60000)), ("adult", "partnership_s_corp_income", 0.15, loss(500, 60000))]),
    "farm": (["single", "couple", "couple_kids", "single_parent", "couple_elder"], 0.5, [("head", "farm_operations_income", 0.8, loss(500, 90000)), ("adult", "farm_rent_income", 0.35, loss(300, 30000)), ("adult", "rental_income", 0.3, loss(300, 30000))]),
    "child_support": (FAMILY + ["single", "couple"], 0.8, [("head", "child_support_received", 0.55, m(300, 14000)), ("child", "child_support_received", 0.15, m(300, 9000)), ("head", "child_support_expense", 0.35, m(300, 14000)), ("spouse", "child_support_expense", 0.35, m(300, 14000)), ("head", "alimony_income", 0.1, m(500, 15000))]),
    "grandparent_at_home": (["three_gen"], 0.8, [("elder", "social_security_retirement", 0.6, m(2000, 24000)), ("elder", W, 0.15, m(1000, 20000)), ("elder", "is_disabled", 0.3, yes), ("elder", "taxable_private_pension_income", 0.2, m(500, 15000))]),
    "grown_relative_at_home": (["grown_sibling", "grown_child"], 0.85, [("sibling", W, 0.6, m(500, 40000)), ("grown", W, 0.6, m(500, 40000)), ("sibling", "is_disabled", 0.25, yes), ("grown", "is_full_time_college_student", 0.3, yes), ("grown", "is_disabled", 0.15, yes)]),
    "ssi_of_a_parent": (FAMILY + ["couple", "three_gen"], 0.5, [("head", "ssi", 0.7, m(600, 11900)), ("spouse", "ssi", 0.4, m(600, 11900)), ("elder", "ssi", 0.6, m(600, 11900)), ("head", "is_disabled", 1, yes)]),
    "ssi_of_a_child": (FAMILY, 0.75, [("child", "ssi", 0.65, m(600, 11900)), ("child", "is_disabled", 0.6, yes)]),
    "ssi_reported": (FAMILY + ["single", "single_elder"], 0.4, [("head", "ssi_reported", 0.7, m(600, 11900)), ("child", "ssi_reported", 0.3, m(600, 11900)), ("head", "is_disabled", 0.8, yes)]),
    "students": (["young", "young", "grown_child", "grown_child"], 0.7, [("student", "is_full_time_college_student", 0.75, yes), ("student", "is_full_time_student", 0.3, yes), ("student", W, 0.5, m(500, 22000)), ("student", "weekly_hours_worked_before_lsr", 0.6, pick(0, 8, 12, 20, 30)), ("student", "qualified_tuition_expenses", 0.5, m(500, 30000)), ("tax_unit", "takes_up_pell", 0.0, yes)]),
    "pregnancy": (["single", "couple", "single_parent", "couple_kids", "young"], 0.8, [("mother", "is_pregnant", 1, yes), ("mother", "current_pregnancies", 0.2, pick(1, 2)), ("mother", "current_pregnancy_month", 0.4, pick(1, 3, 5, 7, 8, 9))]),
    "disability": (ALL_SHAPES, 0.6, [("adult", "is_disabled", 0.55, yes), ("adult", "is_blind", 0.15, yes), ("adult", "meets_ssi_disability_criteria", 0.35, yes), ("child", "is_disabled", 0.35, yes), ("head", "social_security_disability", 0.3, m(3000, 26000)), ("spm_unit", "spm_unit_cash_assets", 0.3, m(0, 9000))]),
    "immigration": (ALL_SHAPES + FAMILY, 0.8, [("adult", "immigration_status", 0.75, IMMIGRATION), ("child", "immigration_status", 0.35, IMMIGRATION), ("adult", "years_since_us_entry", 0.4, pick(0, 1, 3, 5, 6, 12))]),
    "tax_ids": (FAMILY + ["couple", "single"], 0.9, [("adult", "has_itin", 0.4, yes), ("adult", "ssn_card_type", 0.4, pick("NONE", "OTHER_NON_CITIZEN", "NON_CITIZEN_VALID_EAD")), ("child", "ssn_card_type", 0.2, pick("NONE", "OTHER_NON_CITIZEN"))]),
    "enrollment_flags": (ALL_SHAPES + FAMILY, 0.8, [("spm_unit", "is_enrolled_in_ccdf", 0.25, yes), ("any", "receives_medicaid", 0.15, yes), ("spm_unit", "receives_snap", 0.25, yes), ("spm_unit", "receives_tanf", 0.2, yes), ("any", "receives_ssi", 0.1, yes), ("any", "receives_wic", 0.1, yes), ("any", "is_enrolled_in_head_start", 0.1, yes), ("any", "has_esi", 0.25, yes), ("any", "has_marketplace_health_coverage", 0.15, yes)]),
    "not_taken_up": (ALL_SHAPES + FAMILY, 0.8, [("spm_unit", "takes_up_snap_if_eligible", 0.3, lambda r: False), ("any", "takes_up_medicaid_if_eligible", 0.3, lambda r: False), ("spm_unit", "takes_up_tanf_if_eligible", 0.3, lambda r: False), ("tax_unit", "takes_up_aca_if_eligible", 0.3, lambda r: False), ("any", "takes_up_ssi_if_eligible", 0.3, lambda r: False)]),
    "child_care": (FAMILY, 0.95, [("spouse", W, 0.7, m(2000, 45000)), ("tax_unit", "pre_subsidy_childcare_expenses", 0.0, m(1000, 25000)), ("spm_unit", "spm_unit_pre_subsidy_childcare_expenses", 0.0, m(1000, 25000)), ("child", "pre_subsidy_childcare_expenses", 0.7, m(1500, 20000)), ("adult", "weekly_hours_worked_before_lsr", 0.7, pick(10, 20, 25, 30, 35, 40)), ("child", "childcare_hours_per_day", 0.55, pick(3, 4, 5, 6, 8, 9, 10)), ("child", "childcare_days_per_week", 0.55, pick(2, 3, 4, 5)), ("child", "childcare_attending_days_per_month", 0.4, pick(8, 12, 20, 22)), ("child", "childcare_hours_per_week", 0.3, pick(12, 20, 25, 26, 30, 45, 52))]),
    "rent_and_utilities": (ALL_SHAPES, 0.75, [("head", "pre_subsidy_rent", 0.8, m(2400, 30000)), ("spm_unit", "heating_cooling_expense", 0.0, m(100, 3000)), ("household", "electricity_expense", 0.0, m(100, 2500)), ("spm_unit", "pre_subsidy_electricity_expense", 0.5, m(100, 2500)), ("spm_unit", "gas_expense", 0.3, m(100, 2500)), ("spm_unit", "fuel_oil_expense", 0.15, m(100, 2500)), ("spm_unit", "phone_expense", 0.4, m(100, 1200)), ("spm_unit", "water_expense", 0.3, m(100, 1200)), ("spm_unit", "trash_expense", 0.2, m(50, 600)), ("household", "heat_expense_included_in_rent", 0.15, yes)]),
    "homeowners": (ALL_SHAPES + ["couple_elder"], 0.7, [("head", "real_estate_taxes", 0.85, m(300, 14000)), ("head", "home_mortgage_interest", 0.5, m(500, 26000)), ("household", "assessed_property_value", 0.4, m(20000, 600000)), ("household", "primary_residence_value", 0.3, m(40000, 700000)), ("head", "homeowners_insurance", 0.3, m(300, 4000)), ("head", "social_security_retirement", 0.2, m(5000, 30000))]),
    "unemployment_pay": (ALL_SHAPES, 0.55, [("adult", "unemployment_compensation", 0.65, m(300, 22000)), ("head", "weeks_unemployed", 0.3, pick(4, 10, 20, 26))]),
    "medical_costs": (OLDER + ["couple_kids"], 0.6, [("any", "other_medical_expenses", 0.6, m(50, 9000)), ("adult", "health_insurance_premiums_without_medicare_part_b", 0.45, m(100, 9000)), ("old", "social_security_retirement", 0.5, m(6000, 30000)), ("adult", "is_disabled", 0.2, yes)]),
    "railroad": (OLDER, 0.3, [("old", "railroad_benefits", 0.8, m(3000, 40000)), ("old", "social_security_retirement", 0.3, m(3000, 30000))]),
    "tips_and_overtime": (["single", "couple", "single_parent", "couple_kids"], 0.95, [("head", "tip_income", 0.6, m(500, 30000)), ("head", "fsla_overtime_premium", 0.35, m(300, 14000)), ("head", "self_employment_tip_income", 0.2, m(300, 14000)), ("head", "self_employment_income_before_lsr", 0.25, loss(500, 40000))]),
    "other_unearned": (ALL_SHAPES, 0.5, [("adult", "workers_compensation", 0.25, m(500, 20000)), ("adult", "veterans_benefits", 0.25, m(500, 25000)), ("adult", "is_veteran", 0.3, yes), ("adult", "disability_benefits", 0.2, m(500, 20000)), ("adult", "alimony_income", 0.15, m(500, 20000)), ("adult", "miscellaneous_income", 0.15, m(100, 9000)), ("adult", "gambling_winnings", 0.15, m(100, 9000)), ("adult", "financial_assistance", 0.15, m(100, 6000))]),
    "giving": (["single", "couple", "couple_kids", "couple_elder"], 1, [("adult", "charitable_cash_donations", 0.7, m(50, 20000)), ("adult", "charitable_non_cash_donations", 0.3, m(50, 4000)), ("head", "real_estate_taxes", 0.4, m(300, 14000)), ("head", "home_mortgage_interest", 0.4, m(500, 26000)), ("head", "student_loan_interest", 0.2, m(50, 3000))]),
}
# A variable that the model normally works out, entered by hand: one run for each.
ENTERED = {
    "employment_income": ("adult", m(500, 90000)), "self_employment_income": ("head", loss(500, 60000)), "social_security": ("head", m(3000, 36000)), "pension_income": ("head", m(500, 40000)), "interest_income": ("head", m(5, 9000)),
    "dividend_income": ("head", m(5, 9000)), "capital_gains": ("head", loss(100, 40000)), "long_term_capital_gains": ("head", loss(100, 40000)), "military_retirement_income": ("head", m(1000, 40000)), "snap": ("spm_unit", m(200, 9000)), "tanf": ("spm_unit", m(200, 9000)),
    "wic": ("child", m(200, 900)), "medicaid": ("any", m(500, 9000)), "medicaid_enrolled": ("any", yes), "child_care_subsidies": ("spm_unit", m(0, 12000)), "childcare_expenses": ("tax_unit", m(300, 14000)), "rent": ("head", m(2000, 24000)),
    "aca_ptc": ("tax_unit", m(100, 9000)), "housing_assistance": ("spm_unit", m(500, 14000)), "is_tax_unit_dependent": ("grown", yes), "filing_status": ("tax_unit", pick("SEPARATE")), "adjusted_gross_income": ("tax_unit", m(1000, 90000)), "liheap": ("spm_unit", m(100, 900)),
    "medicare_part_b_premium": ("old", m(500, 2500)), "health_insurance_premiums": ("adult", m(100, 6000)), "is_ssi_disabled": ("adult", yes), "ssi_amount_if_eligible": ("head", m(1000, 11000)), "social_security_disability": ("head", m(3000, 24000)), "partnership_s_corp_income": ("head", loss(500, 60000)),
}


def fits_role(who, role, age):
    return {"adult": role in ("head", "spouse"), "old": role in ("head", "spouse", "elder") and age >= 55, "any": True, "teen": role == "child" and age >= 14,
            "student": 18 <= age <= 24, "mother": role in ("head", "spouse") and 15 <= age <= 45}.get(who, who == role)


def make(kind, year, per_state, enters):
    """enters(name) says whether both versions know the variable."""
    r = random.Random(f"release {kind} {year}"); homes = []
    entered = kind.startswith("entered:")
    if entered:
        name = kind.split(":")[1]; who, value = ENTERED[name]
        shapes, wages, given = (["grown_child"] if who == "grown" else ["single", "single_elder"] if who == "old" else FAMILY + ["single", "single_elder"]), (0 if name == "employment_income" else 0.6), [(who, name, 0.85, value)]
    else:
        shapes, wages, given = KINDS[kind]
    for n in range(per_state * len(STATES)):
        for _ in range(20):
            home, roles = build(r, STATES[n % len(STATES)], r.choice(shapes), wages)
            hit = not given
            first = True
            for who, name, chance, value in given:
                if who in ("tax_unit", "spm_unit", "household"):
                    if r.random() < chance and enters(name):
                        home["given"].setdefault(who, {})[name] = value(r); hit = True
                    continue
                for person, role in zip(home["people"], roles):
                    if fits_role(who, role, person["age"]) and r.random() < chance and enters(name):
                        if who == "mother" and any("is_pregnant" in p for p in home["people"] if p is not person):
                            continue
                        person[name] = value(r); hit = True
            if hit:
                break
        homes.append(home)
    return homes


SKIP = re.compile(r"^(age|state_\w+|.*_id|person_\w+|.*weight.*|.*_fips|in_(ala|cc|la|marin|oc|riv|sbd|scc|san_francisco|smc|denver|wilmington|yonkers|metro_district_or|multnomah_county_or|harris_county_tx|ny_mctd_zone_2|nyc|state|deep_poverty|poverty)|snap_\w*unrounded|ss_calculator_.*|.*_is_\w*input.*|county\w*|birth_year|.*_role_\w*|marital_unit\w*|household_count|\w+_count|is_deceased|year_deceased|zip_code|ucgid\w*|puma\w*|tract\w*|block\w*|congressional\w*)$")


def value_of(r, name, meta):
    q = r.random(); unit = meta["unit"]
    if meta["type"] == "bool":
        return not meta["default"]
    if meta["type"] == "Enum":
        return r.choice([o for o in meta["options"] if o != meta["default"]] or meta["options"])
    if "currency" in unit:
        x = r.lognormvariate(8.4, 1.2)
        x = round(x, 2) if q < 0.15 else float(round(x, -2) if q < 0.6 else round(x))
        return -x if q > 0.93 and re.search("self_employment|capital_gain|rental|partnership|farm", name) else x
    if meta["type"] == "int":
        return r.choice([1, 1, 2, 3, 4, 6, 12])
    if "hour" in unit or "hours" in name:
        return float(r.choice([5, 10, 19, 20, 30, 35, 40]))
    if "years" in name:
        return float(r.choice([0, 1, 4, 5, 10]))
    if unit == "/1" or re.search("share|rate|fraction|percent", name):
        return round(r.random(), 2)
    return float(r.choice([1, 2, 3, 6, 12]))


def put(r, home, name, meta, chance=0.5):
    if meta["entity"] == "person":
        chosen = [i for i in range(len(home["people"])) if r.random() < chance] or [0]
        for i in chosen:
            home["people"][i][name] = value_of(r, name, meta)
    else:
        home["given"].setdefault(meta["entity"], {})[name] = value_of(r, name, meta)


def every_input(year, names, meta, copies=2):
    """Each plain input of the model, alone, in an ordinary home."""
    homes = []
    for name in names:
        r = random.Random(f"release input {name} {year}")
        own = re.match(r"([a-z]{2})_", name)
        for _ in range(copies):
            state = own[1].upper() if own and own[1].upper() in STATES else r.choice(STATES)
            home, _ = build(r, state, r.choice(ALL_SHAPES + FAMILY), 0.8)
            put(r, home, name, meta[name]); homes.append(home)
    return homes


def changed_inputs(year, per_state, names, meta):
    """Several inputs at once that the changed rules read, in the state they belong to."""
    r = random.Random(f"release changed {year}"); homes = []
    own = {s: [n for n in names if n.startswith(s.lower() + "_")] for s in STATES}
    other = [n for n in names if n[:2].upper() not in STATES or n[2:3] != "_"]
    for n in range(per_state * len(STATES)):
        s = STATES[n % len(STATES)]
        home, _ = build(r, s, r.choice(ALL_SHAPES + FAMILY + ["three_gen", "grown_sibling"]), 0.75)
        for name in r.sample(own[s], min(len(own[s]), r.choice([0, 1, 2, 4]))) + r.sample(other, min(len(other), r.choice([1, 2, 3]))):
            put(r, home, name, meta[name])
        homes.append(home)
    return homes


def supplement_homes(year, per_state, own, meta):
    """Older and disabled people with little income, who enter the inputs that their own state's supplement to SSI reads, such as the care setting."""
    r = random.Random(f"release supplement {year}"); homes = []
    for n in range(per_state * len(STATES)):
        s = STATES[n % len(STATES)]
        home, _ = build(r, s, r.choice(["single_elder", "single_elder", "couple_elder", "couple_elder", "single", "couple"]), 0.2)
        for person in home["people"]:
            if W in person:
                person[W] = money(r, 300, 12000)
            if person["age"] < 65 or r.random() < 0.3:
                person["is_disabled"] = True
            if r.random() < 0.3:
                person["taxable_private_pension_income"] = money(r, 200, 14000)
        settings = [x for x in own.get(s, []) if meta[x]["type"] == "Enum"]; others = [x for x in own.get(s, []) if meta[x]["type"] != "Enum"]
        for name in r.sample(settings, min(len(settings), r.choice([1, 1, 2]))) + r.sample(others, min(len(others), r.choice([0, 0, 1, 2]))):
            put(r, home, name, meta[name], 0.7)
        homes.append(home)
    return homes


def claim_value(r, name, meta):
    return r.randint(1, 365) if name.endswith("_day") else r.randint(1, 12) if name.endswith("_month") else value_of(r, name, meta)


def unemployment_claims(year, per_state, everything, meta):
    """Laid-off people with a complete claim: the wages of the base period, quarter by quarter, as the state's own inputs ask for them."""
    r = random.Random(f"release claims {year}"); homes = []
    history = [n for n in everything if n.startswith("unemployment_insurance_")]
    for n in range(per_state * len(STATES)):
        s = STATES[n % len(STATES)]; home, _ = build(r, s, r.choice(["single", "couple", "single_parent", "couple_kids"]), 0.5)
        person = home["people"][0]; year_wages = money(r, 7000, 95000); high = round(year_wages * r.uniform(0.26, 0.45), 2); second = round(min(high, year_wages * r.uniform(0.2, 0.3)), 2)
        quarters = min(4, max(r.choice([2, 3, 4]), int(-(-year_wages // high)))) if r.random() < 0.92 else r.choice([1, 2]); weeks = r.choice([14, 18, 20, 26, 35, 45, 52])
        person["weeks_unemployed"] = r.choice([4, 8, 10, 15, 20, 26, 30, 52])
        for name in [x for x in everything if x.startswith(s.lower() + "_ui_") and meta[x]["entity"] == "person"]:
            if re.search("prior|preceding|since|requalif|overlap", name):  # an earlier claim: most people have none
                if r.random() < 0.08 and not name.endswith("date"):
                    person[name] = claim_value(r, name, meta[name])
            elif "quarters_with" in name:
                person[name] = quarters
            elif re.search("base_weeks|credit_weeks|qualifying_weeks", name):
                person[name] = weeks
            elif "base_period_hours" in name:
                person[name] = float(weeks * r.choice([15, 20, 30, 40]))
            elif "full_time_weekly_wage" in name:
                person[name] = round(year_wages / weeks, 2)
            elif re.search("second_high", name):
                person[name] = second
            elif re.search("(two|2)_.*quarter|quarters_wages", name):
                person[name] = round(high + second, 2) if "high" in name else round(year_wages * r.uniform(0.3, 0.55), 2)
            elif re.search("high.*quarter", name):
                person[name] = high
            elif "base_period" in name and "currency" in meta[name]["unit"]:
                person[name] = year_wages
            elif "weekly" in name and "currency" in meta[name]["unit"]:
                if r.random() < 0.45:
                    person[name] = money(r, 20, 600)
            elif not name.endswith("date") and r.random() < 0.12:  # a full date is left at the model's own
                person[name] = claim_value(r, name, meta[name])
        for name in history:
            if r.random() < 0.06:
                person[name] = claim_value(r, name, meta[name])
        homes.append(home)
    return homes


def changed_states(year, states, total, names, meta, plain):
    """More homes where a state's own files differ: ordinary homes of every kind, with several of that state's inputs entered at once."""
    r = random.Random(f"release states {year}"); homes = []
    kinds = [k for k in KINDS if k not in ("ssi_of_a_parent", "ssi_of_a_child")]
    for s in states:
        own = [n for n in names if n.startswith(s.lower() + "_")]
        for _ in range(min(160, total // len(states))):
            shapes, wages, given = KINDS[r.choice(kinds)]
            home, roles = build(r, s, r.choice(shapes), wages)
            for who, name, chance, value in given:
                if who not in ("tax_unit", "spm_unit", "household") and plain(name):
                    for person, role in zip(home["people"], roles):
                        if fits_role(who, role, person["age"]) and r.random() < chance and not (who == "mother" and any("is_pregnant" in p for p in home["people"] if p is not person)):
                            person[name] = value(r)
            for name in r.sample(own, min(len(own), r.choice([0, 1, 2, 4, 8]))):
                put(r, home, name, meta[name])
            homes.append(home)
    return homes
