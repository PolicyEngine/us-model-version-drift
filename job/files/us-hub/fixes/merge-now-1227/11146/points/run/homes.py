"""Households: named ones worked out by hand from the forms, and random ones with a fixed seed."""
import random

TARGET = {"VA": "va_itemized_deductions", "CO": "co_state_addback", "MD": "md_itemized_deductions", "MO": "mo_net_state_income_taxes",
          "MT": "mt_state_income_tax_itemized_add_back", "OR": "or_itemized_deductions", "UT": "ut_federal_deductions_for_taxpayer_credit",
          "NE": "ne_itemized_deductions", "IA": "ia_itemized_deductions_unit", "VT": "vt_2017_itemized_deduction_addback",
          "ID": "id_salt_deduction", "NM": "nm_salt_add_back", "SC": "sc_state_tax_addback", "HI": "hi_salt_deduction"}
BLANK = dict(status="SINGLE", age=42, wages=0, second=0, pension=0, medical=0, gifts=0, real=0, personal=0, mortgage=0, inc=0, loc=0, sal=0, elect=None, add=0, sub=0)


def home(name, state, year, expect, **facts):
    return {**BLANK, "name": name, "state": state, "year": year, "expect": expect, **facts}


NAMED = [
    home("CO-1 unreported, sales larger", "CO", 2024, 0, wages=90_000, gifts=20_000, inc=4_000, sal=5_000),
    home("CO-2 unreported, income larger", "CO", 2024, 5_000, wages=90_000, gifts=20_000, inc=5_000, sal=4_000),
    home("CO-3 cap binds, property first", "CO", 2024, 3_000, wages=140_000, gifts=20_000, inc=6_000, sal=1_000, real=7_000),
    home("CO-4 elected sales", "CO", 2024, 0, wages=90_000, gifts=20_000, inc=4_000, sal=3_000, elect="SALES_TAX"),
    home("MT-1 negative elected income tax", "MT", 2025, 0, wages=80_000, gifts=25_000, inc=-100, sal=1_000, elect="INCOME_TAX"),
    home("MT-2 income tax", "MT", 2025, 5_000, wages=120_000, gifts=20_000, inc=5_000, real=6_000, personal=500),
    home("MT-3 income tax above the ceiling", "MT", 2025, 4_250, wages=120_000, gifts=15_000, inc=5_000),
    home("OR-1 tie, sales elected", "OR", 2025, 25_000, wages=120_000, gifts=20_000, real=5_000, inc=3_000, loc=1_000, sal=4_000, elect="SALES_TAX"),
    home("OR-2 tie, income elected", "OR", 2025, 26_000, wages=120_000, gifts=20_000, real=5_000, inc=3_000, loc=1_000, sal=4_000, elect="INCOME_TAX"),
    home("OR-3 lines 5 to 7", "OR", 2025, 26_500, wages=120_000, gifts=20_000, real=5_000, personal=500, inc=3_000, loc=1_000),
    home("VA-1 2026 limited, sales larger", "VA", 2026, 53_222.50, wages=400_000, medical=60_000, real=24_000, inc=5_000, sal=11_000),
    home("VA-2 2026 limited, income larger", "VA", 2026, 42_783.50, wages=400_000, medical=60_000, real=24_000, inc=11_000, sal=5_000),
    home("VA-3 no personal property tax", "VA", 2025, 15_000, wages=100_000, gifts=10_000, real=5_000, inc=4_500, elect="INCOME_TAX"),
    home("VA-4 the same with 1,500", "VA", 2025, 16_500, wages=100_000, gifts=10_000, real=5_000, personal=1_500, inc=4_500, elect="INCOME_TAX"),
    home("VA-5 elected sales keeps line 5a", "VA", 2024, 33_000, wages=120_000, gifts=24_000, real=2_000, inc=4_000, sal=7_000, elect="SALES_TAX"),
    home("VA-6 conformity addition and medical", "VA", 2025, 31_000, wages=100_000, gifts=20_000, medical=22_000, add=10_000, inc=4_000),
    home("VT-1 income tax", "VT", 2017, 5_000, wages=100_000, gifts=12_000, real=4_000, inc=5_000, sal=2_000),
    home("VT-2 elected sales", "VT", 2017, 0, wages=100_000, gifts=12_000, real=4_000, inc=5_000, sal=2_000, elect="SALES_TAX"),
    home("VT-3 with other deductions", "VT", 2017, 19_125, wages=150_000, gifts=12_000, real=20_000, mortgage=10_000, inc=5_000, sal=2_000),
    home("IA-1 2018 unreported, sales larger", "IA", 2018, 31_000, wages=100_000, gifts=6_000, real=8_000, mortgage=14_000, inc=1_000, sal=3_000),
    home("IA-2 2018 elected sales", "IA", 2018, 31_000, wages=100_000, gifts=6_000, real=8_000, mortgage=14_000, inc=1_000, sal=3_000, elect="SALES_TAX"),
    home("IA-3 2018 elected income", "IA", 2018, 28_000, wages=100_000, gifts=6_000, real=8_000, mortgage=14_000, inc=1_000, sal=3_000, elect="INCOME_TAX"),
    home("IA-4 2022 unreported, sales larger", "IA", 2022, 31_000, wages=100_000, gifts=6_000, real=8_000, mortgage=14_000, inc=1_000, sal=3_000),
    home("IA-5 2021 federal standard deduction", "IA", 2021, 6_000, wages=100_000, real=2_000, mortgage=4_000, inc=1_000, sal=3_000, elect="SALES_TAX"),
    home("IA-6 2021 no personal property tax", "IA", 2021, 28_000, wages=100_000, gifts=6_000, real=8_000, mortgage=14_000, inc=4_000),
    home("IA-7 2021 the same with 1,500", "IA", 2021, 29_500, wages=100_000, gifts=6_000, real=8_000, mortgage=14_000, personal=1_500, inc=4_000),
    home("IA-8 2018 limitation, federal standard", "IA", 2018, 5_456, wages=300_000, gifts=6_000, inc=5_000, sal=1_000),
    home("IA-9 2017 sales elected, not allowed", "IA", 2017, 24_000, wages=100_000, medical=15_000, gifts=19_000, inc=1_000, sal=2_500, elect="SALES_TAX"),
    home("UT-1 tie, sales elected", "UT", 2025, 27_000, wages=100_000, gifts=20_000, real=3_000, inc=4_000, sal=4_000, elect="SALES_TAX"),
    home("UT-2 tie, income elected", "UT", 2025, 23_000, wages=100_000, gifts=20_000, real=3_000, inc=4_000, sal=4_000, elect="INCOME_TAX"),
    home("MO-1 unreported, sales larger", "MO", 2025, 0, wages=171_400, gifts=24_568, real=20_000, inc=3_428, sal=14_000),
    home("MO-2 income larger", "MO", 2025, 7_000, wages=120_000, gifts=24_000, real=2_000, inc=7_000, sal=4_000),
    home("MO-3 cap binds", "MO", 2024, 10_000 * 6 / 14, wages=120_000, gifts=24_000, real=8_000, inc=6_000, sal=1_000),
    home("MD-1 personal property", "MD", 2024, 39_500, wages=120_000, gifts=30_000, real=8_000, personal=1_500, inc=5_000, loc=3_000, sal=1_000),
    home("MD-2 elected sales", "MD", 2025, 40_500, wages=120_000, gifts=30_000, real=8_000, personal=1_500, inc=5_000, loc=3_000, sal=1_000, elect="SALES_TAX"),
    home("MD-3 unreported, sales larger", "MD", 2025, 33_000, wages=120_000, gifts=24_000, real=2_000, inc=4_000, sal=7_000),
    home("NE-1 elected income", "NE", 2025, 20_000, wages=100_000, gifts=20_000, inc=1_000, sal=4_000, elect="INCOME_TAX"),
    home("NE-2 elected sales", "NE", 2025, 21_000, wages=100_000, gifts=20_000, inc=4_000, sal=1_000, elect="SALES_TAX"),
    home("ID-1 unreported", "ID", 2025, 4_000, wages=90_000, gifts=20_000, real=5_000, inc=3_000, sal=4_000),
    home("ID-2 elected income", "ID", 2025, 3_000, wages=90_000, gifts=20_000, real=5_000, inc=3_000, sal=4_000, elect="INCOME_TAX"),
    home("NM-1 unreported", "NM", 2025, 4_000, wages=90_000, gifts=20_000, inc=3_000, sal=4_000),
    home("NM-2 elected income", "NM", 2025, 3_000, wages=90_000, gifts=20_000, inc=3_000, sal=4_000, elect="INCOME_TAX"),
    home("SC-1 unreported", "SC", 2025, 4_000, wages=90_000, gifts=20_000, inc=3_000, sal=4_000),
    home("SC-2 elected income", "SC", 2025, 3_000, wages=90_000, gifts=20_000, inc=3_000, sal=4_000, elect="INCOME_TAX"),
    home("HI-1 unreported", "HI", 2025, 9_000, wages=90_000, gifts=20_000, real=5_000, inc=3_000, sal=4_000),
    home("HI-2 elected income", "HI", 2025, 8_000, wages=90_000, gifts=20_000, real=5_000, inc=3_000, sal=4_000, elect="INCOME_TAX"),
    # The limits themselves.
    home("VA at the 2026 threshold", "VA", 2026, 24_000, wages=340_750, medical=0, gifts=1_703.75, real=24_000, inc=11_000, sal=5_000),
    home("VA medical at 10%", "VA", 2025, 25_000, wages=100_000, medical=10_000, gifts=20_000, real=5_000, inc=4_500),
    home("VA medical 1 above 10%", "VA", 2025, 25_001, wages=100_000, medical=10_001, gifts=20_000, real=5_000, inc=4_500),
    home("CO tie", "CO", 2025, 5_000, wages=90_000, gifts=30_000, inc=5_000, sal=5_000),
    home("CO sales one cent above", "CO", 2025, 0, wages=90_000, gifts=30_000, inc=5_000, sal=5_000.01),
    home("CO sales one cent below", "CO", 2025, 5_000, wages=90_000, gifts=30_000, inc=5_000, sal=4_999.99),
    home("MD property taxes 1 above the cap", "MD", 2024, 40_000, wages=120_000, gifts=30_000, real=8_000, personal=2_001, inc=5_000),
]


def random_homes(seed=20261228, each=70):
    r = random.Random(seed)
    k = lambda low, high, step=1: r.randrange(low, high, step)
    maybe = lambda chance, value: value if r.random() < chance else 0
    out = []
    for state, years in [("VA", (2024, 2025, 2026)), ("CO", (2024, 2025, 2026)), ("MD", (2024, 2025, 2026)), ("MO", (2024, 2025, 2026)), ("MT", (2024, 2025, 2026)),
                         ("OR", (2024, 2025, 2026)), ("UT", (2024, 2025, 2026)), ("NE", (2022, 2024, 2025, 2026)), ("IA", (2017, 2018, 2019, 2020, 2021, 2022)), ("VT", (2017,))]:
        for year in years:
            for n in range(each):
                high = 250_000 if year == 2017 else 470_000
                w = maybe(0.85, k(30_000, high, 50))
                kind = r.choice(["SINGLE", "SINGLE", "JOINT", "HEAD_OF_HOUSEHOLD"])
                second = maybe(0.5, k(10_000, 90_000, 50)) if kind == "JOINT" and w < high - 90_000 else 0
                old = w == 0 or r.random() < 0.15
                pension = k(15_000, 150_000, 50) if w == 0 else 0
                agi = w + second + pension
                out.append(home(f"{state}{year}-{n}", state, year, None, status=kind, age=k(67, 85) if old else k(26, 60), wages=w, second=second, pension=pension,
                                medical=maybe(0.45, k(1_000, 60_000)), gifts=min(maybe(0.8, k(500, 40_000)), int(agi * 0.45)), real=maybe(0.7, k(500, 25_000)),
                                personal=maybe(0.5, k(50, 3_500)), mortgage=maybe(0.5, k(1_000, 25_000)),
                                inc=maybe(0.92, k(200, max(int(agi * 0.07), 300))), loc=maybe(0.25, k(50, 3_000)) if state in ("MO", "OR", "MD") else 0,
                                sal=maybe(0.92, k(200, 9_000)), elect=r.choice([None, None, None, "INCOME_TAX", "SALES_TAX"]),
                                add=maybe(0.2, k(500, 20_000)) if state == "VA" else 0, sub=maybe(0.2, k(500, 12_000)) if state == "VA" else 0))
    return out
