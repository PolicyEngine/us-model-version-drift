"""Families whose child tax credit is worked out by hand from the law.

The credit first lowers income tax. The IRS refunds what's left over, up to the smaller of
15% of earnings above $2,500 and a cap for each child (26 U.S.C. 24(d) and (h)). So a family
that owes little tax gets less than the full amount.

Amounts for each year: Rev. Proc. 2019-44 (2020), 2023-34 (2024), 2024-40 and
Public Law 119-21 (2025), 2025-32 (2026), and 2026-35 (2027). 2021 follows 26 U.S.C. 24(i)
as it stood that year.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from modal_app import calculate, child_tax_credit  # noqa: E402

ONE_ADULT, COUPLE = False, True

FAMILIES = [
    # 2026: $2,200 a child, of which up to $1,700 can be refunded. The standard deduction is
    # $32,200 for a couple and $24,150 for a head of household.
    # Income is under the deduction, so there's no tax. The refund is 2 x $1,700, which is
    # less than 15% x $29,500 = $4,425.
    (2026, COUPLE, [5, 12], 32_000, 3_400),
    # Tax is 10% x ($37,000 - $24,150) = $1,285. The refund is 3 x $1,700 = $5,100, which is
    # less than 15% x $34,500 = $5,175.
    (2026, ONE_ADULT, [1, 7, 16], 37_000, 6_385),
    # No tax. The refund is 15% x $9,500.
    (2026, ONE_ADULT, [5], 12_000, 1_425),
    # Tax is 10% x $17,700 + 12% x $8,150 = $2,748, enough to use the whole credit.
    (2026, ONE_ADULT, [5], 50_000, 2_200),
    # Tax is $1,770 + 12% x $13,150 = $3,348, which leaves $5,452 of the $8,800 credit. All of
    # it is refunded: it's less than 4 x $1,700 = $6,800 and than 15% x $52,500 = $7,875.
    (2026, ONE_ADULT, [2, 4, 6, 8], 55_000, 8_800),
    # The credit falls by $50 for each $1,000 over $400,000.
    (2026, COUPLE, [5], 410_000, 1_700),
    # Earnings under $2,500 bring no refund.
    (2026, ONE_ADULT, [5], 2_000, 0),
    (2026, ONE_ADULT, [], 50_000, 0),
    # 2027: $2,300 a child, with a $1,800 cap. The deduction is $33,200, so there's no tax.
    # The refund is 2 x $1,800, less than 15% x $27,500 = $4,125.
    (2027, COUPLE, [5, 12], 30_000, 3_600),
    # 2025: $2,200 a child, with a $1,700 cap. The deduction is $31,500, so there's no tax.
    (2025, COUPLE, [0], 20_000, 1_700),
    # 2024: $2,000 a child, with a $1,700 cap. Tax is 10% x ($24,000 - $21,900) = $210.
    (2024, ONE_ADULT, [5], 24_000, 1_910),
    # 2021: $3,600 for a child under 6 and $3,000 for one aged 6 to 17, all of it refundable.
    (2021, ONE_ADULT, [5, 17], 10_000, 6_600),
    # 2020: $2,000 a child, with a $1,400 cap. The deduction is $18,650, so there's no tax.
    (2020, ONE_ADULT, [5], 15_000, 1_400),
]


@pytest.mark.parametrize("year, married, ages, earnings, credit", FAMILIES)
def test_the_credit_is_what_the_law_gives(year, married, ages, earnings, credit):
    assert child_tax_credit(married, ages, earnings, year) == pytest.approx(credit, abs=0.01)


def test_the_endpoint_returns_the_credit_and_the_year():
    request = {"year": 2026, "isMarried": True, "childAges": [5, 12], "earnings": 32_000}
    result = calculate.local(request)
    assert result["year"] == 2026
    assert result["ctc"] == pytest.approx(3_400, abs=0.01)
