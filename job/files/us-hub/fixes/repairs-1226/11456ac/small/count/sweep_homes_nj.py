"""Made-up homes for New Jersey: what is true (see law_nj.py) and what somebody would enter in the model.

"returns": [[filers, dependents], ...]. "entered": how it is entered:
  ssi: "entered" (an amount for everybody) or "worked out" (the model works it out from age, disability and income; what it finds is then the truth);
  style: "full" (marital units and who is a dependent), "roles" (who is a dependent, no marital units) or "bare" (neither: the model works both out);
  ids: "all", "one" (only the first parent of each child) or "none"; away: with ids, a child whose parents live elsewhere has the id of a parent elsewhere;
  step: with ids, a stepparent is named as the second parent; own: own_children_in_household for "every" parent, for the "filer" alone or for "nobody";
  raising: grandparents who raise a child alone have is_grandparent_raising_grandchild; support: on the "parent", the "child" or the "relative";
  hours: of the "wage" work, the "total" with the hours of self-employment, or "none"; school: "default" (everybody of 5 to 17), "all" (what is true) or "one" (an entry for one child, so nobody else counts as at school).
January: new applicants. February to December: enrolled. Only Random.random() is used, so the draw is the same on every Python version."""
import random
from sweep_homes import Draw

SHARES = dict(  # the text of the report quotes these
    kinds=[("one parent", .29), ("two parents", .24), ("parent and stepparent", .06), ("parent and partner", .04), ("parent and grown child", .11),
           ("parent and grandparent", .09), ("relative", .11), ("minor parent", .03), ("pregnant, no child", .03)],
    children=[(1, .42), (2, .38), (3, .20)], ids=[("all", .44), ("one", .06), ("none", .50)], support=[("parent", .50), ("child", .40), ("relative", .10)],
    style=[("full", .62), ("roles", .15), ("bare", .23)], own=[("nobody", .70), ("every", .25), ("filer", .05)], hours=[("total", .45), ("wage", .35), ("none", .20)], school=[("default", .80), ("all", .15), ("one", .05)],
    gap=[((0, 5), .60), ((6, 10), .22), ((11, 15), .10), ((16, 35), .08)])
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]


class DrawNj(Draw):
    def work(self, q, middle=900):
        how = self.of([("wages", .78), ("profit", .14), ("both", .08)])
        if how != "profit":
            q["wages"] = self.dollars(middle, .8, 60, 6000); q["hours"] = round(q["wages"] * 12 / 52 / (15.92 + 14 * self.r() ** 2), 1)
        if how != "wages":
            q["profit"] = self.dollars(600 if how == "profit" else 350, .7, 40, 4000); q["own_hours"] = round(q["profit"] * 12 / 52 / (6 + 24 * self.r()), 1)

    def adult(self, i, works, middle=900, **k):
        q = dict(id=i, **k)
        if self.yes(works):
            self.work(q, middle)
        if q["age"] >= 62 and self.yes(.60):
            q["ss"] = self.dollars(950, .4, 200, 2600)
        elif self.yes(.09):
            q["other"] = self.dollars(300, .6, 40, 1200)
        if self.yes(.10):
            q["paid"] = self.dollars(220, .5, 40, 800)
        return q

    def gap(self):
        low, high = self.of(SHARES["gap"])
        return self.age(low, high) * (1 if self.yes(.70) else -1)

    def mate(self, a, works, middle=1100, i="b", low=19, **k):
        return self.adult(i, works, middle, age=min(max(a["age"] + self.gap(), low), 85), **k)

    def support(self, kids, share, giver_absent=True):
        if kids and self.yes(share):
            each = self.yes(.7)
            for k in kids if each else kids[:1]:
                k.setdefault("gets", []).append({"amount": self.dollars(220 / (1 + .5 * (len(kids) - 1) * each), .6, 30, 900), "for": k["id"]})

    def kids(self, parents, oldest=99, count=None, low=0, high=17, late=.08, **k):
        """oldest: the age of the youngest parent."""
        made = [dict(id=f"c{n}", age=self.age(min(low, high), max(min(high, oldest - 16), 0)), parents=list(parents), **k) for n in range(count or self.of(SHARES["children"]))]
        if oldest >= 34 and high == 17 and self.yes(late):
            made[0].update(age=18, student=True)
        for q in made:
            if q["age"] >= 14 and self.yes(.20):
                q["wages"] = self.dollars(380, .5, 60, 1300); q["hours"] = round(q["wages"] * 12 / 52 / (15.92 + 4 * self.r()), 1)
            if q["age"] in (16, 17) and self.yes(.08):
                q["pupil"] = False
        return made

    def on_ssi(self, q):
        if self.yes(.88):
            for key in ("wages", "hours", "profit", "own_hours"): q.pop(key, None)
        else:
            q["wages"] = min(q.get("wages") or 200, 400); q["hours"] = round(q["wages"] * 12 / 52 / 17, 1)
            for key in ("profit", "own_hours"): q.pop(key, None)
        q.pop("ss", None)
        if q["age"] >= 18 and self.yes(.50) or self.yes(.05): q["ss"] = self.dollars(420, .6, 50, 960)
        if q.get("other") and self.yes(.6): q.pop("other")
        q["ssi"] = True

    def home(self, n):
        kind, people, returns, kids = self.of(SHARES["kinds"]), [], [], []
        e = dict(ssi="worked out" if self.yes(.25) else "entered", style=self.of(SHARES["style"]), ids=self.of(SHARES["ids"]), away=self.yes(.5), step=self.yes(.5), own=self.of(SHARES["own"]), raising=self.yes(.35),
                 support=self.of(SHARES["support"]), hours=self.of(SHARES["hours"]), school=self.of(SHARES["school"]))
        home = dict(n=n, kind=kind, entered=e, good_cause=True); a = b = z = g = None; chance = {}
        if kind == "one parent":
            a = self.adult("a", .55, age=self.age(19, 60)); kids = self.kids(["a"], a["age"]); people = [a, *kids]; returns = [[["a"], [k["id"] for k in kids]]]; self.support(kids, .35); chance = {"a": .14}
        elif kind == "two parents":
            a = self.adult("a", .45, age=self.age(20, 50)); b = self.mate(a, .62); kids = self.kids(["a", "b"], min(a["age"], b["age"])); people = [a, b, *kids]; names = [k["id"] for k in kids]
            if self.yes(.65):
                a["spouse"], b["spouse"] = "b", "a"; returns = [[["a", "b"], names]] if self.yes(.93) else [[["a"], names], [["b"], []]]
            else:
                home["kind"] = kind = "two unmarried parents"; returns = [[["a"], names], [["b"], []]] if self.yes(.6) else [[["b"], names], [["a"], []]]
            chance = {"a": .07, "b": .08}
        elif kind in ("parent and stepparent", "parent and partner"):
            a = self.adult("a", .50, age=self.age(21, 52)); b = self.mate(a, .62); kids = self.kids(["a"], a["age"]); self.support(kids, .30); chance = {"b": .12, "a": .06}
            if kind == "parent and stepparent":
                a["spouse"], b["spouse"] = "b", "a"
                if len(kids) < 3 and self.yes(.30): kids.append(dict(id="c8", age=self.age(0, 4), parents=["a", "b"]))
                elif len(kids) < 3 and b["age"] > 24 and self.yes(.15): kids.append(dict(id="c9", age=self.age(1, min(17, b["age"] - 18)), parents=["b"]))
                returns = [[["a", "b"], [k["id"] for k in kids]]]
            else:
                returns = [[["a"], [k["id"] for k in kids]], [["b"], []]]
            people = [a, b, *kids]
        elif kind == "parent and grown child":
            a = self.adult("a", .50, age=self.age(38, 62)); b = self.mate(a, .60, low=36) if self.yes(.35) else None; up = ["a", "b"] if b else ["a"]
            kids = self.kids(up, count=self.of([(1, .65), (2, .35)]), low=3, late=0) if self.yes(.85) else []
            g = dict(id="g", age=18 if self.yes(.40) else self.age(19, 28), parents=list(up)); at_school = g["age"] == 18 and self.yes(.65)
            if at_school: g["student"] = True
            if self.yes(.25 if at_school else .5): self.work(g, 600)
            self.support([*kids, *([g] if at_school else [])], 0 if b else .32); grown = [a] + ([b] if b else [])
            own = self.yes(.05 if at_school else .5); mine = []; people = [*grown, *kids, g]; filers = up
            if b: a["spouse"], b["spouse"] = "b", "a"
            if not at_school and self.yes(.18):
                baby = dict(id="y", age=self.age(0, 3), parents=["g"]); people.append(baby); mine = ["y"]; self.support([baby], .30)
            returns = [[filers, [k["id"] for k in kids]], [["g"], mine]] if own else [[filers, [k["id"] for k in kids] + ["g"] + mine]]; chance = {"g": .22, "a": .16, "b": .08}
        elif kind == "parent and grandparent":
            a = self.adult("a", .45, 800, age=self.age(18, 38), parents=["z"]); z = self.adult("z", .35, 1100, age=min(a["age"] + self.age(17, 38), 84)); kids = self.kids(["a"], a["age"], late=0); people = [z, a, *kids]; self.support(kids, .32); chance = {"z": .32, "a": .08}
            if self.yes(.22):
                x = self.mate(z, .45, 1200, i="x", low=a["age"] + 16, spouse="z"); z["spouse"] = "x"; a["parents"] = ["z", "x"]; people.insert(1, x); chance["x"] = .10
            if self.yes(.12) and z["age"] < 58: people.append(dict(id="u", age=self.age(5, 17), parents=list(a["parents"])))
            grown = [q["id"] for q in people if q["id"] in "zx"]; more = [q["id"] for q in people if q["id"] == "u"]; names = [k["id"] for k in kids]
            returns = self.of([([[grown, more], [["a"], names]], .38), ([[grown, [*names, *more]], [["a"], []]], .16), ([[grown, ["a", *names, *more]]], .46)])
        elif kind == "relative":
            who = self.of([("grandmother", .50), ("aunt", .25), ("brother or sister", .25)]); home["kind"] = kind = f"relative: {who}"
            a = self.adult("a", .35 if who == "grandmother" else .5, age=self.age(40, 78) if who == "grandmother" else self.age(23, 58) if who == "aunt" else self.age(18, 28)); filers = ["a"]; chance = {"a": .32}
            kids = self.kids([], min(a["age"] + 10, 99) if who != "grandmother" else a["age"] - 14, late=0, caretaker="a"); people = [a, *kids]; self.support(kids, .20)
            if who == "grandmother" and self.yes(.25):
                b = self.mate(a, .40, 1200, low=40, spouse="a"); a["spouse"] = "b"; people.insert(1, b); filers = ["a", "b"]; chance["b"] = .12
            elif who == "aunt" and self.yes(.15): people.append(dict(id="u", age=self.age(0, min(17, a["age"] - 18)), parents=["a"]))
            returns = [[filers, [q["id"] for q in people if q["id"] not in filers]]]
        elif kind == "minor parent":
            m = dict(id="m", age=self.age(15, 17), parents=[]); baby = dict(id="y", age=self.age(0, 1), parents=["m"]); how = self.of([("home", .62), ("relative", .12), ("alone", .14), ("pair", .12)]); people = [m, baby]
            if self.yes(.35): m["wages"] = self.dollars(450, .5, 80, 1300); m["hours"] = round(m["wages"] * 12 / 52 / 17, 1); m["pupil"] = self.yes(.8)
            home["kind"] = kind = f"minor parent, {dict(alone='alone', home='in a parent’s home', pair='with the other parent', relative='with a relative')[how]}"
            if how == "home":
                a = self.adult("a", .50, age=self.age(33, 52)); m["parents"] = ["a"]; people = [a, m, baby]; chance = {"a": .20}
                if self.yes(.30):
                    b = self.mate(a, .65, low=32, spouse="a"); a["spouse"] = "b"; m["parents"] = ["a", "b"]; people.insert(1, b); chance["b"] = .08
                if self.yes(.4): people.append(dict(id="c0", age=self.age(3, 14), parents=list(m["parents"])))
                grown = [q["id"] for q in people if q["age"] >= 18]; returns = [[grown, [q["id"] for q in people if q["age"] < 18]]]
            elif how == "relative":
                a = self.adult("a", .45, age=self.age(40, 72)); m["caretaker"] = "a"; people = [a, m, baby]; returns = [[["a"], ["m", "y"]]]; chance = {"a": .30}
            else:
                m["age"] = self.age(16, 17); home["good_cause"] = self.yes(.75)
                if how == "pair":
                    f = dict(id="f", age=self.age(16, 17), parents=[]); baby["parents"] = ["m", "f"]; people.insert(1, f)
                    if self.yes(.6): f["wages"] = self.dollars(500, .5, 80, 1600); f["hours"] = round(f["wages"] * 12 / 52 / 17, 1); f["pupil"] = self.yes(.8)
                returns = [[[], [q["id"] for q in people]]]; e["style"] = "full" if e["style"] == "bare" else e["style"]
            if how != "pair": self.support([baby], .25)
        else:
            w = a = self.adult("a", .5, age=self.age(19, 38), pregnant=True); people, returns = [w], [[["a"], []]]; how = self.of([("alone", .40), ("husband", .35), ("partner", .25)]); chance = {"a": .08}
            home["kind"] = kind = f"pregnant, no child, {dict(alone='alone', husband='with her husband', partner='with a partner')[how]}"
            if how != "alone":
                b = self.mate(a, .6); people.append(b); chance["b"] = .25
                if how == "husband": a["spouse"], b["spouse"] = "b", "a"; returns = [[["a", "b"], []]]
                else: returns.append([["b"], []])
        at = {q["id"]: q for q in people}
        for i in chance:  # at most one grown-up on SSI, rarely two
            if i in at and self.yes(chance[i]) and (not any(q.get("ssi") for q in people) or self.yes(.3)): self.on_ssi(at[i])
        if kids and self.yes(.06): self.on_ssi(kids[int(self.r() * len(kids))])
        minors = [q for q in people if q["age"] < 18 or q.get("student")]; grown = [q for q in people if q not in minors]
        if kids and kind not in ("minor parent",) and not kind.startswith("relative") and self.yes(.05):  # a veteran's children
            home["veteran"] = True; who = "b" if b and "b" in at and self.yes(.5) else "a"; at[who]["veteran"] = True
            for q in kids:
                if self.yes(.80): q.update(status="lpr", years=self.age(0, 4))
            for q in grown:
                if self.yes(.35): q.update(status="lpr", years=self.age(0, 12))
        elif minors and self.yes(.07):  # another family of immigrants
            none = self.yes(.5); years = self.age(0, 12); young = self.of([("citizen", .70), ("the same", .30)])
            for q in [x for x in (a, b) if x and "a" in at] or []:
                q.update(status="undocumented") if none else q.update(status="lpr", years=years)
            for q in kids:
                if young != "citizen": q.update(status="undocumented") if none else q.update(status="lpr", years=years)
        for q in people:
            if q.get("status") == "undocumented" or q.get("status") == "lpr" and q.get("years", 9) < 5: q.pop("ssi", None)
        if grown and self.yes(.05): grown[int(self.r() * len(grown))]["savings"] = self.dollars(2200, 1.0, 100, 20000)
        home["people"], home["returns"] = people, returns
        return home


def draw(count, seed=20261226):
    d = DrawNj(seed)
    return [d.home(n) for n in range(count)]


def holder(home, q):
    """Who the support for person q is entered on."""
    p, how = {x["id"]: x for x in home["people"]}, home["entered"]["support"]
    up = [x for x in q.get("parents") or [] if x in p] or ([q["caretaker"]] if q.get("caretaker") in p else [])
    if how == "child" or not up: return q["id"]
    if how == "relative":
        above = [x for x in p[up[0]].get("parents") or [] if x in p] or ([p[up[0]]["caretaker"]] if p[up[0]].get("caretaker") in p else [])
        return (above or up)[0]
    return up[0]


def true_home(home, ssi=None):
    """The home as law_nj.py wants it. Where the model works SSI out, what it found (a list of 12 amounts for each person) is the truth."""
    h = dict(home, people=[dict(q) for q in home["people"]])
    if home["entered"]["ssi"] == "worked out":
        for i, q in enumerate(h["people"]): q["ssi"] = [x > 0 for x in ssi[i]]
    return h


def entries(home, first=1):
    """People's entries, tax units, marital units and the unit's entries. All homes of a run have the same variables (policyengine-core#810)."""
    e, people = home["entered"], home["people"]; number = {q["id"]: first + i for i, q in enumerate(people)}; at = {q["id"]: i for i, q in enumerate(people)}
    filers = {x for f, _ in home["returns"] for x in f}; rows = []; pupils = [q["id"] for q in people if 5 <= q["age"] < 18]
    for q in people:
        i = q["id"]; named = [x for x in q.get("parents") or [] if x in number]
        if e["ids"] == "all" and e["step"] and q["age"] < 18 and len(named) == 1:  # the stepparent is named, too
            mate = people[at[named[0]]].get("spouse"); named += [mate] if mate in number else []
        links = [number[x] for x in named][:dict(all=2, one=1, none=0)[e["ids"]]]
        if e["ids"] != "none" and not named and q.get("caretaker") and e["away"]: links = [10_000_000 + number[q["caretaker"]]]  # a parent who lives elsewhere
        mine = [k for k in people if i in (k.get("parents") or [])]; raises = [k for k in people if k.get("caretaker") == i or k.get("caretaker") and k["caretaker"] == q.get("spouse")]
        own = len(mine) if e["own"] == "every" or e["own"] == "filer" and i in home["returns"][0][0] else 0
        in_school = 5 <= q["age"] < 18 if e["school"] == "default" else i in pupils and q.get("pupil", True) and (e["school"] == "all" or i == pupils[0])
        hours = dict(none=0, wage=q.get("hours") or 0, total=(q.get("hours") or 0) + (q.get("own_hours") or 0))[e["hours"]]
        row = {"age": q["age"], "person_id": number[i], "parent_1_id": links[0] if links else 0, "parent_2_id": links[1] if len(links) > 1 else 0, "own_children_in_household": own,
               "is_grandparent_raising_grandchild": bool(e["raising"] and raises and home["kind"] == "relative: grandmother"), "is_disabled": bool(q.get("ssi") and q["age"] < 65), "is_pregnant": bool(q.get("pregnant")),
               "is_in_secondary_school": bool(q.get("student")), "is_in_k12_school": bool(in_school), "immigration_status": dict(citizen="CITIZEN", lpr="LEGAL_PERMANENT_RESIDENT", undocumented="UNDOCUMENTED")[q.get("status", "citizen")], "years_since_us_entry": q.get("years", 5),
               "is_veteran": bool(q.get("veteran")), "employment_income_before_lsr": 12 * float(q.get("wages") or 0), "self_employment_income_before_lsr": 12 * float(q.get("profit") or 0), "weekly_hours_worked_before_lsr": float(hours),
               "social_security": 12 * float(q.get("ss") or 0), "pension_income": 12 * float(q.get("other") or 0), "child_support_received": 0.0, "child_support_expense": 12 * float(q.get("paid") or 0)}
        row.update({"ssi": 500 if q.get("ssi") else 0} if e["ssi"] == "entered" else {"meets_ssi_disability_criteria": bool(q.get("ssi") and q["age"] < 65)})
        if e["style"] != "bare": row["is_tax_unit_dependent"] = i not in filers
        rows.append(row)
    for q in people:
        for g in q.get("gets") or []: rows[at[holder(home, q)]]["child_support_received"] += 12 * g["amount"]
    wed = [sorted((at[q["id"]], at[q["spouse"]])) for q in people if q.get("spouse") in at and at[q["id"]] < at[q["spouse"]]]; paired = {i for w in wed for i in w}
    return dict(people=rows, tax_unit=[[at[x] for x in f + d] for f, d in home["returns"]], marital_unit=wed + [[i] for i in range(len(people)) if i not in paired] if e["style"] == "full" else [],
                spm_unit={"spm_unit_cash_assets": sum(q.get("savings") or 0 for q in people)})


MONTHLY = {"ssi"}
run_of = lambda home: (home["entered"]["ssi"], home["entered"]["style"])  # homes that may run together


def situation(homes):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1
    put = lambda name, v: {m: v for m in MONTHS} if name in MONTHLY else {"2026": v}
    for h, home in enumerate(homes):
        e = entries(home, next_id); next_id += len(e["people"]); names = [f"h{h}p{i}" for i in range(len(e["people"]))]
        for name, row in zip(names, e["people"]):
            s["people"][name] = {k: put(k, v) for k, v in row.items()}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]):
                s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}, "is_tanf_enrolled": {m: m != "2026-01" for m in MONTHS}}
        s["families"][f"h{h}fam"] = {"members": names}
        s["households"][f"h{h}hh"] = {"members": names, "state_code": {"2026": "NJ"}}
    if not s["marital_units"]: del s["marital_units"]
    return s


if __name__ == "__main__":
    import collections, sys
    homes = draw(int(sys.argv[1]) if len(sys.argv) > 1 else 12000); count = lambda f: collections.Counter(map(f, homes)).most_common(); share = lambda f: round(sum(map(f, homes)) / len(homes), 3)
    has = lambda f: share(lambda h: any(f(q) for q in h["people"])); print(count(lambda h: h["kind"])); print(count(run_of))
    gaps = [abs(p[q["spouse"]]["age"] - q["age"]) for h in homes for p in [{q["id"]: q for q in h["people"]}] for q in h["people"] if q.get("spouse") in p and q["id"] < q["spouse"]]
    young = {id(h): [x for k in h["people"] if k["age"] < 18 for x in k.get("parents") or []] for h in homes}
    print(dict(ssi=has(lambda q: q.get("ssi")), ssi_child=has(lambda q: q.get("ssi") and q["age"] < 18), ssi_with_ss=has(lambda q: q.get("ssi") and q.get("ss")), ssi_parent=share(lambda h: any(q.get("ssi") and q["id"] in young[id(h)] for q in h["people"])), grown_ssi=has(lambda q: q.get("ssi") and q["id"] == "g"),
               wages=has(lambda q: q.get("wages") and q["age"] >= 18), profit=has(lambda q: q.get("profit")), both=has(lambda q: q.get("profit") and q.get("wages")), student_earns=has(lambda q: q.get("wages") and (q["age"] < 18 and q.get("pupil", True) or q.get("student"))), child_at_18=has(lambda q: q.get("student")), paid=has(lambda q: q.get("paid")), gets=has(lambda q: q.get("gets")),
               veteran=share(lambda h: bool(h.get("veteran"))), undocumented=has(lambda q: q.get("status") == "undocumented"), lpr=has(lambda q: q.get("status") == "lpr"), savings=has(lambda q: q.get("savings", 0) > 2000), couples=len(gaps), over_15=round(sum(x > 15 for x in gaps) / len(gaps), 3), two_returns=share(lambda h: len(h["returns"]) > 1)))
    from law_nj import by_law
    got = [[by_law(true_home(h, [[500 * bool(q.get("ssi"))] * 12 for q in h["people"]]), (2026, m), m > 1)[0] for h in homes] for m in (1, 7)]; print("a grant by law in January and July", [round(sum(x > 0 for x in g) / len(g), 3) for g in got])
