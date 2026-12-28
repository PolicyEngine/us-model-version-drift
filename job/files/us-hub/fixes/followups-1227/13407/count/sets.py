"""The families of this comparison, in sets. One simulation holds families with the same entries only (policyengine-core#810).

first: the 50 families worked out by hand and the 3,500 drawn ones of the earlier count. fresh: 1,300 more from another seed. grid: a mother of 17 at school, with and without SSI,
her husband who isn't the father, one baby or twins, over a grid of wages. settled: the drawn stepfamilies and couples once more, with everybody's membership in the case entered."""
from homes import Mine, by_hand, couple, draw, family, kid

FIRST_HAND = by_hand()


def fresh():
    d = Mine(20261228)
    return [d.stepfamily(n) for n in range(300)] + [d.minor_mother(n) for n in range(700)] + [d.grandparent(n) for n in range(150)] + [d.young_husband(n) for n in range(150)]


def grid():
    out = []
    for payee in ("blank", "entered"):
        for ssi in (False, True):
            for own in (0, 200, 400, 650, 1000):
                for his in (0, 60, 100, 150, 200, 250, 275, 300, 336, 337, 380, 429, 430, 500, 600):
                    for kids in ("one", "twins", "twins, one on SSI"):
                        people = [*couple(17, own, ssi, 20, his), kid("c0", 1)] + ([kid("c1", 1, 0, "SSI" in kids)] if kids != "one" else [])
                        out.append(family(f"mother of 17 ${own}{' on SSI' if ssi else ''}, husband ${his}, {kids}; payee {payee}", "grid", people, payee=payee))
    return out


def by_set():
    first = [h for h, _, _ in FIRST_HAND] + draw(); more = fresh()
    again = [dict(h, member=True) for h in first[len(FIRST_HAND):] + more if h["kind"].startswith(("stepfamily", "mother", "the same"))]
    return dict(first=first, fresh=more, grid=grid(), settled=again)
