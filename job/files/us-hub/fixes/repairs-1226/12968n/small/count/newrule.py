"""This round's rule by hand, in whole cents: an amount entered as already paid, last year's start day blank and weekly earnings entered for last year. Nothing here imports the model."""
from math import ceil


def look(rules, e, y):
    """None if the rule doesn't ask. Otherwise (explained, amount)."""
    last, this = e.get(y - 1), e[y]
    paid = this.get("paid_entered") or 0
    if not last or last["day"] or this["day"] >= 0 or paid <= 0 or (last["earned"] or 0) <= 0 or ("gives" in last and "earned" not in last["gives"]):
        return None
    z = rules.terms(this, rules.first_day(e, y))
    week, pay = rules.a_week(z["w"], last["earned"]), rules.a_week(z["w"], this["earned"])
    n = min(max((last["weeks"] or 0) - 1, 0), 16)
    explained = min(n * week, z["most"])
    is_explained = explained > 0 and round(paid / 100) == explained
    if not z["ok"]:
        return is_explained, 0.0
    used = ceil(explained / week) if is_explained else ceil(paid / 100 / z["w"])
    left = min(min(this["weeks"], max(16 - used, 0)) * pay, max(z["most"] - paid / 100, 0))
    return is_explained, float(left if is_explained else min(left, float(rules.model(e, y, "main"))))
