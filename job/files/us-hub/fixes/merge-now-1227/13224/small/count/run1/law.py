"""The lawful Florida cash aid of a made-up home for one year, from the facts and not from the entries. It doesn't import the model.

Written before any result. In whole cents. From section 414.095(10) to (12), section 414.075(1), rules 65A-4.208 and 65A-4.220 and DCF manual 2220.0409, 2420.0304 to .0315:
- The group: every minor child (under 18, or 18 in high school), its brothers and sisters who are minors, and its parents in the home. Nobody on SSI.
- Savings of the group above $2,000 end the grant. Savings of somebody on SSI or of a grown child aren't the group's.
- Wages of the parents: less $90 each, plus other income, below the standard: then $200 and one-half come off. If not, only the $90.
- Support and benefits of the people in the group count in full.
- The deficit is cut to whole dollars. Less than $10 isn't paid.
Only for homes with one family: one or two parents, their children, and nobody else.
"""
STANDARD = {1: (95, 153, 180), 2: (158, 205, 241), 3: (198, 258, 303), 4: (254, 309, 364), 5: (289, 362, 426), 6: (346, 414, 487)}


def cents(x):
    return int(x * 100 + 0.5)


def month(home):
    people = home["people"]
    child = [p["child"] and (p["age"] < 18 or (p["age"] == 18 and p["school"])) for p in people]
    if not any(child):
        return 0
    group = [(p, c) for p, c in zip(people, child) if (c or not p["child"]) and not p["ssi"]]
    if not group:
        return 0
    if cents(sum(sum(p["savings"]) for p, c in group)) > 200000:
        return 0
    rent = cents(sum(p["rent"] for p in people))
    standard = 100 * STANDARD[len(group)][0 if rent == 0 else 1 if rent <= 5000 else 2]
    wages = [cents(p["wages"]) for p, c in group if not c]
    other = sum(cents(p["support"]) for p, c in group)
    counted = sum(max(w - 9000, 0) for w in wages) + other
    if counted < standard:
        counted = sum(max(w - 20000, 0) / 2 for w in wages) + other
    grant = int(max(standard - counted, 0) // 100)
    return grant if grant >= 10 else 0
