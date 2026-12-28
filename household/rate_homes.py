"""Made-up households for the marginal tax rate comparison, by part of the run."""
from compare import STANDARD, axis, person, uk_home, us_home

YEAR = "2026"
RATES = ("marginal_tax_rate", "marginal_tax_rate_including_health_benefits")
PLAIN = {"people": RATES, "households": ("household_net_income",), "spm_units": ("snap",)}
OTHER = {
    "people": (*RATES, "marginal_tax_rate_on_capital_gains", "federal_marginal_tax_rate", "state_marginal_tax_rate", "fica_marginal_tax_rate", "cliff_gap"),
    "households": ("household_net_income",),
    "spm_units": ("snap",),
    "tax_units": ("tob_revenue_total", "tob_revenue_oasdi", "tob_revenue_medicare_hi", "employer_ss_tax_income_tax_revenue", "employer_medicare_tax_income_tax_revenue"),
}
EMPLOYER = {
    "gov.contrib.crfb.tax_employer_payroll_tax.in_effect": {"2026-01-01.2100-12-31": True},
}
BOTH_RESPONSES = {
    "gov.simulation.labor_supply_responses.elasticities.substitution.all": {"2026-01-01.2100-12-31": 0.25},
    "gov.simulation.labor_supply_responses.elasticities.income": {"2026-01-01.2100-12-31": -0.05},
}
RESPONSE = {
    **STANDARD,
    "gov.simulation.labor_supply_responses.elasticities.substitution.all": {"2026-01-01.2100-12-31": 0.25},
}


def pay(age, amount, **more):
    return person(YEAR, age, employment_income=amount, **more)


def iowa():
    return us_home(YEAR, "IA", pay(41, 30_000), pay(40, 21_000), children=(7,))


def iowa_by_code():
    """The Iowa couple with the state entered as text, as some callers do."""
    home = iowa(); one = home["households"]["home"]
    del one["state_name"], one["county_fips"]; one["state_code_str"] = {YEAR: "IA"}
    return home


# name: country, home, policy, what the plain request asks for
HOMES = {
    "Iowa couple, two earners, one child": lambda: ("us", iowa(), {}, PLAIN),
    "California single parent with pay, two children": lambda: ("us", us_home(YEAR, "CA", pay(34, 24_000), children=(4, 9)), {}, PLAIN),
    "Texas couple, two earners, one child": lambda: ("us", us_home(YEAR, "TX", pay(38, 28_000), pay(37, 15_000), children=(5,)), {}, PLAIN),
    "New York single parent with pay, one child": lambda: ("us", us_home(YEAR, "NY", pay(30, 22_000), children=(3,)), {}, PLAIN),
    "Minnesota single parent with pay and hours, one child": lambda: ("us", us_home(YEAR, "MN", pay(35, 30_000, weekly_hours_worked=35), children=(6,)), {}, PLAIN),
    "Ohio single parent with pay, one child": lambda: ("us", us_home(YEAR, "OH", pay(33, 16_000), children=(8,)), {}, PLAIN),
    "Pennsylvania self-employed parent, one child": lambda: ("us", us_home(YEAR, "PA", person(YEAR, 39, self_employment_income=27_000), children=(10,)), {}, PLAIN),
    "Virginia retiree with long-term gains": lambda: ("us", us_home(YEAR, "VA", person(YEAR, 70, social_security_retirement=22_000, long_term_capital_gains=12_000)), {}, PLAIN),
    "Texas parent without pay, one child": lambda: ("us", us_home(YEAR, "TX", person(YEAR, 31), children=(4,)), {}, PLAIN),
    "Iowa couple, standard deduction reform": lambda: ("us", iowa(), STANDARD, PLAIN),
    "Iowa couple, chart over pay": lambda: ("us", {**iowa(), "axes": [axis(YEAR, "employment_income", 60_000, count=4)]}, {}, PLAIN),
    "UK couple with pay, two children": lambda: ("uk", uk_home(YEAR, "SCOTLAND", 39, 25_000, 9_000, couple=True, children=(3, 8)), {}, {"people": ("marginal_tax_rate",), "households": ("household_net_income",)}),
    "New Jersey couple with Social Security and pay": lambda: ("us", us_home(YEAR, "NJ", pay(67, 25_000, social_security_retirement=18_000), pay(64, 15_000)), {}, OTHER),
    "Iowa couple, employer payroll tax reform": lambda: ("us", iowa(), EMPLOYER, OTHER),
    "Iowa couple, reform with a labor supply response": lambda: ("us", iowa(), RESPONSE, {**PLAIN, "people": (*RATES, "employment_income_behavioral_response")}),
    "Iowa couple, state entered as text": lambda: ("us", iowa_by_code(), {}, PLAIN),
    "Ohio parent with income from a service business, one child": lambda: ("us", us_home(YEAR, "OH", person(YEAR, 36, sstb_self_employment_income=24_000), children=(6,)), {}, PLAIN),
    "Texas parent, two children, labor supply responses": lambda: ("us", us_home(YEAR, "TX", pay(34, 32_000), children=(4, 9)), BOTH_RESPONSES, {**OTHER, "people": (*OTHER["people"], "employment_income_behavioral_response")}),
    "Indiana parent, one child, labor supply responses": lambda: ("us", us_home(YEAR, "IN", pay(34, 32_000), children=(5,)), BOTH_RESPONSES, {**OTHER, "people": (*OTHER["people"], "employment_income_behavioral_response")}),
}
PARTS = {
    "1": ["Iowa couple, two earners, one child", "California single parent with pay, two children"],
    "2": ["Texas couple, two earners, one child", "New York single parent with pay, one child"],
    "3": ["Minnesota single parent with pay and hours, one child", "Ohio single parent with pay, one child"],
    "4": ["Pennsylvania self-employed parent, one child", "Virginia retiree with long-term gains"],
    "5": ["Texas parent without pay, one child", "Iowa couple, standard deduction reform"],
    "6": ["Iowa couple, chart over pay", "UK couple with pay, two children"],
    "7": ["New Jersey couple with Social Security and pay", "Iowa couple, employer payroll tax reform"],
    "8": ["Iowa couple, reform with a labor supply response"],
    "9": ["Iowa couple, state entered as text"],
    "11": ["Texas parent, two children, labor supply responses"],
    "12": ["Indiana parent, one child, labor supply responses"],
    "10": ["Ohio parent with income from a service business, one child"],
}


def asking(home, asks):
    """The home as a plain request sends it: null for each value to calculate."""
    result = {plural: ({name: dict(one) for name, one in group.items()} if isinstance(group, dict) else group) for plural, group in home.items()}
    for plural, names in asks.items():
        for one in result[plural].values():
            for name in names:
                if name not in one:
                    one[name] = {YEAR: None}
    return result


def cases(part):
    for name in PARTS[part]:
        yield (name, *HOMES[name]())
