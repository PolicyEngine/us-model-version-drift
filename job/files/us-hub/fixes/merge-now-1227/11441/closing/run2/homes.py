"""Ten Maine families with child care costs, and one with railroad benefits. Each is a simulation of its own."""


def child(year, age=4, **more):
    base = {"age": age, "is_tax_unit_dependent": True, "immigration_status": "CITIZEN", "childcare_hours_per_day": 8, "childcare_days_per_week": 5}
    return {k: v if isinstance(v, dict) else {year: v} for k, v in {**base, **more}.items()}


def parent(year, **more):
    base = {"age": 32, "weekly_hours_worked_before_lsr": 40}
    return {k: v if isinstance(v, dict) else {year: v} for k, v in {**base, **more}.items()}


def home(year, people, care, county="CUMBERLAND_COUNTY_ME"):
    names = list(people)
    return year, {
        "people": people,
        "spm_units": {"spm": {"members": names, "spm_unit_pre_subsidy_childcare_expenses": {year: care}}},
        "tax_units": {"tax": {"members": names}},
        "families": {"family": {"members": names}},
        "households": {"home": {"members": names, "state_code": {year: "ME"}, "county_str": {year: county}}},
    }


changing_ssi = {f"2026-{m:02d}": amount for m, amount in enumerate([0, 0, 412.37, 412.37, 994, 994, 650.5, 0, 0, 123.45, 994, 994], 1)}
HOMES = {
    "01 parent and child, wages 75,000, 2024": home(2024, {"parent": parent(2024, employment_income=75_000), "child": child(2024)}, 15_000),
    "02 parent and four children, wages 92,967, 2021": home(
        2021, {"parent": parent(2021, employment_income=92_967), **{f"child{i}": child(2021, 1 + i) for i in range(1, 5)}}, 60_000
    ),
    "03 parent and child, wages 30,000, 2023": home(2023, {"parent": parent(2023, employment_income=30_000), "child": child(2023)}, 15_000),
    "04 parent and child, wages 40,000, SSI entered and changing by month, 2026": home(
        2026, {"parent": parent(2026, employment_income=40_000), "child": child(2026, ssi=changing_ssi)}, 15_000
    ),
    "05 parent with wages 20,000 and a disabled child, SSI calculated, 2026": home(
        2026, {"parent": parent(2026, employment_income=20_000), "child": child(2026, is_disabled=True)}, 15_000, "PENOBSCOT_COUNTY_ME"
    ),
    "06 two earners, 80,000.10 and 34,400.25, two children, 2026": home(
        2026,
        {"first": parent(2026, employment_income=80_000.10), "second": parent(2026, employment_income=34_400.25), "child1": child(2026, 2), "child2": child(2026, 5)},
        30_000,
    ),
    "07 parent and child with many small sources of income, 2026": home(
        2026,
        {
            "parent": parent(
                2026, self_employment_income=21_345.67, rental_income=1_234.56, taxable_interest_income=78.91, qualified_dividend_income=45.32, taxable_private_pension_income=2_400.24,
                child_support_received=3_600.36, alimony_income=1_200.12, veterans_benefits=1_999.99, workers_compensation=501.01, unemployment_compensation=2_222.22,
                long_term_capital_gains=333.33, disability_benefits=600.06,
            ),
            "child": child(2026, social_security_survivors=4_812.48),
        },
        15_000,
    ),
    "08 parent and child, self-employment loss of 5,000.55 and wages 32,000, 2026": home(
        2026, {"parent": parent(2026, employment_income=32_000, self_employment_income=-5_000.55), "child": child(2026)}, 15_000, "KENNEBEC_COUNTY_ME"
    ),
    "09 parent and four children, wages 176,931.91, 2026": home(
        2026, {"parent": parent(2026, employment_income=176_931.91), **{f"child{i}": child(2026, 1 + i) for i in range(1, 5)}}, 60_000
    ),
    "10 parent and child, wages 103,718.70, 2026": home(2026, {"parent": parent(2026, employment_income=103_718.70), "child": child(2026)}, 15_000),
    "11 parent and child, wages 30,000, railroad benefits 24,000 with 12,000 of back pay, 2026": home(
        2026,
        {"parent": parent(2026, employment_income=30_000, railroad_benefits=24_000, railroad_benefits_retroactive_lump_sum=12_000), "child": child(2026)},
        15_000,
    ),
}
