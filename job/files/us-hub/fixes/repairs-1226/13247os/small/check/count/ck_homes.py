"""Made-up Florida homes with one or two members without an eligible immigration status, yearly amounts in whole cents. Fixed seed."""
import random

R = random.Random(77160)


def one(group, month):
    grown = R.choices((1, 2, 3), (35, 50, 15))[0]
    kids = R.choices(range(0, 8), (8, 22, 26, 19, 12, 7, 4, 2))[0]
    if grown + kids < 2:
        kids = 1
    people = [{"age": R.randint(22, 52), "bad": False} for _ in range(grown)] + [{"age": R.randint(1, 16), "bad": False, "kid": True} for _ in range(kids)]
    people[0]["bad"] = True
    if grown > 1 and grown + kids > 2 and R.random() < 0.35:
        people[1]["bad"] = True
    owner = False
    for i, p in enumerate(people[:grown]):
        if group == "own work with costs" and i == 0:
            gross = R.randint(900_000, 4_500_000)
            p.update(own=gross, costs=R.randint(5_000, gross // 2))
            owner = True
        elif not owner and R.random() < 0.12:
            p["own"] = R.randint(300_000, 4_000_000)
            owner = True
        elif i == 0 or R.random() < 0.7:
            p["wages"] = R.randint(200_000, 4_200_000)
        if R.random() < 0.15:
            p["alimony"] = R.randint(20_000, 900_000)
        if R.random() < 0.10:
            p["support"] = R.randint(30_000, 600_000)
    rent = R.choice((0, R.randint(20_000, 220_000) * 12, R.randint(240_000, 2_600_000)))
    care = R.choice((0, R.randint(5_000, 110_000) * 12, R.randint(60_000, 1_300_000))) if kids else 0
    return {"group": group, "month": month, "state": "FL", "people": people, "rent": rent, "care": care, "allowance": R.choice((0, 0, 437))}


def kids(*ages):
    return [{"age": a, "bad": False, "kid": True} for a in ages]


def adult(bad=True, **money):
    return {"age": 35, "bad": bad, **money}


def named():
    out = []

    def add(name, people, rent=0, care=0, state="FL"):
        out.append({"group": "named", "name": name, "month": 0, "state": state, "people": people, "rent": rent, "care": care, "allowance": 0})

    four = (9, 7, 5, 3)
    for care in (296244, 296256, 296268):
        add(f"family of five, care {care / 1200:.2f} a month", [adult(wages=1800030), *kids(*four)], care=care)
    for rent in (731844, 731856, 731868):
        add(f"family of five, rent {rent / 1200:.2f} a month", [adult(wages=1800000), *kids(*four)], rent=rent)
    for paid in (190476, 190477, 190478):
        add(f"family of five, support paid {paid / 100:.2f} a year", [adult(wages=1800000, support=paid), *kids(*four)])
    for own in (1800051, 1800052, 1800053):
        add(f"family of five, own work {own / 100:.2f} and alimony", [adult(own=own, alimony=394477), *kids(*four)])
    for rent in (909252, 909264, 909276):
        add(f"two parents who can't get SNAP, three children, rent {rent / 1200:.2f}", [adult(wages=1200000), adult(wages=1500000), *kids(9, 7, 5)], rent=rent)
    add("wages 18,002.33, rent 433", [adult(wages=1800233), *kids(*four)], rent=519600)
    add("everybody eligible, care 246.88", [adult(False, wages=1800030), *kids(*four)], care=296256)
    add("everybody eligible, net 563.35", [adult(False, wages=1179528), *kids(9, 7, 5)])
    add("Georgia, care 246.88", [adult(wages=1800030), *kids(*four)], care=296256, state="GA")
    return out


def draw():
    homes = [one("wages, own work, other income", m) for m in (6, 11) for _ in range(4500)]
    homes += [one("own work with costs", m) for m in (6, 11) for _ in range(900)]
    homes += named()
    for i, h in enumerate(homes):
        h["id"] = i
    return homes
