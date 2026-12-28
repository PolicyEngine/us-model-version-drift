"""Made-up households for a second look at the marginal tax rates, by part of the run."""
from compare import axis, person, uk_home, us_home

YEAR = "2026"
RATES = ("marginal_tax_rate", "marginal_tax_rate_including_health_benefits")
WIDE = {
    "people": (*RATES, "marginal_tax_rate_on_capital_gains", "federal_marginal_tax_rate", "state_marginal_tax_rate", "cliff_gap",
               "employment_income_behavioral_response", "capital_gains_behavioral_response"),
    "households": ("household_net_income",), "spm_units": ("snap", "tanf"), "tax_units": ("income_tax", "tob_revenue_oasdi", "tob_revenue_total"),
}
PLAIN = {"people": (*RATES, "marginal_tax_rate_on_capital_gains"), "households": ("household_net_income",), "spm_units": ("snap", "tanf"), "tax_units": ("income_tax",)}
UK = {"people": ("marginal_tax_rate", "adp_daily_living", "adp_mobility", "cdp_care", "pip", "maintenance_loan"), "households": ("household_net_income",), "benunits": ("universal_credit", "child_benefit")}
RESPONSES = {
    "gov.simulation.labor_supply_responses.elasticities.substitution.all": {"2026-01-01.2100-12-31": 0.25},
    "gov.simulation.labor_supply_responses.elasticities.income": {"2026-01-01.2100-12-31": -0.05},
    "gov.simulation.capital_gains_responses.elasticity": {"2026-01-01.2100-12-31": -0.6},
    "gov.irs.income.bracket.rates.1": {"2026-01-01.2100-12-31": 0.12},
}


def chart_with_responses():
    """The varied parent's 2026 pay is null beside the chart, 2025 pay is entered, and the partner has another kind of income."""
    you = {**person(YEAR, 41), "employment_income": {"2025": 20_000, YEAR: None}}
    partner = person(YEAR, 40, self_employment_income=14_000, long_term_capital_gains=3_000)
    home = us_home(YEAR, "IN", you, partner, children=(6,))
    home["people"]["grandparent"] = person(YEAR, 71, social_security_retirement=12_000)
    for plural in ("families", "tax_units", "spm_units"):
        home[plural]["family"]["members"].append("grandparent")
    home["households"]["home"]["members"].append("grandparent"); home["marital_units"]["grandparent"] = {"members": ["grandparent"]}
    return {**home, "axes": [axis(YEAR, "employment_income", 50_000, count=3)]}


def gains_and_last_year():
    """Long-term gains beside an entered total, pay entered for 2025 only."""
    you = {**person(YEAR, 44, long_term_capital_gains=6_000, capital_gains=7_500, weekly_hours_worked=30), "employment_income": {"2025": 31_000}}
    return us_home(YEAR, "MA", you, children=(9,))


def moved_name_entered():
    """One parent's pay under the moved name, for 2025 and 2026, and both years' rates asked for."""
    you = {"age": {YEAR: 37, "2025": 36}, "employment_income_before_lsr": {"2025": 25_000, YEAR: 26_000}, "marginal_tax_rate": {"2025": None, YEAR: None}}
    home = us_home(YEAR, "MI", you, children=(5,))
    home["people"]["child 1"]["age"] = {"2025": 4, YEAR: 5}; home["people"]["child 1"]["is_tax_unit_dependent"] = {"2025": True, YEAR: True}
    for name in ("state_name", "county_fips"):
        home["households"]["home"][name]["2025"] = home["households"]["home"][name][YEAR]
    return home


def scotland():
    """A parent with a PIP award, a child with a DLA award, a student of 19; the tenure isn't entered."""
    home = uk_home(YEAR, "SCOTLAND", 47, 18_000, 7_200, couple=True, children=(8, 19))
    home["people"]["you"].update(pip_dl_category={YEAR: "STANDARD"}, pip_m_category={YEAR: "ENHANCED"}, miscellaneous_income={YEAR: 800})
    home["people"]["child 1"]["dla_sc_category"] = {YEAR: "MIDDLE"}
    home["people"]["child 2"]["in_HE"] = {YEAR: True}
    del home["households"]["home"]["tenure_type"]
    return home


OHIO = {"gov.contrib.states.oh.child_poverty_impact_dashboard.eitc.in_effect": {"2026-01-01.2100-12-31": True}}
CREDIT = {"people": RATES, "households": ("household_net_income",), "spm_units": ("snap",), "tax_units": ("state_income_tax", "eitc", "oh_refundable_credits", "oh_eitc")}

HOMES = {
    "Ohio parent, reform with a refundable state credit": lambda: ("us", us_home(YEAR, "OH", person(YEAR, 33, employment_income=20_000), children=(2,)), OHIO, CREDIT),
    "Indiana family, chart over pay, pay and gains responses": lambda: ("us", chart_with_responses(), RESPONSES, WIDE),
    "Massachusetts parent, gains beside a total, pay for 2025 only": lambda: ("us", gains_and_last_year(), {}, PLAIN),
    "Michigan parent, pay under the moved name, two years": lambda: ("us", moved_name_entered(), {}, PLAIN),
    "Scotland family with disability awards and a student": lambda: ("uk", scotland(), {}, UK),
    "Iowa parent with pay, one child": lambda: ("us", us_home(YEAR, "IA", person(YEAR, 35, employment_income=30_000), children=(7,)), {}, PLAIN),
}
PARTS = {
    "4": ["Ohio parent, reform with a refundable state credit"],
    "1": ["Indiana family, chart over pay, pay and gains responses"],
    "2": ["Massachusetts parent, gains beside a total, pay for 2025 only", "Michigan parent, pay under the moved name, two years"],
    "3": ["Scotland family with disability awards and a student", "Iowa parent with pay, one child"],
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
