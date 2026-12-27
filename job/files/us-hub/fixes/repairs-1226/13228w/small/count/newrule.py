"""This round's rule by hand, in whole cents: an amount entered as already paid beside weekly earnings for last year, with last year's start day or its weeks out of work left out (blank or zero). Nothing here imports the model."""
from math import ceil


def look(rules, e, y):
    """None if the rule doesn't ask. Otherwise (would last year's weeks and earnings give the amount, the amount for this year). The first is only information: the rule doesn't use it."""
    last, this = e.get(y - 1), e[y]
    paid = this.get("paid_entered") or 0
    if not last or (last["day"] and last["weeks"]) or this["day"] >= 0 or paid <= 0 or (last["earned"] or 0) <= 0 or ("gives" in last and "earned" not in last["gives"]):
        return None
    z = rules.terms(this, rules.first_day(e, y))
    week, pay = rules.a_week(z["w"], last["earned"]), rules.a_week(z["w"], this["earned"])
    n = min(max((last["weeks"] or 0) - 1, 0), 16)
    explained = min(n * week, z["most"])
    is_explained = explained > 0 and round(paid / 100) == explained
    if not z["ok"]:
        return is_explained, 0.0
    fewest = ceil(paid / 100 / z["w"])
    left = min(min(this["weeks"], max(16 - fewest, 0)) * pay, max(z["most"] - paid / 100, 0))
    return is_explained, float(min(left, float(rules.model(e, y, "main"))))
