"""Made-up Virginia families. First who is whose parent and who is married, then what of that is entered. The amount by law is worked out from the first part only."""
import random

STD = {0: 0, 1: 366, 2: 489, 3: 587, 4: 681, 5: 811, 6: 887, 7: 979, 8: 1079, 9: 1164, 10: 1254}
KINDS = """parent alone|parent and spouse, the other parent|parent and spouse, a stepparent|stepparent and spouse, the parent|parent and partner, the other parent|parent and partner, not a parent
parent and grown child|parent, spouse and grown child|grandparent alone|grandparent and spouse|grandparent and the child's mother|aunt or uncle alone|aunt or uncle and spouse|aunt or uncle and the child's mother
grown brother or sister alone|foster parent|housemate beside the mother|parent away|uncle away|stranger away with the absent parent's number|nobody served|Compact child""".replace("\n", "|").split("|")
TWO = ", two returns"
HOMES, LINKED, SAID = ", two homes on one return", ", own child linked", ", entered as no parent"
ADDED = ["grandparent and spouse" + TWO]  # drawn apart, so that the other 22 kinds are the families of the round before

MORE = ["grandparent and spouse" + HOMES, "aunt or uncle alone" + LINKED]
NO = ["aunt or uncle alone" + SAID, "grown brother or sister alone" + SAID]  # runs of their own: an entry of is_parent reads as false for everybody else


def draw(r, kind, number, marital, flags):
    suffix = next((s for s in (TWO, HOMES, LINKED, SAID) if kind.endswith(s)), ""); apart = suffix == TWO; kind = kind.removesuffix(suffix)
    base, people, where, unit, ret = number * 40 + 1, {}, {}, {}, {}
    absent = [base + 38, base + 39]

    def add(who, age, home=0, u=0, t=0, parents=(), spouse=None, served=False, status="CITIZEN"):
        people[who] = dict(id=base + len(people), age=age, parents=set(parents), spouse=spouse, served=served, status=status)
        where[who], unit[who], ret[who] = home, u, t

    a = r.randint(1, 17)
    up = lambda lo, hi, of=a: max(18, min(85, of + r.randint(lo, hi)))
    child = dict(status="LEGAL_PERMANENT_RESIDENT")
    vet = "veteran"
    if kind == "parent alone":
        add(vet, up(14, 45), served=True); add("child", a, parents=[vet, absent[0]], **child)
    elif kind in ("parent and spouse, the other parent", "parent and spouse, a stepparent", "stepparent and spouse, the parent", "parent, spouse and grown child"):
        low = 32 if kind.endswith("grown child") else 14
        add(vet, up(5 if kind.startswith("step") else low, 48), served=True, spouse="spouse"); add("spouse", up(5 if kind.endswith("stepparent") else low, 48), spouse=vet, t=0 if r.random() < 0.85 else 1)
        add("child", a, parents=[vet, absent[0]] if kind.endswith("stepparent") else ["spouse", absent[0]] if kind.startswith("step") else [vet, "spouse"], t=r.choice([0, ret["spouse"]]), **child)
        if kind.endswith("grown child"):
            add("grown", max(18, min(people[vet]["age"] - 14, people["spouse"]["age"] - 14, a + r.randint(5, 25))), parents=[vet, "spouse"], t=r.choice([0, 0, 2]))
    elif kind.startswith("parent and partner"):
        add(vet, up(14, 45), served=True); add("partner", up(5 if kind.endswith("not a parent") else 14, 45), t=1)
        add("child", a, parents=[vet, absent[0] if kind.endswith("not a parent") else "partner"], t=r.choice([0, 0, 1]), **child)
    elif kind == "parent and grown child":
        add(vet, up(32, 48), served=True); add("grown", max(18, min(people[vet]["age"] - 14, a + r.randint(5, 25))), parents=[vet, absent[1]], t=r.choice([0, 0, 2])); add("child", a, parents=[vet, absent[0]], **child)
    elif kind.startswith("grandparent"):
        mother = up(14, 40); old = min(90, mother + r.randint(15, 35))
        add(vet, old, served=True, spouse="spouse" if kind.endswith("spouse") else None)
        if kind.endswith("spouse"):
            add("spouse", min(90, max(30, old + r.randint(-12, 12))), spouse=vet)
        if kind.endswith("mother"):
            t = r.choice([0, 0, 1]); add("mother", mother, parents=[vet, absent[1]], t=t); add("child", a, parents=["mother", absent[0]], t=r.choice([0, t]), **child)
        else:
            add("child", a, parents=absent, **child)
    elif kind.startswith("aunt or uncle"):
        add(vet, up(8, 45), served=True, spouse="spouse" if kind.endswith("spouse") else None)
        if kind.endswith("spouse"):
            add("spouse", up(8, 45), spouse=vet)
        if kind.endswith("mother"):
            t = r.choice([0, 0, 1]); add("mother", up(14, 40), parents=[base + 36, base + 37], t=t); people[vet]["parents"] = {base + 36, base + 37}; add("child", a, parents=["mother", absent[0]], t=r.choice([0, t]), **child)
        else:
            add("child", a, parents=absent, **child)
    elif kind.startswith("grown brother"):
        add(vet, up(4, 25), served=True, parents=absent); add("child", a, parents=absent, **child)
    elif kind == "foster parent":
        add(vet, up(12, 45), served=True); add("child", a, parents=absent, **child); people["child"]["foster"] = True
    elif kind == "housemate beside the mother":
        add("mother", up(14, 40)); add("child", a, parents=["mother", absent[0]], **child); add(vet, r.randint(20, 70), u=1, t=1, served=True)
    elif kind in ("parent away", "uncle away"):
        add("mother", up(14, 40)); add(vet, up(14, 40), home=r.choice([1, 1, 2]), u=1, t=1, served=True); add("child", a, parents=["mother", vet if kind.startswith("parent") else absent[0]], **child)
    elif kind.startswith("stranger"):
        add("mother", up(14, 40)); add("child", a, parents=["mother", absent[0]], **child); add(vet, r.randint(19, 60), home=1, u=1, t=1, served=True); people[vet]["id"] = absent[0]; people[vet]["stranger"] = True
    elif kind == "nobody served":
        add("mother", up(14, 40)); add("child", a, parents=["mother", absent[0]], **child)
        if r.random() < 0.4:
            add("father", up(14, 40), t=1); people["child"]["parents"] = {"mother", "father"}
    else:
        add("mother", up(14, 40)); add("child", a, parents=["mother", absent[0]], **child); people["child"]["compact"] = True
    if apart:
        ret["spouse"], ret["child"] = 1, r.choice([0, 0, 1])
    if suffix == HOMES:
        where["spouse"] = unit["spouse"] = 1
    if suffix == LINKED:
        people[vet]["age"] = max(20, people[vet]["age"])
    at_home = [w for w in people if where[w] == 0 and unit[w] == 0]
    if r.random() < 0.35 or suffix == LINKED:  # a child of the person who served, or of the mother
        of = vet if vet in at_home else "mother"
        if people[of]["age"] >= 19:
            add("other", r.randint(0, min(17, people[of]["age"] - 14)), parents=absent if suffix == SAID else [of, base + 35], status="UNDOCUMENTED" if r.random() < 0.7 else "CITIZEN", t=ret[of]); at_home.append("other")
    q = people["child"]
    exempt = q.get("compact") or any(x["served"] and not x.get("stranger") and (w in q["parents"] or x["spouse"] in q["parents"] and x["spouse"] is not None) for w, x in people.items())
    # money of a parent of the child at home, otherwise of the person who served
    own = [w for w in at_home if w in q["parents"]] or [w for w in at_home if people[w]["age"] >= 18]
    earner, money = r.choice(own), r.randint(20, 900) if r.random() < 0.4 else 0
    # by law: each group of eligible children with their parents at home
    total, left = 0, [w for w in at_home if people[w]["age"] < 18 and (people[w]["status"] == "CITIZEN" or w == "child" and exempt)]
    while left:
        group, heads = {left.pop()}, set()
        while True:
            heads |= {w for g in group for w in people[g]["parents"] if w in at_home}
            more = {w for w in left if people[w]["parents"] & heads}
            if not more:
                break
            group |= more; left = [w for w in left if w not in more]
        due = min(861, STD[len(group) + len(heads)] - (money if earner in heads else 0)); total += due if due >= 10 else 0
    # what is entered
    links = r.choice(["none", "none", "full", "one"])
    links = "none" if suffix == LINKED else links
    entries = {}
    for w, x in people.items():
        e = dict(age=x["age"], person_id=x["id"])
        if x["served"]:
            e[r.choice(["is_veteran", "is_veteran", "is_military"])] = True
        if x["status"] != "CITIZEN":
            e["immigration_status"] = x["status"]
        if w == "child":
            e["years_since_us_entry"] = r.choice([2, 3, 4])
            if x.get("compact"):
                e["immigration_status"] = {"2025": "COFA_RESIDENT", "2026": "LEGAL_PERMANENT_RESIDENT"}
            if x.get("foster") and r.random() < 0.8:
                e["is_in_foster_care"] = True
        known = [people[y]["id"] if y in people else y for y in sorted(x["parents"], key=str)]
        if links == "full" or kind.startswith("stranger") and w == "child":
            e.update(zip(("parent_1_id", "parent_2_id"), known))
        elif links == "one" and x["age"] < 18 and known:
            near = [people[y]["id"] for y in sorted(x["parents"], key=str) if y in at_home]
            e["parent_1_id"] = r.choice(near) if near and r.random() < 0.75 else r.choice(known)
        entries[w] = e
    if money:
        entries[earner]["unemployment_compensation"] = money * 12
    for w, x in people.items():
        mine = sum(w in y["parents"] and y["age"] < 18 for v, y in people.items() if where[v] == where[w])
        if mine and r.random() < 0.3:
            if flags:
                entries[w]["is_mother" if w in ("mother", "spouse", "partner") else "is_father"] = True
            else:
                entries[w]["own_children_in_household"] = mine
    if kind.startswith("grandparent") and not kind.endswith("mother") and r.random() < (0.5 if suffix in (TWO, HOMES) else 0.25):
        entries[r.choice([w for w in (vet, "spouse") if w in people])]["is_grandparent_raising_grandchild"] = True
    if suffix == LINKED:
        entries["other"]["parent_1_id"] = people[vet]["id"]
    if suffix == SAID:
        for e in entries.values():
            e.update(is_parent=False, own_children_in_household=0)
    none_at_home = [w for w, x in people.items() if x["served"] and x["age"] >= 18 and not any(w in y["parents"] and where[v] == where[w] for v, y in people.items())]
    groups = lambda g: [[w for w in people if g[w] == k] for k in sorted(set(g.values()))]
    couples = [[w, x["spouse"]] for w, x in people.items() if x["spouse"] and w < x["spouse"]]
    states = {0: "VA", 1: "MD", 2: "VA"}
    return dict(kind=kind + suffix, links=links, law=total, exempt=bool(exempt), people=entries, returns=groups({w: (0 if suffix == HOMES else where[w], ret[w]) for w in people}), units=groups({w: (where[w], unit[w]) for w in people}),
                marital=couples if marital else None, places=[(m, states[where[m[0]]]) for m in groups(where)], size=len(at_home), money=money, none_at_home=none_at_home,
                roles=" ".join(f"{w}{x['age']}" for w, x in people.items()), flags=flags)


def batches(each):
    """The families of the round before. Of those who served and have no own child of any age at home, half enter zero own children (true for them) and half leave the count out."""
    r5 = random.Random(132455)
    for marital, flags, homes in drawn(each):
        for h in homes:
            for w in h["none_at_home"]:
                if r5.random() < 0.5:
                    h["people"][w]["own_children_in_household"] = 0
            h["zero"] = any(h["people"][w].get("own_children_in_household") == 0 for w in h["none_at_home"])
        yield marital, flags, homes


def drawn(each):
    r, r2, r3, r4 = random.Random(13245), random.Random(132452), random.Random(132453), random.Random(132454)
    for marital in (True, False):
        for flags in (False, True):
            yield marital, flags, [draw(r, kind, n * len(KINDS) + k, marital, flags) for n in range(each) for k, kind in enumerate(KINDS)] + [draw(r2, kind, each * len(KINDS) + n, marital, flags) for n in range(each) for kind in ADDED] + [
                draw(r3, kind, each * (len(KINDS) + 1 + k) + n, marital, flags) for n in range(each) for k, kind in enumerate(MORE)]
    for marital in (True, False):
        yield marital, False, [draw(r4, kind, n * len(NO) + k, marital, False) for n in range(2 * each) for k, kind in enumerate(NO)]
