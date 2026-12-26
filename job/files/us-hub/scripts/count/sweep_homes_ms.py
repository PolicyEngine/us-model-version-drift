"""Made-up homes for Mississippi: what is true (see law_ms.py) and what somebody would enter in the model.

"returns": [[filers, dependents], ...]. "entered": how it is entered:
  ssi: "entered" (an amount for everybody) or "worked out" (the model works it out from age, disability, income and savings; what it finds is then the truth);
  ids: "all", "one" (only the first parent of each child) or "none"; step: with ids, a stepparent is named as the second parent;
  support: on the "parent", the "child" or the "relative" (a grandparent in the home; without one, the parent);
  own: own_children_in_household is entered for every parent here; related: False for these people.
Only Random.random() is used, so the draw is the same on every Python version."""
import gzip, json, os, random
from sweep_homes import Draw


def results(folder, name):
    """homes, main or repair of one sweep, from name.json or name.json.gz."""
    path = f"{folder}/{name}.json"
    return json.load(open(path) if os.path.exists(path) else gzip.open(path + ".gz", "rt"))

SHARES = dict(  # the text of the report quotes these
    kinds=[("one parent", .34), ("two parents", .25), ("parent and stepparent", .07), ("parent and partner", .05), ("parent and grown child", .09),
           ("parent and grandparent", .07), ("relative", .07), ("minor parent", .04), ("pregnant, no child", .02)],
    children=[(1, .42), (2, .38), (3, .20)], ids=[("all", .46), ("one", .04), ("none", .50)], support=[("parent", .50), ("child", .38), ("relative", .12)])
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]


class DrawMs(Draw):
    def adult(self, i, works, middle=900, **k):
        q = dict(id=i, **k)
        if self.yes(works):
            q["wages"] = self.dollars(middle, .8, 60, 6000)
            q["hours"] = round(q["wages"] / (8 + 10 * self.r()), 1)
        if q["age"] >= 62 and self.yes(.60):
            q["other"] = self.dollars(950, .4, 200, 2600)
        elif self.yes(.08):
            q["other"] = self.dollars(350, .6, 50, 1200)
        q["history"] = self.yes(.80)
        return q

    def give(self, child, middle=230):
        child.setdefault("gets", []).append({"amount": self.dollars(middle, .6, 30, 900), "for": child["id"]})

    def support(self, kids, share, giver_absent=True):
        """The absent parent's support, for each child or for the first one."""
        if kids and self.yes(share):
            each = self.yes(.7)
            for k in kids if each else kids[:1]:
                self.give(k, 250 / (1 + .5 * (len(kids) - 1) * each))

    def kids(self, parents, count=None, low=0, high=17):
        made = self.children(parents, count, low, high)
        for k in made:
            if k.get("wages"):
                k["hours"] = round(k["wages"] / 10, 1); k["pupil"] = self.yes(.9)
        return made

    def on_ssi(self, q):
        if q.get("wages") and self.yes(.75):
            q.pop("wages"); q.pop("hours", None)
        elif q.get("wages") and q["wages"] > 1200:  # above about $2,000 of wages there is no payment
            q["hours"] = round(q["hours"] * 900 / q["wages"], 1); q["wages"] = 900
        if q.get("other", 0) > 600:
            q["other"] = 400
        q["ssi"] = True; q["incapacitated"] = q["age"] < 65

    def home(self, n):
        kind, people, returns, kids = self.of(SHARES["kinds"]), [], [], []
        entered = dict(ssi="worked out" if self.yes(.30) else "entered", ids=self.of(SHARES["ids"]), step=self.yes(.5), support=self.of(SHARES["support"]), own=self.yes(.40), related={})
        home = dict(n=n, kind=kind, entered=entered, good_cause=True); a = b = z = g = None
        if kind == "one parent":
            a = self.adult("a", .55, age=self.age(19, 55)); kids = self.kids(["a"], high=min(17, a["age"] - 18))
            people = [a, *kids]; returns = [[["a"], [k["id"] for k in kids]]]; self.support(kids, .38)
            if self.yes(.03): a["pregnant"] = True
        elif kind == "two parents":
            a, b = self.adult("a", .40, age=self.age(20, 52)), self.adult("b", .65, 1100, age=self.age(21, 58))
            kids = self.kids(["a", "b"], high=min(17, a["age"] - 18)); people = [a, b, *kids]
            if self.yes(.60):
                a["spouse"], b["spouse"] = "b", "a"; returns = [[["a", "b"], [k["id"] for k in kids]]]
            else:
                returns = [[["a"], [k["id"] for k in kids]], [["b"], []]]; entered["related"] = {"b": False} if self.yes(.30) else {}
            if self.yes(.15): (a if self.yes(.5) else b)["incapacitated"] = True
        elif kind in ("parent and stepparent", "parent and partner"):
            wed = kind == "parent and stepparent"
            a, b = self.adult("a", .45, age=self.age(22, 52)), self.adult("b", .70, 1100, age=self.age(22, 58)); kids = self.kids(["a"], high=min(17, a["age"] - 18)); self.support(kids, .35)
            if wed:
                a["spouse"], b["spouse"] = "b", "a"
                if len(kids) < 3 and self.yes(.35): kids.append(dict(id="c8", age=self.age(0, 5), parents=["a", "b"]))
                elif len(kids) < 3 and self.yes(.15): kids.append(dict(id="c9", age=self.age(2, 17), parents=["b"]))
                if self.yes(.12): (a if self.yes(.5) else b)["incapacitated"] = True
                returns = [[["a", "b"], [k["id"] for k in kids]]]
            else:
                returns = [[["a"], [k["id"] for k in kids]], [["b"], []]]; entered["related"] = {"b": False} if self.yes(.50) else {}
            people = [a, b, *kids]
        elif kind == "parent and grown child":
            a = self.adult("a", .55, age=self.age(38, 60)); kids = self.kids(["a"], count=self.of([(1, .6), (2, .4)]), low=5) if self.yes(.8) else []
            g = dict(id="g", age=18 if self.yes(.45) else self.age(19, 24), parents=["a"]); at_school = g["age"] == 18 and self.yes(.65)
            if at_school: g["student"] = True
            if g["age"] == 18 and self.yes(.35): g["turns18"] = self.age(1, 12)
            if self.yes(.25 if at_school else .5):
                g["wages"] = self.dollars(700, .6, 80, 3000); g["hours"] = round(g["wages"] / 11, 1)
            people = [a, *kids, g]; own = self.yes(.10 if at_school else .45); mine = []
            self.support([*kids, *([g] if g["age"] < 21 else [])], .38)
            if not at_school and self.yes(.30):
                baby = dict(id="y", age=self.age(0, 3), parents=["g"]); people.append(baby); mine = ["y"]; self.support([baby], .35)
            elif not at_school and self.yes(.05): g["pregnant"] = True
            returns = [[["a"], [k["id"] for k in kids]], [["g"], mine]] if own else [[["a"], [k["id"] for k in kids] + ["g"] + mine]]
        elif kind == "parent and grandparent":
            a = self.adult("a", .50, 800, age=self.age(19, 38), parents=["z"]); z = self.adult("z", .35, 1100, age=min(a["age"] + self.age(18, 36), 82)); kids = self.kids(["a"], high=min(17, a["age"] - 18)); people = [z, a, *kids]
            if self.yes(.25):
                x = self.adult("x", .45, 1200, age=z["age"] + self.age(0, 4), spouse="z"); z["spouse"] = "x"; a["parents"] = ["z", "x"]; people.insert(1, x)
            if self.yes(.15) and z["age"] < 58: people.append(dict(id="u", age=self.age(6, 17), parents=list(a["parents"])))
            grown = [q["id"] for q in people if q["id"] in "zx"]; more = [q["id"] for q in people if q["id"] == "u"]; self.support(kids, .38)
            returns = [[grown, more], [["a"], [k["id"] for k in kids]]] if self.yes(.55) else [[grown, ["a", *[k["id"] for k in kids], *more]]]
        elif kind == "relative":
            who = self.of([("grandmother", .60), ("aunt", .22), ("sister", .18)]); home["kind"] = kind = f"relative: {who}"
            a = self.adult("a", .35 if who == "grandmother" else .5, age=self.age(45, 80) if who == "grandmother" else self.age(24, 58) if who == "aunt" else self.age(18, 26))
            kids = [dict(k, caretaker="a") for k in self.kids([], high=min(17, max(a["age"] - 1, 4)))]; people = [a, *kids]; filers = ["a"]; self.support(kids, .25)
            if who == "grandmother" and self.yes(.22):
                b = self.adult("b", .40, 1200, age=a["age"] + self.age(0, 5), spouse="a"); a["spouse"] = "b"; people.insert(1, b); filers = ["a", "b"]
            elif who != "sister" and a["age"] < 60 and self.yes(.15): people.append(dict(id="u", age=self.age(3, 17), parents=["a"]))
            rest = [q["id"] for q in people if q["id"] not in filers]; returns = [[filers, rest]] if who != "sister" or self.yes(.7) else [[[], [*filers, *rest]]]
        elif kind == "minor parent":
            m = dict(id="m", age=self.age(15, 17), parents=[]); baby = dict(id="y", age=self.age(0, 1), parents=["m"]); how = self.of([("home", .60), ("relative", .12), ("alone", .16), ("pair", .12)])
            if self.yes(.35): m["wages"] = self.dollars(500, .5, 80, 1500); m["hours"] = round(m["wages"] / 10, 1); m["pupil"] = self.yes(.7)
            home["kind"] = kind = f"minor parent, {dict(alone='alone', home='in a parent’s home', pair='with the other parent', relative='with a relative')[how]}"; people = [m, baby]
            if how == "home":
                a = self.adult("a", .55, age=self.age(33, 50)); m["parents"] = ["a"]; people = [a, m, baby]
                if self.yes(.35):
                    b = self.adult("b", .70, 1100, age=self.age(35, 55), spouse="a"); a["spouse"] = "b"; m["parents"] = ["a", "b"]; people.insert(1, b)
                elif self.yes(.25): self.give(m)
                if self.yes(.4): people.append(dict(id="c0", age=self.age(3, 14), parents=list(m["parents"])))
                grown = [q["id"] for q in people if q["age"] >= 18]; returns = [[grown, [q["id"] for q in people if q["age"] < 18]]]
            elif how == "relative":
                a = self.adult("a", .45, age=self.age(40, 72)); m["caretaker"] = "a"; people = [a, m, baby]; returns = [[["a"], ["m", "y"]]]
            else:
                m["age"] = self.age(16, 17); home["good_cause"] = self.yes(.75); m["pupil"] = m.get("pupil", True)
                if how == "pair":
                    f = dict(id="f", age=self.age(16, 17), parents=[]); baby["parents"] = ["m", "f"]; people.insert(1, f)
                    if self.yes(.6): f["wages"] = self.dollars(600, .5, 80, 2000); f["hours"] = round(f["wages"] / 10, 1)
                returns = [[[], [q["id"] for q in people]]]
            if how != "pair": self.support([baby], .30)
            if self.yes(.10): self.on_ssi(m)
            elif self.yes(.10): self.on_ssi(baby)
            if self.yes(.06): m["alien"] = True; m.pop("ssi", None)
            if "f" in {q["id"] for q in people} and self.yes(.12): next(q for q in people if q["id"] == "f")["alien"] = True
        else:
            w = self.adult("a", .5, age=self.age(19, 38), pregnant=True); people, returns = [w], [[["a"], []]]
        # SSI, incapacity, immigration status, savings, care costs
        if kids and self.yes(.08): self.on_ssi(kids[int(self.r() * len(kids))])
        if g and self.yes(.12): self.on_ssi(g)
        if a and self.yes(.07): self.on_ssi(a)
        elif b and self.yes(.07): self.on_ssi(b)
        elif a and kind == "one parent" and self.yes(.05): a["incapacitated"] = True
        if z and self.yes(.15): self.on_ssi(z)
        if a and self.yes(.08):
            for q in [a] + ([b] if b and self.yes(.6) else []):
                q["alien"] = True; q.pop("ssi", None)
            if kids and self.yes(.35):
                for k in kids if self.yes(.3) else kids[:1]:
                    k["alien"] = True; k.pop("ssi", None)
        elif b and self.yes(.04): b["alien"] = True; b.pop("ssi", None)
        elif kids and self.yes(.015): kids[0]["alien"] = True; kids[0].pop("ssi", None)
        grown = [q for q in people if q["age"] >= 18]
        if grown and self.yes(.10): grown[int(self.r() * len(grown))]["savings"] = self.dollars(1800, 1.0, 100, 20000)
        payer = next((x for x in (a, b) if x and x.get("wages") and any(x["id"] in k["parents"] or k.get("caretaker") == x["id"] for k in kids)), None)
        small = [k["id"] for k in kids if k["age"] < 13]
        if payer and small and self.yes(.20): home["care"] = {"amount": self.dollars(160, .5, 30, 380), "by": payer["id"], "for": small}
        home["people"], home["returns"] = people, returns
        return home


def draw(count, seed=20261226):
    d = DrawMs(seed)
    return [d.home(n) for n in range(count)]


FOCUS = {"one child on SSI, one not": 2000, "grown child of 21 or older on SSI, younger child": 1000, "support on a grandmother": 1000, "support on a mother of 17": 1000}


def draw_focus(seed=13192, counts=None):
    """Homes of the kinds in which one amount of support is entered on a grown-up or on a mother of 17, and the entries don't say for whom it is. "order" is the whole amount;
    tally_focus_ms.py works the law out for each reading. Here the support is for the first child without SSI, or for the baby."""
    d, homes = DrawMs(seed), []
    for kind, count in (counts or FOCUS).items():
        for n in range(count):
            entered = dict(ssi="worked out" if d.yes(.30) else "entered", ids="all" if d.yes(.60) else "none", step=False, support="parent", own=d.yes(.40), related={}); order = d.dollars(330, .6, 40, 1100)
            if kind.startswith("one child"):
                a = d.adult("a", .45, age=d.age(24, 52)); kids = d.kids(["a"], count=d.of([(2, .65), (3, .35)]), high=min(17, a["age"] - 18)); d.on_ssi(kids[int(d.r() * len(kids))]); people = [a, *kids]; returns = [[["a"], [k["id"] for k in kids]]]; to = "a"
            elif kind.startswith("grown child"):
                a = d.adult("a", .45, age=d.age(42, 60)); kids = d.kids(["a"], count=d.of([(1, .6), (2, .4)]), low=4); g = dict(id="g", age=d.age(21, a["age"] - 19 if a["age"] < 55 else 35), parents=["a"]); d.on_ssi(g); people = [a, *kids, g]; to = "a"
                returns = [[["a"], [k["id"] for k in kids]], [["g"], []]] if d.yes(.4) else [[["a"], [k["id"] for k in kids] + ["g"]]]
            elif kind.endswith("grandmother"):
                a = d.adult("a", .45, 800, age=d.age(18, 34), parents=["z"]); z = d.adult("z", .40, 1100, age=a["age"] + d.age(18, 34)); kids = d.kids(["a"], count=d.of([(1, .65), (2, .35)]), high=min(12, a["age"] - 17)); people = [z, a, *kids]; to = "z"
                d.on_ssi(a) if d.yes(.30) else d.on_ssi(z) if d.yes(.15) else None
                returns = [[["z"], ["a", *[k["id"] for k in kids]]]] if d.yes(.55) else [[["z"], []], [["a"], [k["id"] for k in kids]]]
            else:
                a = d.adult("a", .45, age=d.age(34, 48)); m = dict(id="m", age=17, parents=["a"]); y = dict(id="y", age=d.age(0, 1), parents=["m"]); kids = [y]; people = [a, m, y]; to = "m" if d.yes(.6) else "a"
                if d.yes(.35): people.append(dict(id="c0", age=d.age(4, 14), parents=["a"]))
                d.on_ssi(y) if d.yes(.40) else d.on_ssi(m) if d.yes(.35) else None
                returns = [[["a"], [q["id"] for q in people if q["id"] != "a"]]]
            if d.yes(.08): next(q for q in people if q["id"] == to)["alien"] = True; next(q for q in people if q["id"] == to).pop("ssi", None)
            first = next((k for k in kids if not k.get("ssi")), kids[0]); first["gets"] = [{"amount": order, "for": first["id"]}]
            homes.append(dict(n=f"f{len(homes)}", kind=f"focus: {kind}", entered=entered, good_cause=True, people=people, returns=returns, held={first["id"]: to}, order=dict(amount=order, to=to)))
    return homes


def holder(home, q, g):
    """Who the support for person q is entered on. The one who holds it is the payee."""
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
    """The home as law_ms.py wants it: support with its payee, and, where the model works SSI out, what it found (a list of 12 amounts for each person)."""
    h = dict(home, people=[dict(q) for q in home["people"]])
    for i, q in enumerate(h["people"]):
        q["gets"] = [dict(g, to=holder(home, q, g)) for g in q.get("gets") or []]
        if home["entered"]["ssi"] == "worked out":
            q["ssi"] = [x > 0 for x in ssi[i]]
        elif q.get("ssi"):
            q["ssi"] = True
    return h


def entries(home, first=1):
    """People's entries, tax units, marital units and the unit's entries. All homes with the same way of SSI get the same variables (policyengine-core#810)."""
    how, people = home["entered"], home["people"]; number = {q["id"]: first + i for i, q in enumerate(people)}; at = {q["id"]: i for i, q in enumerate(people)}
    filers = {x for f, _ in home["returns"] for x in f}; rows = []; care = home.get("care") or {}
    for q in people:
        named = [x for x in q.get("parents") or [] if x in number]
        if how["ids"] == "all" and how["step"] and q["age"] < 18 and len(named) == 1:  # the stepparent is named, too
            mate = people[at[named[0]]].get("spouse")
            named += [mate] if mate in number else []
        links = [number[x] for x in named][:dict(all=2, one=1, none=0)[how["ids"]]]
        row = {"age": q["age"], "person_id": number[q["id"]], "parent_1_id": links[0] if links else 0, "parent_2_id": links[1] if len(links) > 1 else 0,
               "is_tax_unit_dependent": q["id"] not in filers, "is_related_to_head_or_spouse": how["related"].get(q["id"], True), "is_disabled": bool(q.get("incapacitated") or q.get("ssi")),
               "is_pregnant": bool(q.get("pregnant")), "is_in_secondary_school": bool(q.get("student")), "ms_tanf_attends_school_at_least_half_time": 5 <= q["age"] < 18 and q.get("pupil", True) or bool(q.get("student")),
               "social_security_birth_month": q.get("turns18") or 0, "immigration_status": "UNDOCUMENTED" if q.get("alien") else "CITIZEN",
               "employment_income_before_lsr": 12 * float(q.get("wages") or 0), "pension_income": 12 * float(q.get("other") or 0), "child_support_received": 0.0,
               "own_children_in_household": sum(q["id"] in (k.get("parents") or []) for k in people) if how["own"] else 0,
               "pre_subsidy_childcare_expenses": 12 * care["amount"] / len(care["for"]) if q["id"] in care.get("for", []) else 0.0}
        row.update({"ssi": 500 if q.get("ssi") else 0} if how["ssi"] == "entered" else {"meets_ssi_disability_criteria": bool(q.get("ssi") and q["age"] < 65)})
        rows.append(row)
    for q in people:
        for g in q.get("gets") or []:
            rows[at[holder(home, q, g)]]["child_support_received"] += 12 * g["amount"]
    wed = [sorted((at[q["id"]], at[q["spouse"]])) for q in people if q.get("spouse") in at and at[q["id"]] < at[q["spouse"]]]; paired = {i for w in wed for i in w}
    return dict(people=rows, tax_unit=[[at[x] for x in f + d] for f, d in home["returns"]], marital_unit=wed + [[i] for i in range(len(people)) if i not in paired],
                spm_unit={"spm_unit_cash_assets": sum(q.get("savings") or 0 for q in people), "ms_ccpp": 0})


MONTHLY = {"ssi", "ms_ccpp", "ms_tanf_attends_school_at_least_half_time"}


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
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}}
        s["families"][f"h{h}fam"] = {"members": names}
        s["households"][f"h{h}hh"] = {"members": names, "state_code": {"2026": "MS"}}
    return s


if __name__ == "__main__":
    import collections, sys
    homes = draw(int(sys.argv[1]) if len(sys.argv) > 1 else 12000); print(collections.Counter(h["kind"] for h in homes).most_common())
    has = lambda f: sum(any(f(q) for q in h["people"]) for h in homes) / len(homes)
    print(*(f"{k}: {v:.3f}" for k, v in dict(ssi=has(lambda q: q.get("ssi")), ssi_child=has(lambda q: q.get("ssi") and q["age"] < 18), alien=has(lambda q: q.get("alien")), alien_child=has(lambda q: q.get("alien") and q["age"] < 18), support=has(lambda q: q.get("gets")),
          grown=has(lambda q: q["id"] == "g"), wages=has(lambda q: q.get("wages") and q["age"] >= 18), savings=has(lambda q: q.get("savings", 0) > 2000), care=sum("care" in h for h in homes) / len(homes), worked_out=sum(h["entered"]["ssi"] == "worked out" for h in homes) / len(homes)).items()), sep="\n")
    from law_ms import by_law
    got = [by_law(true_home(h, [[500 * bool(q.get("ssi"))] * 12 for q in h["people"]]), (2026, 1))[0] for h in homes]; print("a grant by law in", sum(x > 0 for x in got) / len(got))
