"""Draws 1,000 independent students for 2026: the family as it is (truth) and what a user enters about it. Knows no limits and no law."""
import json, random, sys

GUIDELINE = {n: 15_060 + 5_380 * (n - 1) for n in range(1, 9)}  # HHS 2024, 48 states
EDGES = (1.75, 2.25, 2.75, 3.5, 4)


def draw(rng, number):
    ids = iter(range(number * 10 + 1, number * 10 + 10))
    outside = {}
    # A parent outside the household: the same person has the same ID.
    absent = lambda who: outside.setdefault(who, 5_000_000 + number * 10 + len(outside))
    kind = rng.choices(["alone", "own children on the return", "supports others", "other parent claims, same home", "other parent claims, other home", "married, own children",
                        "married, no dependents", "married, supports others", "own child and others"], [14, 32, 14, 7, 7, 14, 3, 5, 4])[0]
    married = kind.startswith("married")
    own = "own child" in kind
    age = rng.randint(24, 55)
    student = dict(role="head", id=next(ids), age=age, relation="student", parents=[], unit=0, home=0)
    people = [student]
    spouse = None
    if married:
        spouse = dict(role="spouse", id=next(ids), age=max(20, age + rng.randint(-6, 6)), relation="spouse", parents=[], unit=0, home=0)
        people.append(spouse)
    record = rng.choices(["complete", "half", "absent"], [40, 30, 30])[0]
    other = None
    elsewhere = "claims" in kind
    if elsewhere:
        other = dict(role="head", id=next(ids), age=age + rng.randint(-5, 5), relation="other parent", parents=[], unit=1, home=0 if "same home" in kind else 1)
    own_children = []
    if own or elsewhere:
        for _ in range(rng.choices([1, 2, 3], [60, 30, 10])[0]):
            top = max(0, min(age - 16, 30))
            years = rng.randint(0, min(top, 18)) if rng.random() < .85 else rng.randint(0, top)
            child = dict(role="dependent", id=next(ids), age=years, relation="own child", parents=[], unit=1 if elsewhere else 0, home=0, half=rng.choice(["student", "other"]))
            parent = other["id"] if other else spouse["id"] if spouse and rng.random() < .85 else absent("ex")
            child["true_parents"] = [student["id"], parent]
            own_children.append(child)
    if other:
        people.append(other)
    people += own_children
    if "others" in kind:
        for _ in range(rng.choices([1, 2], [80, 20])[0]):
            relation = rng.choices(["sibling", "niece", "mother", "unrelated"], [45, 20, 25, 10])[0]
            person = dict(role="dependent", id=next(ids), relation=relation, parents=[], unit=0, home=0, half="other")
            if relation in ("sibling", "niece"):
                person["age"] = rng.randint(1, 18)
                person["true_parents"] = [absent("mother"), absent("father")] if relation == "sibling" else [absent("sister"), absent("brother-in-law")]
            elif relation == "mother":
                person["age"] = age + rng.randint(18, 35)
                person["true_parents"] = [absent("grandmother"), absent("grandfather")]
            else:
                person["age"] = rng.randint(18, 60)
                person["true_parents"] = [absent("a"), absent("b")]
            people.append(person)
    # What the user enters about parents.
    for p in people:
        if "true_parents" in p and record != "absent":
            a, b = p["true_parents"]
            p["parents"] = [a, b] if record == "complete" else [a if p["half"] == "student" else b] if p["relation"] == "own child" else [a]
            if rng.random() < .3:
                p["parents"] = ([0] if len(p["parents"]) == 1 else []) + p["parents"][::-1]
    if any(p["relation"] == "sibling" and p["parents"] for p in people) and rng.random() < .5:
        student["parents"] = [absent("mother"), absent("father")] if record == "complete" else [absent("mother")]
    at_home = sum(1 for c in own_children if c["home"] == 0)
    count = at_home if at_home and rng.random() < .4 else 0
    size = sum(1 for p in people if p["unit"] == 0)
    g = GUIDELINE[size]
    lucky = rng.random()
    wage = round(g * rng.choice(EDGES)) + (0 if lucky < .1 else 1) if lucky < .2 else round(g * rng.uniform(.9, 4.3))
    return dict(number=number, kind=kind, record=record, married=married, people=people, count=count, wage=wage, size=size, guideline=g,
                state=rng.choice(["CA", "TX", "NY", "FL", "OH", "PA"]), index=8_000 if rng.random() < .6 else None, status_entered=rng.random() < .25, related_flag=rng.random() < .7)


if __name__ == "__main__":
    rng = random.Random(11950)
    json.dump([draw(rng, n + 1) for n in range(1000)], open(sys.argv[1], "w"))
