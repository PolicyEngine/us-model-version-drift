"""Made-up homes for Washington: what is true (see law_wa.py) and what somebody would enter in the model.

"returns": [[filers, dependents], ...]. "entered": how it is entered:
  ssi: "entered" (an amount for everybody) or "worked out" (the model works it out from age, disability, income and savings; what it finds is then the truth);
  ids: "all", "one" (only the first parent of each child) or "none"; own: own_children_in_household is entered for every parent here;
  head: is_household_head is entered for the person who runs the home (without it the model takes the oldest);
  support: on the "parent", the "child" or the "relative" (a grandparent in the home; without one, the parent);
  school: is_full_time_student is entered for everybody ("all"), for nobody in the run ("none"), or forgotten for a student of 18 to 20 while others have it ("some");
  cash: savings are entered for each person ("person") or only for the whole family ("unit").
Homes with the same way for ssi, school and cash run together, so everybody in a run has the same entries (policyengine-core#810).
Only Random.random() is used, so the draw is the same on every Python version."""
import gzip, json, os
from sweep_homes import Draw


def results(folder, name):
    """homes, main or repair of one sweep, from name.json or name.json.gz."""
    path = f"{folder}/{name}.json"
    return json.load(open(path) if os.path.exists(path) else gzip.open(path + ".gz", "rt"))


SHARES = dict(  # the text of the report quotes these
    kinds=[("one parent", .30), ("two parents", .20), ("parent and stepparent", .06), ("parent and partner", .05), ("parent and grown child", .13),
           ("parent and grandparent", .08), ("relative", .10), ("minor parent", .05), ("pregnant, no child", .03)],
    children=[(1, .42), (2, .38), (3, .20)], ids=[("all", .46), ("one", .04), ("none", .50)], support=[("parent", .50), ("child", .38), ("relative", .12)],
    school=[("all", .60), ("none", .30), ("some", .10)], cash=[("person", .75), ("unit", .25)])
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]


class DrawWa(Draw):
    wide = False  # the search for rare kinds also draws students of 18 to 20 with a baby of their own

    def adult(self, i, works, middle=1000, **k):
        q = dict(id=i, **k)
        if self.yes(works):
            q["wages"] = self.dollars(middle, .7, 60, 6000)
            q["hours"] = round(q["wages"] / (16.7 + 8 * self.r()), 1)
        if self.yes(.10):
            q["business"] = -self.dollars(250, .6, 30, 1500) if self.yes(.40) else self.dollars(500, .7, 50, 3000)
        if q["age"] >= 62 and self.yes(.60): q["other"] = self.dollars(950, .4, 200, 2600)
        elif self.yes(.10): q["other"] = self.dollars(350, .6, 50, 1200)
        if self.yes(.015): q["rental"] = -self.dollars(250, .5, 50, 900)
        if self.yes(.08): q["paid"] = self.dollars(300, .5, 40, 900); q["paid_for"] = 1 + self.yes(.3)
        return q

    def give(self, child, middle=230):
        child.setdefault("gets", []).append({"amount": self.dollars(middle, .6, 30, 900), "for": child["id"]})

    def support(self, kids, share):
        """The absent parent's support, for each child or for the first one."""
        if kids and self.yes(share):
            each = self.yes(.7)
            for k in kids if each else kids[:1]: self.give(k, 250 / (1 + .5 * (len(kids) - 1) * each))

    def kids(self, parents, count=None, low=0, high=17):
        made = self.children(parents, count, low, high)
        for k in made:
            if k.get("wages"): k["pupil"] = self.yes(.8)
            elif k["age"] >= 16 and self.yes(.05): k["pupil"] = False
        return made

    def on_ssi(self, q):
        """SSI is $994 at most, so what somebody has beside it is small."""
        if q.get("wages") and self.yes(.75): q.pop("wages"); q.pop("hours", None)
        elif q.get("wages") and q["wages"] > 1200: q["hours"] = round(q["hours"] * 900 / q["wages"], 1); q["wages"] = 900
        if q.get("business", 0) > 600: q["business"] = 300
        if q.get("other", 0) > 700: q["other"] = 400
        elif not q.get("other") and self.yes(.35): q["other"] = self.dollars(280, .6, 40, 700)
        q["ssi"] = True; q["incapacitated"] = q["age"] < 65

    def student(self, g):
        """Somebody of 18 to 20: in high school full time, part time, in college, or none of it."""
        if g["age"] > 20: return
        x = self.r(); full, part = (.55, .67) if g["age"] == 18 else (.28, .36)
        if x < full: g["student"] = "full"
        elif x < part: g["student"] = "part"
        elif x < part + .15: g["college"] = True

    def home(self, n):
        kind, people, returns, kids = self.of(SHARES["kinds"]), [], [], []
        entered = dict(ssi="worked out" if self.yes(.30) else "entered", ids=self.of(SHARES["ids"]), support=self.of(SHARES["support"]), own=self.yes(.40), head=self.yes(.45), school=self.of(SHARES["school"]), cash=self.of(SHARES["cash"]))
        home = dict(n=n, kind=kind, entered=entered, good_cause=True); a = b = z = g = None
        if kind == "one parent":
            a = self.adult("a", .55, age=self.age(19, 55)); kids = self.kids(["a"], high=min(17, a["age"] - 18)); people = [a, *kids]; returns = [[["a"], [k["id"] for k in kids]]]; self.support(kids, .38)
            if self.yes(.03): a["pregnant"] = True
        elif kind == "two parents":
            a, b = self.adult("a", .40, age=self.age(20, 52)), self.adult("b", .65, 1200, age=self.age(21, 58)); kids = self.kids(["a", "b"], high=min(17, a["age"] - 18)); people = [a, b, *kids]
            if self.yes(.60): a["spouse"], b["spouse"] = "b", "a"; returns = [[["a", "b"], [k["id"] for k in kids]]]
            else: returns = [[["a"], [k["id"] for k in kids]], [["b"], []]]
        elif kind in ("parent and stepparent", "parent and partner"):
            a, b = self.adult("a", .45, age=self.age(22, 52)), self.adult("b", .70, 1200, age=self.age(22, 58)); kids = self.kids(["a"], high=min(17, a["age"] - 18)); self.support(kids, .35)
            if kind == "parent and stepparent":
                a["spouse"], b["spouse"] = "b", "a"
                if len(kids) < 3 and self.yes(.35): kids.append(dict(id="c8", age=self.age(0, 5), parents=["a", "b"]))
                elif len(kids) < 3 and self.yes(.15): kids.append(dict(id="c9", age=self.age(2, 17), parents=["b"]))
                returns = [[["a", "b"], [k["id"] for k in kids]]]
            else: returns = [[["a"], [k["id"] for k in kids]], [["b"], []]]
            people = [a, b, *kids]
        elif kind == "parent and grown child":
            a = self.adult("a", .55, age=self.age(40, 60)); kids = self.kids(["a"], count=self.of([(1, .6), (2, .4)]), low=5) if self.yes(.70) else []
            g = dict(id="g", age=18 if self.yes(.42) else self.age(19, 20) if self.yes(.52) else self.age(21, 30), parents=["a"]); g["age"] = min(g["age"], a["age"] - 18); self.student(g)
            if self.yes(.30 if g.get("student") else .5): g["wages"] = self.dollars(800, .6, 80, 3000); g["hours"] = round(g["wages"] / 18, 1)
            people = [a, *kids, g]; own = self.yes(.05 if g.get("student") else .45); mine = []
            self.support([*kids, *([g] if g["age"] < 19 else [])], .35)
            if not g.get("student") and self.yes(.30): baby = dict(id="y", age=self.age(0, 3), parents=["g"]); people.append(baby); mine = ["y"]; self.support([baby], .30)
            elif not g.get("student") and self.yes(.05): g["pregnant"] = True
            elif self.wide and g.get("student") and self.yes(.20): baby = dict(id="y", age=self.age(0, 2), parents=["g"]); people.append(baby); mine = ["y"]
            returns = [[["a"], [k["id"] for k in kids]], [["g"], mine]] if own else [[["a"], [k["id"] for k in kids] + ["g"] + mine]]
        elif kind == "parent and grandparent":
            a = self.adult("a", .50, age=self.age(19, 38), parents=["z"]); z = self.adult("z", .35, 1200, age=min(a["age"] + self.age(18, 36), 82)); kids = self.kids(["a"], high=min(17, a["age"] - 18)); people = [z, a, *kids]
            if self.yes(.25): x = self.adult("x", .45, 1300, age=z["age"] + self.age(0, 4), spouse="z"); z["spouse"] = "x"; a["parents"] = ["z", "x"]; people.insert(1, x)
            if self.yes(.15) and z["age"] < 58: people.append(dict(id="u", age=self.age(6, 17), parents=list(a["parents"])))
            grown = [q["id"] for q in people if q["id"] in "zx"]; more = [q["id"] for q in people if q["id"] == "u"]; self.support(kids, .35)
            returns = [[grown, more], [["a"], [k["id"] for k in kids]]] if self.yes(.50) else [[grown, ["a", *[k["id"] for k in kids], *more]]] if self.yes(.6) else [[["a"], [*[k["id"] for k in kids], *more, *grown]]]
        elif kind == "relative":
            who = self.of([("grandmother", .60), ("aunt", .22), ("sister", .18)]); home["kind"] = kind = f"relative: {who}"
            a = self.adult("a", .35 if who == "grandmother" else .5, age=self.age(45, 80) if who == "grandmother" else self.age(24, 58) if who == "aunt" else self.age(18, 26))
            kids = [dict(k, caretaker="a") for k in self.kids([], high=min(17, max(a["age"] - 1, 4)))]; people = [a, *kids]; filers = ["a"]; self.support(kids, .20)
            for k in kids:
                if self.yes(.12): k["other"] = self.dollars(400, .5, 60, 1100)
            if who == "grandmother" and self.yes(.25): b = self.adult("b", .40, 1300, age=a["age"] + self.age(0, 5), spouse="a"); a["spouse"] = "b"; people.insert(1, b); filers = ["a", "b"]
            elif who != "sister" and a["age"] < 60 and self.yes(.15): people.append(dict(id="u", age=self.age(3, 17), parents=["a"]))
            rest = [q["id"] for q in people if q["id"] not in filers]; returns = [[filers, rest]]
        elif kind == "minor parent":
            m = dict(id="m", age=self.age(15, 17), parents=[]); baby = dict(id="y", age=self.age(0, 1), parents=["m"]); how = self.of([("home", .60), ("relative", .12), ("alone", .16), ("pair", .12)])
            if self.yes(.35): m["wages"] = self.dollars(600, .5, 80, 1800); m["hours"] = round(m["wages"] / 17, 1); m["pupil"] = self.yes(.7)
            home["kind"] = kind = f"minor parent, {dict(alone='alone', home='in a parent’s home', pair='with the other parent', relative='with a relative')[how]}"; people = [m, baby]
            if how == "home":
                a = self.adult("a", .55, age=self.age(33, 50)); m["parents"] = ["a"]; people = [a, m, baby]
                if self.yes(.35): b = self.adult("b", .70, 1300, age=self.age(35, 55), spouse="a"); a["spouse"] = "b"; m["parents"] = ["a", "b"]; people.insert(1, b)
                if self.yes(.4): people.append(dict(id="c0", age=self.age(3, 14), parents=list(m["parents"])))
                grown = [q["id"] for q in people if q["age"] >= 18]; returns = [[grown, [q["id"] for q in people if q["age"] < 18]]]
            elif how == "relative": a = self.adult("a", .45, age=self.age(40, 72)); m["caretaker"] = "a"; people = [a, m, baby]; returns = [[["a"], ["m", "y"]]]
            else:
                home["good_cause"] = self.yes(.75)
                if how == "pair":
                    f = dict(id="f", age=self.age(16, 17), parents=[]); baby["parents"] = ["m", "f"]; people.insert(1, f)
                    if self.yes(.6): f["wages"] = self.dollars(700, .5, 80, 2000); f["hours"] = round(f["wages"] / 17, 1)
                returns = [[[], [q["id"] for q in people]]]
            if how != "pair": self.support([baby], .30)
            if self.yes(.10): self.on_ssi(m)
            elif self.yes(.10): self.on_ssi(baby)
        else:
            a = self.adult("a", .5, age=self.age(19, 38), pregnant=True); people, returns = [a], [[["a"], []]]
            if self.yes(.35): b = self.adult("b", .65, 1200, age=self.age(20, 42), spouse="a"); a["spouse"] = "b"; people.append(b); returns = [[["a", "b"], []]]
        # A child's own income, SSI, status, savings, care costs
        for k in kids:
            if "caretaker" not in k and self.yes(.05): k["other"] = self.dollars(350, .5, 40, 1000)
        if kids and self.yes(.10): self.on_ssi(kids[int(self.r() * len(kids))])
        if g and self.yes(.15): self.on_ssi(g)
        if a and self.yes(.25 if kind.startswith("relative") else .14): self.on_ssi(a)
        elif b and self.yes(.10): self.on_ssi(b)
        elif a and self.yes(.04): a["incapacitated"] = True
        if z and self.yes(.22): self.on_ssi(z)
        if self.yes(.05):
            tps = self.yes(.4)
            for q in people: q["newcomer"] = True; q["tps"] = tps; q.pop("ssi", None)
        elif a and self.yes(.05):
            for q in [a] + ([b] if b and self.yes(.6) else []): q["alien"] = True; q.pop("ssi", None)
            if kids and self.yes(.35):
                for k in kids if self.yes(.3) else kids[:1]: k["alien"] = True; k.pop("ssi", None)
        for q in people:
            if q.get("ssi") and self.yes(.35): q["savings"] = self.dollars(900, .7, 50, 2000)
        grown = [q for q in people if q["age"] >= 18 and not q.get("ssi")]
        if grown and self.yes(.15): grown[int(self.r() * len(grown))]["savings"] = self.dollars(5000, 1.0, 100, 40000)
        payer = next((x for x in (a, b) if x and x.get("wages") and any(x["id"] in k["parents"] or k.get("caretaker") == x["id"] for k in kids)), None); small = [k["id"] for k in kids if k["age"] < 13]
        if payer and small and self.yes(.20): home["care"] = {"amount": self.dollars(160, .5, 30, 380), "by": payer["id"], "for": small}
        if not any(q.get("savings") for q in people): entered["cash"] = "person"
        if entered["school"] == "some" and not any(q.get("student") for q in people): entered["school"] = "all"
        home["people"], home["returns"] = people, returns
        return home


def draw(count, seed=20261226):
    d = DrawWa(seed)
    return [d.home(n) for n in range(count)]


def draw_search(count, seed=13211):
    """More homes of the same draw, only to find rare kinds: never part of the counts."""
    d = DrawWa(seed); d.wide = True
    return [d.home(f"s{n}") for n in range(count)]


def holder(home, q, g):
    """Who the support for person q is entered on."""
    p, how = {x["id"]: x for x in home["people"]}, home["entered"]["support"]
    if "held" in home: return home["held"].get(q["id"], q["id"])
    if how == "child": return q["id"]
    up = [x for x in q.get("parents") or [] if x in p] or ([q["caretaker"]] if q.get("caretaker") in p else [])
    if not up: return q["id"]
    if how == "relative":
        above = [x for x in p[up[0]].get("parents") or [] if x in p] or ([p[up[0]]["caretaker"]] if p[up[0]].get("caretaker") in p else [])
        return (above or up)[0]
    return up[0]


def true_home(home, ssi=None):
    """The home as law_wa.py wants it: support with the one who gets it, and, where the model works SSI out, what it found (a list of 12 for each person)."""
    h = dict(home, people=[dict(q) for q in home["people"]])
    for i, q in enumerate(h["people"]):
        q["gets"] = [dict(g, to=holder(home, q, g)) for g in q.get("gets") or []]
        if home["entered"]["ssi"] == "worked out": q["ssi"] = [x > 0 for x in ssi[i]]
        elif q.get("ssi"): q["ssi"] = True
    return h


way_of = lambda home: (home["entered"]["ssi"], home["entered"]["school"] != "none", home["entered"]["cash"])


def entries(home, first=1):
    """People's entries, tax units, marital units and the unit's entries."""
    how, people = home["entered"], home["people"]; number = {q["id"]: first + i for i, q in enumerate(people)}; at = {q["id"]: i for i, q in enumerate(people)}
    filers = {x for f, _ in home["returns"] for x in f}; rows = []; runs = next((q["id"] for q in people if q["id"] == "a"), people[0]["id"])
    for q in people:
        links = [number[x] for x in q.get("parents") or [] if x in number][:dict(all=2, one=1, none=0)[how["ids"]]]; status = "REFUGEE" if q.get("refugee") else "UNDOCUMENTED" if q.get("alien") else "TPS" if q.get("tps") else "LEGAL_PERMANENT_RESIDENT" if q.get("newcomer") else "CITIZEN"
        row = {"age": q["age"], "person_id": number[q["id"]], "parent_1_id": links[0] if links else 0, "parent_2_id": links[1] if len(links) > 1 else 0, "is_tax_unit_dependent": q["id"] not in filers,
               "is_household_head": bool(how["head"] and q["id"] == runs), "is_disabled": bool(q.get("incapacitated") or q.get("ssi")), "is_pregnant": bool(q.get("pregnant")), "is_in_secondary_school": bool(q.get("student")) or 14 <= q["age"] < 18 and q.get("pupil", True),
               "immigration_status": status, "years_since_us_entry": 0 if q.get("refugee") else 2 if q.get("newcomer") else 5, "employment_income_before_lsr": round(12 * float(q.get("wages") or 0), 2), "self_employment_income_before_lsr": round(12 * float(q.get("business") or 0), 2),
               "pension_income": round(12 * float(q.get("other") or 0), 2), "alimony_income": round(12 * float(q.get("alimony_in") or 0), 2), "rental_income": 12 * float(q.get("rental") or 0), "child_support_received": 0.0, "child_support_expense": 12 * float(q.get("paid") or 0),
               "own_children_in_household": sum(q["id"] in (k.get("parents") or []) for k in people) if how["own"] else 0}
        row.update({"ssi": 500 if q.get("ssi") else 0, "receives_ssi": bool(q.get("ssi"))} if how["ssi"] == "entered" else {"meets_ssi_disability_criteria": bool(q.get("ssi") and q["age"] < 65)})
        if how["school"] != "none": row["is_full_time_student"] = bool(q.get("college")) or q.get("student") == "full" and how["school"] == "all" or 5 <= q["age"] < 18 and q.get("pupil", True)
        if q.get("forgotten"): row["is_in_secondary_school"] = False; row.update({"is_full_time_student": False} if how["school"] != "none" else {})
        if how["cash"] == "person": row["bank_account_assets"] = float(q.get("savings") or 0)
        rows.append(row)
    for q in people:
        for g in q.get("gets") or []: rows[at[holder(home, q, g)]]["child_support_received"] += 12 * g["amount"]
    wed = [sorted((at[q["id"]], at[q["spouse"]])) for q in people if q.get("spouse") in at and at[q["id"]] < at[q["spouse"]]]; paired = {i for w in wed for i in w}
    return dict(people=rows, tax_unit=[[at[x] for x in f + d] for f, d in home["returns"]], marital_unit=wed + [[i] for i in range(len(people)) if i not in paired], spm_unit={"spm_unit_cash_assets": sum(q.get("savings") or 0 for q in people)} if how["cash"] == "unit" else {})


def situation(homes):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1
    put = lambda name, v: {m: v for m in MONTHS} if name in ("ssi", "receives_ssi") else {"2026": v}
    for h, home in enumerate(homes):
        e = entries(home, next_id); next_id += len(e["people"]); names = [f"h{h}p{i}" for i in range(len(e["people"]))]
        for name, row in zip(names, e["people"]): s["people"][name] = {k: put(k, v) for k, v in row.items()}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]): s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}}; s["families"][f"h{h}fam"] = {"members": names}
        s["households"][f"h{h}hh"] = {"members": names, "state_code": {"2026": "WA"}}
    return s


if __name__ == "__main__":
    import collections, sys
    homes = draw(int(sys.argv[1]) if len(sys.argv) > 1 else 12000); n = len(homes); print(collections.Counter(h["kind"] for h in homes).most_common())
    has = lambda f: sum(any(f(q) for q in h["people"]) for h in homes) / n; pays = lambda q: q.get("ssi") and q.get("paid")
    print(*(f"{k}: {v:.3f}" for k, v in dict(ssi=has(lambda q: q.get("ssi")), ssi_child=has(lambda q: q.get("ssi") and q["age"] < 18), ssi_grown=has(lambda q: q.get("ssi") and q["age"] >= 18), ssi_with_income=has(lambda q: q.get("ssi") and (q.get("other") or q.get("wages") or q.get("business", 0) > 0)), ssi_pays=has(pays),
          wages=has(lambda q: q.get("wages") and q["age"] >= 18), business=has(lambda q: q.get("business", 0) > 0), loss=has(lambda q: q.get("business", 0) < 0), rental=has(lambda q: q.get("rental")), support=has(lambda q: q.get("gets")), pays=has(lambda q: q.get("paid")), child_income=has(lambda q: q.get("other") and q["age"] < 18),
          student=has(lambda q: q.get("student")), part_time=has(lambda q: q.get("student") == "part"), pupil_wages=has(lambda q: q.get("wages") and q["age"] < 18), newcomer=has(lambda q: q.get("newcomer")), alien=has(lambda q: q.get("alien")), savings_over=sum(sum(q.get("savings") or 0 for q in h["people"]) > 12000 for h in homes) / n,
          care=sum("care" in h for h in homes) / n, **{f"{k} {v}": sum(h["entered"][k] == v for h in homes) / n for k, v in (("ssi", "worked out"), ("ids", "all"), ("ids", "one"), ("own", True), ("head", True), ("support", "parent"), ("school", "none"), ("school", "some"), ("cash", "unit"))}).items()), sep="\n")
    from law_wa import by_law
    got = [by_law(true_home(h, [[500 * bool(q.get("ssi"))] * 12 for q in h["people"]]), (2026, 1))[0] for h in homes]; print("a grant by law in January in", sum(x > 0 for x in got) / n)
