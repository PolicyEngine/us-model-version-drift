"""North Carolina's child care subsidy by hand, from the facts of a home. Doesn't import the model.

10A NCAC 10 .0905, .0906, .1004; manual chapters 5 (need), 7 (income limits), 8 (fee); four-star centre rates from October 2023."""
import math

RATES = {"WAKE_COUNTY_NC": (1525, 1343, 1256, 455), "DURHAM_COUNTY_NC": (1401, 1259, 1167, 380), "ROBESON_COUNTY_NC": (975, 968, 814, 403)}
POVERTY = {2025: (15_650, 5_500), 2026: (15_960, 5_680)}  # one person, each further person


def rate(county, age):
    return RATES[county][0 if age < 2 else 1 if age < 3 else 2 if age < 6 else 3]


def reason(a):
    """Work, study, a finding that the adult can't work and can't give care, 90 days after a job, or a signed Work First plan."""
    return a.get("wages", 0) > 0 or a.get("business", 0) > 0 or a.get("study") in ("school", "college") and a.get("college_months", 0) < 20 or a.get("unable", False) or 0 <= a.get("days", -1) < 90 or a.get("plan", False)


def year(h):
    size = len(h["adults"]) + len(h["kids"])
    first, more = POVERTY[h["year"]]
    line = first + more * (size - 1)
    # The income of a caretaker who isn't the child's parent doesn't count (chapter 7, III.C).
    income = sum(a.get("wages", 0) + a.get("business", 0) + a.get("other", 0) for a in h["adults"] if a.get("role", "parent") == "parent")
    need = all(reason(a) for a in h["adults"] if a.get("role", "parent") != "guest")
    paid = waived = 0
    fee_due = False
    for k in h["kids"]:
        special, cps = k.get("special", False), k.get("cps", False)
        young = k["age"] < (18 if special or cps else 13)
        limit = 2.0 if k["age"] < 6 or special else 1.33
        within = cps or round(income / 12, 2) < round(line * limit / 12, 2)
        if not (young and within and (need or special or cps)):
            continue
        amount = min(k["cost"], rate(h["county"], k["age"]))
        if cps:
            waived += amount
        else:
            paid += amount
            fee_due = True
    fee = math.floor(round(max(income, 0) * 0.1 / 12, 6)) if fee_due else 0
    return round(12 * (waived + max(paid - fee, 0)), 2)


def bill_tells(h):
    """Whether one family bill gives the lawful amount whoever's care it pays for: False where the split between the children matters."""
    ages = [k for k in h["kids"] if k["cost"] > 0]
    total = sum(k["cost"] for k in h["kids"])
    open_ = [k for k in h["kids"] if k["age"] < (18 if k.get("special") or k.get("cps") else 13)]
    return len(h["kids"]) == 1 or abs(min(total, sum(rate(h["county"], k["age"]) for k in open_)) - sum(min(k["cost"], rate(h["county"], k["age"])) for k in open_)) < 0.005 and bool(ages)
