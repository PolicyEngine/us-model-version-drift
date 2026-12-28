"""The lawful amounts, worked out from the forms and not from the model's formulas.

Facts taken from the run: federal AGI, medical expenses, the state, local and sales taxes, the standard deduction and whether the return
itemizes. Everything else comes from the entries. With no reported election the filer is taken to deduct the larger tax."""
from math import floor

PEASE_VA = {2024: {"SINGLE": 323_650, "JOINT": 388_400, "HEAD_OF_HOUSEHOLD": 356_000},
            2025: {"SINGLE": 332_700, "JOINT": 399_200, "HEAD_OF_HOUSEHOLD": 365_950},
            2026: {"SINGLE": 340_750, "JOINT": 408_900, "HEAD_OF_HOUSEHOLD": 374_800}}
IA_104 = {"SINGLE": 266_700, "JOINT": 320_000, "HEAD_OF_HOUSEHOLD": 293_350}


def salt_cap(year, agi):
    if year == 2017:
        return float("inf")
    if year < 2025:
        return 10_000
    start, limit = (500_000, 40_000) if year == 2025 else (505_000, 40_400)
    return max(limit - 0.3 * max(agi - start, 0), 10_000)


def gifts(h, year, base):
    base = max(base, 0)
    allowed = min(h["gifts"], (0.5 if year == 2017 else 0.6) * base)
    return max(allowed - (0.005 * base if year >= 2026 else 0), 0)


def thousandths(x):
    return floor(x * 1000 + 0.5 + 1e-9) / 1000


def lawful(h, year, fact):
    agi, income, local, sales = fact["agi"], fact["state_tax"], fact["local_tax"], fact["sales_tax"]
    if h["elect"] == "SALES_TAX" or (not h["elect"] and sales > income + local):
        holds_sales, line_5a = True, max(sales, 0)
    else:
        holds_sales, line_5a = False, max(income + local, 0)
    state_part = 0 if holds_sales else max(line_5a - local, 0)
    cap, prop, itemizes = salt_cap(year, agi), h["real"] + h["personal"], fact["itemizes"]
    salt = min(cap, line_5a + prop)
    medical = max(fact["medical"] - 0.075 * max(agi, 0), 0)
    other = medical + gifts(h, year, agi)
    itemized = other + salt
    above_standard = max(itemized - fact["standard"], 0)
    s = h["state"]
    if s == "VA":
        # Conformity Worksheet, Schedule A lines 4 to 19, Limited Itemized Deduction Worksheet.
        base = agi + h["add"] - h["sub"]
        line_4 = max(fact["medical"] - 0.10 * max(base, 0), 0)
        line_14 = gifts(h, year, base)
        excess = base - PEASE_VA[year][h["status"]]
        capped = min(line_5a, cap)
        if excess <= 0:
            result = line_4 + line_14 + prop + (capped if holds_sales else 0)
        else:
            one = line_4 + line_14 + prop + capped
            three = one - line_4
            if three <= 0:
                result = one - (0 if holds_sales else capped)
            else:
                nine = min(0.8 * three, 0.03 * excess)
                result = one - nine
                if not holds_sales:
                    result -= capped - capped * thousandths(nine / three)
                    if one - capped <= 0.005:  # only income tax: enter zero
                        result = 0
        result = max(result, 0)
    elif s == "CO":
        a = state_part if state_part + prop <= salt else max(salt - prop, 0)
        result = min(a, above_standard) if itemizes else 0
    elif s == "MD":
        result = other + (salt if holds_sales else min(prop, cap))
        if year >= 2025:
            result = max(result - 0.075 * max(agi - 200_000, 0), 0)
    elif s == "MO":
        total = line_5a + prop
        result = state_part if total <= cap else cap * state_part / total
    elif s == "MT":
        result = min(max(min(state_part, salt - local - prop), 0), above_standard) if itemizes else 0
    elif s == "OR":
        result = other + min(cap, prop + (0 if holds_sales else local))
    elif s == "UT":
        if not itemizes:
            result = fact["standard"]
        elif holds_sales:
            result = itemized
        else:
            result = itemized - (min(line_5a, 10_000) if year < 2026 else min(line_5a, max(salt - prop, 0)))
    elif s == "NE":
        takes_off = 0 if holds_sales else line_5a
        if not h["elect"] and salt <= min(cap, prop + sales):
            takes_off = 0  # the sales tax gives the same federal deduction, so the filer takes that
        result = max(itemized - takes_off, 0)
    elif s == "IA" and year <= 2022:
        # Schedule A lines 1 to 26 and, for 2018, IA 104.
        if year == 2017 and agi > 261_500:
            return line_5a, None
        line_3 = max(fact["medical"] - (0.10 if year <= 2019 else 0.075) * max(agi, 0), 0)
        total = line_3 + h["real"] + h["personal"] + gifts(h, year, agi)
        if year >= 2018 and itemizes and holds_sales:
            total += line_5a
        result = total
        if year == 2018 and agi > IA_104[h["status"]]:
            two = state_part
            five = max(total + two - line_3, 0)
            eleven = min(0.8 * five, 0.03 * (agi - IA_104[h["status"]]))
            if five > 0:
                result = total + two - eleven - two * thousandths((five - eleven) / five)
    else:
        return line_5a, None
    return line_5a, result
