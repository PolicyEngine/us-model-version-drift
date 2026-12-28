"""The state's rule by hand (BEM 205, pages 1 and 2; BEM 703, page 17; RFT 270, pages 3 to 5). Reads who the people are, never what is entered. Uses no model."""
RATE = {"infant": 7.15, "pre": 5.05, "school": 4.90}
HOURS = 90
ENTRY = {"apr": [2608, 3526, 4442, 5358, 6276, 7192, 8108, 9026, 9942, 10858], "oct": [2660, 3606, 4554, 5500, 6446, 7394, 8340, 9286, 10234, 11180]}
FIRST = {"apr": [1304, 1763, 2221, 2679, 3138, 3596, 4054, 4513, 4971, 5429], "oct": [1330, 1803, 2277, 2750, 3223, 3697, 4170, 4643, 5117, 5590]}


def group(home):
    """Children in care; their parents and stepparents; other children under 18 of anybody in the group; those children's parents and stepparents."""
    by = {p["name"]: p for p in home["people"]}
    inside = {p["name"] for p in home["people"] if p["care"]}
    while True:
        more = set()
        for n in inside:
            p = by[n]
            if p["care"] or p["age"] < 18:
                for q in p["parents"]:
                    if q in by:
                        more |= {q, *([by[q]["spouse"]] if by[q]["spouse"] in by else [])}
        for p in home["people"]:
            couple = {q for q in p["parents"]} | {by[q]["spouse"] for q in p["parents"] if q in by and by[q]["spouse"]}
            if p["age"] < 18 and couple & inside:
                more.add(p["name"])
        if more <= inside:
            return inside
        inside |= more


def month(size, yearly_income, home, table):
    """The month's aid for a one-star center, 90 hours each two weeks, bills above the state's rate."""
    k, income = min(size, 10) - 1, round(yearly_income / 12, 6)
    care = [p for p in home["people"] if p["care"]]
    if not care or income > ENTRY[table][k]:
        return 0.0
    rate = lambda a: RATE["infant" if a < 2.5 else "pre" if a < 5 else "school"]  # noqa: E731
    full = sum(rate(p["age"]) * HOURS * 26 / 12 for p in care)
    pays = 15 if income > FIRST[table][k] else 0
    return round(full - min(pays * len(care), LIMIT.get(pays, 0)) * 26 / 12, 2)


LIMIT = {15: 45}


def amounts(home, outside):
    """April and October for the group that is left without `outside`."""
    stay = [p for p in home["people"] if p["name"] not in outside]
    size, income = len(stay), sum(p["wage"] for p in stay)
    return [month(size, income, home, t) for t in ("apr", "oct")]


def lawful(home):
    g = group(home)
    return amounts(home, {p["name"] for p in home["people"]} - g)
