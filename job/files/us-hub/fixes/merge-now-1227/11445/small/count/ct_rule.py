"""The change's own rule by hand, from the entries of a home, in several wordings for the rest of a family total. Nothing here reads the model.

main: what main does (the sum of the rates of the children under the age limit against the family total; no total, no payment; it knows no second parent).
pooled: what the new commit does (the eligible children's part against the sum of their rates, which is the same as a split by their rates).
equal: once a child's charge is entered, each other child gets the same part, held against that child's own rate. all_equal: the same with only a family total too.
by_hours: as pooled, but children who aren't eligible take their part by hours of care instead of by head."""
import ct_law as L
from ct_homes import COVERED, FULL, KEEP

WORDINGS = ("main", "pooled", "equal", "all_equal", "by_hours")


def at(kid, name, month):
    """What is entered for the child for this month; an entry for a month stands for that month alone."""
    value = kid["second"].get(name, 0)
    return value.get(month, 0) if isinstance(value, dict) else value


def year_total(home, wording):
    kids = home["kids"]
    every = range(len(kids))
    entered = [k["entry"] for k in kids]
    paid_by_adults = home["on_adult"] or 0
    total_entered = (home["total"] or 0) / 12
    bill = total_entered or (0 if wording == "main" else sum(e or 0 for e in entered) + paid_by_adults)
    seen = [k["hours"] if k["hours_entered"] else 0 for k in kids]
    own = [e is not None and not k["parent"] for k, e in zip(kids, entered)]
    known = [e if o else 0 for e, o in zip(entered, own)]
    rest = max(bill - sum(known), 0)
    split = wording == "all_equal" or wording == "equal" and any(own)
    total = 0
    for month in range(1, 13):
        rate, eligible = [], []
        for k, h in zip(kids, seen):
            covered = 0
            if wording != "main" and not at(k, KEEP, month):
                covered = h if at(k, FULL, month) else at(k, COVERED, month)
            blocked = wording != "main" and not at(k, KEEP, month) and bool(at(k, FULL, month) or h and at(k, COVERED, month) >= h)
            eligible.append(L.able(k) and not blocked)
            rate.append(L.cap(k["age"], max(h - covered, 0), home["county"], home["year"], month) * (1.25 if k["disabled"] else 1) if eligible[-1] else 0)
        if wording == "main":
            cost = min(sum(rate), bill)
        else:
            in_care = [eligible[i] or kids[i]["age"] < 18 and seen[i] > 0 for i in every]
            takers = [i for i in every if in_care[i] and not own[i]] or [i for i in every if in_care[i] and known[i] == 0]
            cost = sum(map(min, rate, known))
            if takers and split:
                cost += sum(min(rate[i], rest / len(takers)) for i in takers)
            elif takers:
                part = sum(eligible[i] for i in takers) / len(takers)
                if wording == "by_hours" and all(seen[i] for i in takers):
                    part = sum(seen[i] for i in takers if eligible[i]) / sum(seen[i] for i in takers)
                cost += min(sum(rate[i] for i in takers), rest * part)
            cost = min(cost, bill)
        total += max(cost - L.fee(home["pay"], len(home["people"]), home["year"]), 0) if any(eligible) else 0
    return round(total, 2)
