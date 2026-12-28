"""The award by hand, from the family as it is. 20 U.S.C. 1070a(a)(2)(D), (b)(1)(A)-(C) and (F); 26 U.S.C. 2(b). Reads no formula of the model.
The Student Aid Index is the entered 8,000 or the model's own index before its cap, because the change doesn't touch it."""
LARGEST, SMALLEST = 7_395, 740
RELATED = ("own child", "sibling", "niece", "mother")


def filing_status(home):
    if home["married"]:
        return "JOINT"
    for p in home["people"]:
        if p["role"] != "dependent":
            continue
        if p["unit"] == 0 and p["relation"] in RELATED:
            return "HEAD_OF_HOUSEHOLD"  # 2(b)(1)(A)(i)-(ii) and (B); nobody here has income of their own
        if p["relation"] == "own child" and p["unit"] == 1 and p["home"] == 0 and p["age"] < 19 and not any(o["relation"] == "other parent" and o["home"] == 0 for o in home["people"]):
            return "HEAD_OF_HOUSEHOLD"  # 2(b)(1)(A)(i): whoever claims the child
    return "SINGLE"


def award(home, index, relations=None):
    """relations: other relationships that fit the same entries, by person ID."""
    people = [dict(p, relation=(relations or {}).get(p["id"], p["relation"])) for p in home["people"]]
    parent = any(p["relation"] == "own child" for p in people)
    single_parent = parent and filing_status(dict(home, people=people)) == "HEAD_OF_HOUSEHOLD"
    largest = 2.25 if single_parent else 1.75
    smallest = 4 if single_parent else 3.5 if parent else 2.75
    g, agi = home["guideline"], home["wage"]
    if agi <= largest * g:
        return LARGEST
    if index >= 2 * LARGEST:
        return 0
    amount = 5 * int((LARGEST - max(index, 0)) / 5 + .5)
    if index < LARGEST and amount >= SMALLEST:
        return amount
    return SMALLEST if agi <= smallest * g else 0


def other_families(home):
    """Relationships that the same entries fit as well: an own child and a younger sibling or niece look alike unless the record decides."""
    student = home["people"][0]
    mine = {i for i in student["parents"] if i}
    filers = {p["id"] for p in home["people"] if p["role"] in ("head", "spouse") and p["unit"] == 0}
    if home["count"]:
        return None
    open_ones = {}
    for p in home["people"]:
        if p["unit"] == 0 and p["role"] == "dependent" and p["relation"] in ("own child", "sibling", "niece"):
            named = {i for i in p["parents"] if i}
            if len(named) < 2 and not named & (mine | filers):
                open_ones[p["id"]] = "sibling" if p["relation"] == "own child" else "own child"
    return open_ones or None
