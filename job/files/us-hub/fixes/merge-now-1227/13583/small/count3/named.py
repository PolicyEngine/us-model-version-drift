"""Homes with a name: the examples of the texts, the income limits, the ages. want = yearly 2026 amount before / earlier commit / now / by law, worked out by hand (None: not worked out)."""
from homes import finish, person as P


def home(name, people, entries="all", want=(None,) * 4, keep=None):
    h = finish(people, name, entries); h["name"], h["want"] = name, want
    for p in h["people"]:
        if keep and p["name"] in keep: p["ids"] = keep[p["name"]]
    return h


def three(m, g, b, who="brother", age=28, **k):
    parents = ["grandmother"] if who == "brother" else ["grandmother", "grandfather"]
    second = P("brother", age, b, ["grandmother"], tu="b" if age >= 18 else "e", role="HEAD" if age >= 18 else "DEPENDENT") if who == "brother" else P("grandfather", 57, b, spouse="grandmother" if k.get("joint") else None, tu="e" if k.get("joint") else "e2", role="SPOUSE" if k.get("joint") else "HEAD")
    return [P("mother", 30, m, parents, tu="m", role="HEAD"), P("grandmother", 55, g, spouse="grandfather" if k.get("joint") else None, tu="e", role="HEAD", hours=20), second, P("kid0", 1, 0, ["mother"], care=True, tu="m")]


def homes():
    L, mid = [], {"mother": ["grandmother"]}
    a = lambda n, p, e="all", w=(None,) * 4, k=None: L.append(home(n, p, e, w, k))  # noqa: E731
    a("a brother 30/6/27", three(30000, 6000, 27000), w=(16341, 4085.25, 16341, 16341))
    a("a brother 48/24/0", three(48000, 24000, 0), w=(0, 12255.75, 0, 0))
    a("a brother 24/12/0", three(24000, 12000, 0), w=(16341, 16633.50, 16341, 16341))
    a("a brother 0/0/30", three(0, 0, 30000), w=(16731, 16438.50, 16731, 16731))
    a("a brother 30/24/27", three(30000, 24000, 27000), w=(0, 0, 12255.75, 16341))
    a("b grandfather joint 30/6/27", three(30000, 6000, 27000, "grandfather", joint=True), w=(16341, 4085.25, 16341, 16341), k=mid)
    a("b grandfather joint, no ids", three(30000, 6000, 27000, "grandfather", joint=True), "none", (16341, 16341, 16341, 16341))
    a("c grandfather alone 30/6/27", three(30000, 6000, 27000, "grandfather"), w=(16341, 4085.25, 16341, 16341), k=mid)
    a("c the same 30/24/15, back to main", three(30000, 24000, 15000, "grandfather"), w=(0, 12255.75, 0, 16341), k=mid)
    a("c the same 30/24/15, both named", three(30000, 24000, 15000, "grandfather"), w=(0, 12255.75, 12255.75, 16341))
    father = [P("mother", 30, 24000, ["grandmother"], tu="m", role="HEAD"), P("partner", 32, 24000, tu="f", role="HEAD"), P("grandmother", 55, 30000, tu="e", role="HEAD"), P("kid0", 1, 0, ["mother", "partner"], care=True, tu="m")]
    a("c father not named, back to main", father, w=(0, 12255.75, 0, 16341), k={"mother": ["grandmother"], "kid0": ["mother"]})
    a("c father named", [dict(p) for p in father], w=(0, 12255.75, 12255.75, 16341))
    teen = three(30000, 42000, 0) + [P("minoraunt", 15, 0, ["grandmother"], tu="e")]
    a("c grandmother with a child of 15, 30/42/0", teen, w=(16341, 4085.25, 16341, 16341))
    cousin = three(30000, 3000, 39000, age=36) + [P("niece", 14, 0, ["brother"], tu="b")]
    a("c brother with a child of 14, 30/3/39", cousin, w=(16341, 4085.25, 16341, 16341))
    for who, law in (("other", 11076), ("father", 0)):
        a(f"e no ids, another adult 24,000 ({who})", [P("mother", 40, 36000, tu="m", role="HEAD"), P("partner", 38, 24000, tu="f", role="HEAD"), P("grown0", 18, 0, ["mother"], tu="m"), P("kid0", 5, 0, ["mother"] + ["partner"] * (who == "father"), care=True, tu="m")], "none", (11076, 2769, 11076, law))
    a("one parent 48, child of 5, 18-year-old, no ids", [P("mother", 42, 48000, tu="m", role="HEAD"), P("grown0", 18, 0, ["mother"], tu="m"), P("kid0", 5, 0, ["mother"], care=True, tu="m")], "none", (11076, 2769, 2769, 0))
    a("one parent 42, child of 5, 18-year-old 14.4, no ids", [P("mother", 42, 42000, tu="m", role="HEAD"), P("grown0", 18, 14400, ["mother"], tu="m"), P("kid0", 5, 0, ["mother"], care=True, tu="m")], "none", (0, 8307, 8307, 11076))
    pair = lambda g: [P("mother", 42, 30000, spouse="partner", tu="m", role="HEAD"), P("partner", 44, 18000, spouse="mother", tu="m", role="SPOUSE"), P("grown0", 18, g, ["mother", "partner"], tu="m"), P("kid0", 5, 0, ["mother", "partner"], care=True, tu="m")]  # noqa: E731
    a("couple 48, child of 5, 18-year-old 20, no ids", pair(20000), "none", (0, 8307, 8307, 11076))
    a("couple 48, child of 5, 18-year-old 20, all ids", pair(20000), "all", (0, 8307, 8307, 11076))
    a("unmarried couple 48 on two returns, 18-year-old 20, no ids, back to main", [{**p, "spouse": None, "tu": "f" if p["name"] == "partner" else "m", "role": "HEAD" if p["name"] == "partner" else p["role"]} for p in pair(20000)], "none", (0, 8307, 0, 11076))
    a("parent 48, infant, 18-year-old who is a sister, no ids", [P("mother", 42, 48000, tu="m", role="HEAD"), P("grown0", 18, 0, ["mother"], tu="m"), P("kid0", 1, 0, ["mother"], care=True, tu="m")], "none", (16341, 16341, 16341, 0))
    for who, law in (("mother of the infant", 27417), ("sister", 0)):
        a(f"parent 60, infant and child of 5, 18-year-old {who}, no ids", [P("mother", 42, 60000, tu="m", role="HEAD"), P("grown0", 18, 0, ["mother"], tu="m"), P("kid0", 1, 0, ["grown0" if law else "mother"], care=True, tu="m"), P("kid1", 5, 0, ["mother"], care=True, tu="m")], "none", (27417, 6854.25, 6854.25, law))
    step = [P("mother", 30, 24000, ["grandmother"], spouse="partner", tu="m", role="HEAD"), P("partner", 32, 24000, spouse="mother", tu="m", role="SPOUSE"), P("grandmother", 55, 40000, tu="e", role="HEAD"), P("kid0", 1, 0, ["mother"], care=True, tu="m")]
    a("stepfather and grandmother 24/24/40", step, w=(0, 12255.75, 12255.75, 16341))
    a("mother and grandmother 30/40", [p for p in three(30000, 40000, 0) if p["name"] != "brother"], w=(0, 12255.75, 12255.75, 16341))
    a("mother and grandmother 30/40, no ids", [p for p in three(30000, 40000, 0) if p["name"] != "brother"], "none", (0, 0, 0, 16341))
    a("c grandmother with a child of 15, 30/60", [P("mother", 30, 30000, ["grandmother"], tu="m", role="HEAD"), P("grandmother", 55, 60000, tu="e", role="HEAD"), P("minoraunt", 15, 0, ["grandmother"], tu="e"), P("kid0", 1, 0, ["mother"], care=True, tu="m")], w=(0, 0, 0, 16341))
    half = lambda: [P("mother", 30, 24000, ["grandmother"], tu="m", role="HEAD"), P("partner", 32, 24000, tu="f", role="HEAD"), P("grandmother", 55, 30000, tu="e", role="HEAD"), P("kid0", 1, 0, ["mother"], care=True, tu="m"), P("kid1", 6, 0, ["mother", "partner"], tu="m")]  # noqa: E731
    a("father of a sister without care, all ids", half(), w=(0, 12255.75, 12255.75, 16341))
    a("father of a sister without care, she names only the mother", half(), w=(0, 12255.75, 0, 16341), k={"mother": ["grandmother"], "kid0": ["mother"], "kid1": ["mother"]})
    big = [P("mother", 44, 136776.12, tu="m", role="HEAD"), P("grown0", 22, 0, ["mother"], tu="g0", role="HEAD", hours=20), P("kid0", 1, 0, ["mother"], care=True, tu="m")] + [P(f"kid{i}", age, 0, ["mother"], tu="m") for i, age in enumerate((4, 6, 7, 8, 9, 10, 11), 1)]
    a("older error: enrolled parent 136,776.12, seven children under 18 without care, a grown one", big, w=(14729, 14280.50, 14280.50, 14703)); L[-1]["enrolled"] = L[-1]["special"] = True
    old = [P("mother", 46, 96000, tu="m", role="HEAD"), P("grandmother", 60, 0, tu="e", role="HEAD", hours=20), P("kid0", 1, 0, ["mother"], care=True, tu="m")]
    a("mother of 46 with 96,000, grandmother of 60 on SSI who enters one child, no ids", old, "none", (4182.75, 16731, 16731, 0)); L[-1]["special"] = True
    old[1]["ssi"], old[1]["own"] = True, 1
    a("one parent 36, infant", [P("mother", 30, 36000, tu="m", role="HEAD"), P("kid0", 1, 0, ["mother"], care=True, tu="m")], w=(16341,) * 4)
    # a stepparent who is also a relative (repair of the last commit)
    own = [P("mother", 30, 24000, tu="m", role="HEAD", spouse="partner"), P("partner", 32, 48000, ["grandmother"], tu="m", role="SPOUSE", spouse="mother"), P("grandmother", 52, 12000, tu="e", role="HEAD"), P("kid0", 1, 0, ["mother"], care=True, tu="m"), P("minoraunt", 5, 0, ["grandmother"], care=True, tu="e")]
    a("stepfather 48, his mother 12 and her child in care, mother 24", own, w=(0, None, 0, 0))
    sis = [P("mother", 30, 9600, tu="m", role="HEAD", spouse="partner"), P("partner", 32, 60000, ["grandmother"], tu="m", role="SPOUSE", spouse="mother"), P("grandmother", 55, 24000, tu="e", role="HEAD"), P("brother", 28, 9600, ["grandmother"], tu="b", role="HEAD"), P("kid0", 1, 0, ["mother"], care=True, tu="m"), P("niece", 5, 0, ["brother"], care=True, tu="b")]
    a("stepfather 60, his mother 24, his sister 9.6 with a child in care, mother 9.6", sis, w=(0, None, 0, 0))
    a("the same, the stepfather earns 30", [dict(p, wage=30000 if p["name"] == "partner" else p["wage"]) for p in sis], w=(27417, None, 27417, 27417))
    # one return for everybody; the run without marital units and roles pairs the two oldest by their ages
    a("one return: mother 30, her mother 40, infant", [P("mother", 30, 30000, ["grandmother"], tu="m", role="DEPENDENT"), P("grandmother", 55, 40000, tu="m", role="HEAD"), P("kid0", 1, 0, ["mother"], care=True, tu="m")], w=(0, 12255.75, 12255.75, 16341))
    a("one return: mother 30, stepfather 30, her mother 24, infant", [P("mother", 30, 30000, ["grandmother"], tu="m", role="DEPENDENT", spouse="partner"), P("partner", 32, 30000, tu="m", role="DEPENDENT", spouse="mother"), P("grandmother", 55, 24000, tu="m", role="HEAD"), P("kid0", 1, 0, ["mother"], care=True, tu="m")])
    # the limit for two after two people leave, and a cent on either side: October 3,606, April 3,526; main's limit for four
    for m in (43271.88, 43272.00, 43272.12, 42311.88, 42312.00, 42312.12, 21635.88, 21636.00, 21636.12):
        a(f"limit for two: mother {m:.2f}, grandmother 6,000, brother 9,000", three(m, 6000, 9000))
    for t in (64295.88, 64296.00, 64296.12, 65999.88, 66000.00, 66000.12):
        a(f"limit for four: together {t:.2f}, grandfather nobody names", three(30000, 6000, round(t - 36000, 2), "grandfather"), k=mid)
    for age in (17, 18, 19):
        a(f"brother of {age}, 30/6/27", three(30000, 6000, 27000, age=age))
        a(f"one parent 48, child of 5, dependent of {age}, no ids", [P("mother", 42, 48000, tu="m", role="HEAD"), P("grown0", age, 0, ["mother"], tu="m"), P("kid0", 5, 0, ["mother"], care=True, tu="m")], "none")
    for age in (2, 3, 4):
        a(f"one parent 48, child of {age} in care, dependent of 18, no ids", [P("mother", 42, 48000, tu="m", role="HEAD"), P("grown0", 18, 0, ["mother"], tu="m"), P("kid0", age, 0, ["mother"], care=True, tu="m")], "none")
    return L
