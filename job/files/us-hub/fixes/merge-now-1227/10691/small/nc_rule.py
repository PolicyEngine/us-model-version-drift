"""North Carolina's child care subsidy from the facts of a home, written from the rules and in cents. Reads neither the model nor nc_law.py.

10A NCAC 10 .0905 and manual chapter 5 III.A: every parent or responsible adult at home needs work, training or a finding (unable to work and to give care).
Chapter 5 II (page 3): another adult at home takes the need away only if that adult is able and willing to look after the child.
Chapter 7 II: 200 percent of the poverty line up to age 5 and with special needs, 133 percent from 6 to 12. III.A: parents and their children are the income unit; a child with a caretaker who isn't a parent is a unit of its own, and that caretaker's income doesn't count.
Chapter 7 V.B: a business counts through its gross receipts. Chapter 8 V: the fee is 10 percent of monthly income, rounded down, once for the family; none for protective services care."""
from fractions import Fraction as Q

CENTS = {"WAKE_COUNTY_NC": (1525, 1343, 1256, 455), "DURHAM_COUNTY_NC": (1401, 1259, 1167, 380), "ROBESON_COUNTY_NC": (975, 968, 814, 403)}
LINE = {2025: (15_650, 5_500), 2026: (15_960, 5_680)}
cents = lambda dollars: round(Q(str(dollars)) * 100)  # noqa: E731


def has_reason(a):
    if a.get("wages", 0) > 0:
        return True
    if "receipts" in a:
        if a["receipts"] > 0:
            return True
    elif a.get("business", 0) > 0:
        return True
    if a.get("study") == "school" or a.get("study") == "college" and a.get("college_months", 0) < 20:
        return True
    return bool(a.get("unable") or a.get("plan") or 0 <= a.get("days", -1) < 90)


def year(h):
    parents = [a for a in h["adults"] if a.get("role", "parent") == "parent"]
    carers = parents or [a for a in h["adults"] if a.get("role") == "custodian"]
    need = bool(carers) and all(has_reason(a) for a in carers) and not any(a.get("willing") for a in h["adults"])
    income = sum(cents(a.get(k, 0)) for a in parents for k in ("wages", "business", "other"))
    first, more = LINE[h["year"]]
    poverty = first + more * (len(parents) + len(h["kids"]) - 1)
    free = charged = 0
    bears_fee = False
    for k in h["kids"]:
        special, cps, age = k.get("special"), k.get("cps"), k["age"]
        if age >= (18 if special or cps else 13):
            continue
        limit = round(Q(poverty * 100) * (Q(2) if age < 6 or special else Q(133, 100)) / 12)
        if not cps and round(Q(income, 12)) >= limit:
            continue
        rate = 100 * CENTS[h["county"]][(age >= 2) + (age >= 3) + (age >= 6)]
        paid = min(cents(k["cost"]), rate)
        if cps:
            free += paid
        elif need or special:
            charged += paid
            bears_fee = True
    fee = int(Q(max(income, 0), 1200) / 10) * 100 if bears_fee else 0
    return round(12 * (free + max(charged - fee, 0)) / 100, 2)
