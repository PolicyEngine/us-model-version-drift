"""Draws made-up homes with a fixed seed, and turns a home into what somebody would enter in the model.

A home holds what is true (see law_nd.py) plus "returns": [[filers, dependents], ...], and "entered": how it is entered:
  ids: "all", "one" (only the first parent of each child) or "none"; for_parent: support for a child is entered for the parent;
  exclusion: what the state keeps is entered as such; parent_flag: own children are entered for young parents; student: 18 at school is entered.
Only Random.random() is used, so the draw is the same on every Python version."""
import importlib, math, os, random

SHARES = dict(  # what each home is; the text of the report quotes these
    kinds=[("one parent", .34), ("two parents", .36), ("parent and stepparent", .08), ("parent and partner", .04), ("parent and grown child", .07),
           ("relative", .03), ("minor parent", .04), ("pregnant, no child", .04)],
    children=[(1, .42), (2, .38), (3, .20)], ids=[("all", .46), ("one", .04), ("none", .50)])


def state_module():
    return importlib.import_module(f"state_{os.environ.get('COUNT_STATE', 'nd')}")


class Draw:
    def __init__(self, seed):
        self.r = random.Random(seed).random

    def yes(self, p):
        return self.r() < p

    def of(self, pairs):
        x = self.r() * sum(w for _, w in pairs)
        for v, w in pairs:
            x -= w
            if x < 0:
                return v
        return pairs[-1][0]

    def age(self, a, b):
        return a + int(self.r() * (b - a + 1))

    def dollars(self, middle, spread, low, high):
        z = math.sqrt(-2 * math.log(1 - self.r())) * math.cos(2 * math.pi * self.r())
        return int(min(max(middle * math.exp(spread * z), low), high))

    # ---- parts of a home
    def adult(self, i, works, pays, **k):
        q = dict(id=i, **k)
        if self.yes(works):
            q["wages"] = self.dollars(1700, .7, 100, 9000)
        if self.yes(.10):
            q["other"] = self.dollars(450, .6, 50, 1500)
        if self.yes(pays):
            alimony = self.yes(.15)
            q["pays"] = [dict(amount=self.dollars(300, .5, 40, 900), ordered=self.yes(.85 if alimony else .92), alimony=alimony)]
        return q

    def children(self, parents, count=None, low=0, high=17):
        kids = []
        for n in range(count or self.of(SHARES["children"])):
            q = dict(id=f"c{n}", age=self.age(low, high), parents=list(parents))
            if q["age"] >= 16 and self.yes(.10):
                q["wages"] = self.dollars(400, .4, 100, 900)
            kids.append(q)
        return kids

    def support(self, kids, share, giver_absent=True):
        """The absent parent's support, for one child or for each."""
        if kids and self.yes(share):
            each = self.yes(.6)
            state = self.yes(.25)
            for k in kids if each else kids[:1]:
                k["gets"] = [{"amount": self.dollars(250 / (1 + .5 * (len(kids) - 1) * each), .6, 30, 800), "for": k["id"], "state": state}]

    def on_ssi(self, q):
        for key in ("wages", "other"):
            q.pop(key, None)
        q["ssi"] = True

    def home(self, n):
        kind, people, returns, kids = self.of(SHARES["kinds"]), [], [], []
        entered = dict(ids=self.of(SHARES["ids"]), for_parent=self.yes(.5), exclusion=self.yes(.6), parent_flag=self.yes(.75), student=self.yes(.85))
        home = dict(n=n, kind=kind, entered=entered, good_cause=True)
        a = b = None
        if kind == "one parent":
            a = self.adult("a", .70, .10, age=self.age(19, 55)); kids = self.children(["a"], high=min(17, a["age"] - 18))
            people = [a, *kids]; returns = [[["a"], [k["id"] for k in kids]]]
            self.support(kids, .40)
            if self.yes(.06):
                a["alimony_in"] = self.dollars(350, .5, 50, 1200)
            if self.yes(.03):
                a["pregnant"] = True
        elif kind == "two parents":
            a, b = self.adult("a", .55, .04, age=self.age(20, 52)), self.adult("b", .82, .08, age=self.age(21, 58))
            kids = self.children(["a", "b"], high=min(17, a["age"] - 18)); people = [a, b, *kids]
            b["age"] = max(b["age"], max(k["age"] for k in kids) + 16)  # a parent, so old enough
            if self.yes(.70):
                a["spouse"], b["spouse"] = "b", "a"; returns = [[["a", "b"], [k["id"] for k in kids]]]
            else:
                returns = [[["a"], [k["id"] for k in kids]], [["b"], []]]
            if self.yes(.10):
                (a if self.yes(.5) else b)["incapacitated"] = True
        elif kind == "parent and stepparent":
            a, b = self.adult("a", .60, .06, age=self.age(22, 52), spouse="b"), self.adult("b", .82, .22, age=self.age(22, 58), spouse="a")
            kids = self.children(["a"], high=min(17, a["age"] - 18)); self.support(kids, .35)
            if len(kids) < 3 and self.yes(.35):
                kids.append(dict(id="c8", age=self.age(0, 5), parents=["a", "b"]))
            elif len(kids) < 3 and self.yes(.15):
                kids.append(dict(id="c9", age=self.age(2, 17), parents=["b"]))
                b["age"] = max(b["age"], kids[-1]["age"] + 16)
            people = [a, b, *kids]; returns = [[["a", "b"], [k["id"] for k in kids]]]
        elif kind == "parent and partner":
            a, b = self.adult("a", .65, .06, age=self.age(20, 52)), self.adult("b", .80, .18, age=self.age(20, 58))
            kids = self.children(["a"], high=min(17, a["age"] - 18)); self.support(kids, .35)
            people = [a, b, *kids]; returns = [[["a"], [k["id"] for k in kids]], [["b"], []]]
        elif kind == "parent and grown child":
            a = self.adult("a", .72, .08, age=self.age(40, 60)); kids = self.children(["a"], count=self.of([(1, .6), (2, .4)]), low=5)
            self.support(kids, .35)
            g = dict(id="g", age=18 if self.yes(.3) else self.age(19, 24), parents=["a"])
            if g["age"] == 18 and self.yes(.5):
                g["student"] = True
            if self.yes(.5):
                g["wages"] = self.dollars(900, .6, 100, 4000)
            if self.yes(.15):
                g["pays"] = [dict(amount=self.dollars(220, .5, 40, 700), ordered=self.yes(.92), alimony=False)]
            people = [a, *kids, g]; own = self.yes(.30 if g["age"] == 18 else .55) and not g.get("student"); mine = []
            if not g.get("student") and self.yes(.18):
                baby = dict(id="y", age=self.age(0, 3), parents=["g"]); people.append(baby); mine = ["y"]; self.support([baby], .35)
            elif not g.get("student") and self.yes(.05):
                g["pregnant"] = True
            elif self.yes(.10):
                g["gets"] = [{"amount": self.dollars(220, .5, 40, 600), "for": "g", "state": self.yes(.25)}]
            returns = [[["a"], [k["id"] for k in kids]], [["g"], mine]] if own else [[["a"], [k["id"] for k in kids] + ["g"] + mine]]
        elif kind == "relative":
            a = self.adult("a", .45, .05, age=self.age(42, 72)); kids = [dict(k, caretaker="a") for k in self.children([])]
            people = [a, *kids]; returns = [[["a"], [k["id"] for k in kids]]]; self.support(kids, .20)
        elif kind == "minor parent":
            m = dict(id="m", age=self.age(15, 17), parents=[]); baby = dict(id="y", age=self.age(0, 1), parents=["m"]); how = self.of([("alone", .40), ("home", .40), ("pair", .10), ("sibling", .10)])
            if self.yes(.45):
                m["wages"] = self.dollars(700, .5, 100, 2000)
            home["kind"] = kind = f"minor parent, {dict(alone='alone', home='in a parent’s home', pair='with the other parent', sibling='with a brother or sister')[how]}"
            people, kids = [m, baby], [baby]
            if how == "home":
                a = self.adult("a", .70, .08, age=self.age(34, 50)); m["parents"] = ["a"]; people = [a, m, baby]
                if self.yes(.45):
                    b = self.adult("b", .82, .08, age=self.age(35, 55), spouse="a"); a["spouse"] = "b"; m["parents"] = ["a", "b"]; people.insert(1, b)
                if self.yes(.4):
                    people.append(dict(id="c0", age=self.age(3, 14), parents=list(m["parents"])))
                grown = [q["id"] for q in people if q["age"] >= 18]; returns = [[grown, [q["id"] for q in people if q["age"] < 18]]]
            else:
                m["age"] = self.age(16, 17); home["good_cause"] = self.yes(.75)
                if how == "pair":
                    f = dict(id="f", age=self.age(16, 17), parents=[]); baby["parents"] = ["m", "f"]; people.insert(1, f)
                    if self.yes(.6):
                        f["wages"] = self.dollars(900, .5, 100, 2500)
                    if self.yes(.10):
                        f["pays"] = [dict(amount=self.dollars(150, .4, 40, 400), ordered=True, alimony=False)]
                if how == "sibling":
                    people.append(dict(id="z", age=self.age(5, 14), parents=[], caretaker="m"))
                returns = [[[], [q["id"] for q in people]]]
            if how != "pair":
                self.support([baby], .20)
            kids = []
        else:
            how = self.of([("alone", .45), ("partner", .22), ("husband", .18), ("mother", .15)])
            w = self.adult("a", .60, .06, age=self.age(19, 38), pregnant=True); people, returns = [w], [[["a"], []]]
            home["kind"] = kind = f"pregnant, no child, {dict(alone='alone', partner='with a partner', husband='with her husband', mother='in her mother’s home')[how]}"
            if how == "alone" and self.yes(.10):
                w["age"] = self.age(16, 17); home["good_cause"] = self.yes(.75); returns = [[[], ["a"]]]
            if how in ("partner", "husband"):
                b = self.adult("b", .80, .12, age=self.age(20, 42)); people.append(b)
                if how == "husband":
                    w["spouse"], b["spouse"] = "b", "a"; returns = [[["a", "b"], []]]
                    if self.yes(.10):
                        b["incapacitated"] = True
                else:
                    w["unborn_father"] = "b"; returns.append([["b"], []])
            if how == "mother":
                b = self.adult("b", .65, .05, age=self.age(42, 60)); w["parents"] = ["b"]; people.append(b)
                if self.yes(.12):
                    self.on_ssi(b)
                returns = [[["b"], []], [["a"], []]]
        # SSI, incapacity, a child elsewhere, care costs
        if kids and self.yes(.06):
            self.on_ssi(kids[int(self.r() * len(kids))])
        if a and kind in ("one parent", "relative", "parent and grown child", "parent and partner", "parent and stepparent") and self.yes(.05):
            self.on_ssi(a)
        elif kind == "two parents" and self.yes(.04):
            self.on_ssi(a if self.yes(.5) else b)
        elif a and kind == "one parent" and self.yes(.05):
            a["incapacitated"] = True
        if a and kids and self.yes(.04):
            a.setdefault("gets", []).append({"amount": self.dollars(230, .5, 40, 600), "for": "away", "state": self.yes(.25)})
        payer = next((x for x in (a, b) if x and x.get("wages") and any(x["id"] in k["parents"] or k.get("caretaker") == x["id"] for k in kids)), None)
        if payer and any(k["age"] < 13 and not k.get("ssi") for k in kids) and self.yes(.25):
            home["care"] = dict(amount=self.dollars(200, .5, 40, 380), by=payer["id"])
        home["people"], home["returns"] = people, returns
        return home


def draw(count, seed=20261226):
    d = Draw(seed)
    return [d.home(n) for n in range(count)]


def draw_stepfamilies(count, seed=20261227):
    """More homes with a parent and a stepparent, and with every parent id."""
    d, out, n = Draw(seed), [], 0
    while len(out) < count:
        h = d.home(n); n += 1
        if h["kind"] == "parent and stepparent":
            h["entered"]["ids"] = "all"; h["entered"]["away"] = True; h["n"] = f"s{len(out)}"; h["kind"] = "stepfamily with all ids"; out.append(h)
    return out


def settled(homes):
    """The same homes with every entry that settles a fact."""
    return [{**h, "n": f"e{h['n']}", "kind": "every entry: " + h["kind"], "entered": dict(ids="all", away=True, for_parent=False, exclusion=True, parent_flag=True, student=True, settle=True)} for h in homes]


# ---------------------------------------------------------------- what is entered
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]


def entries(home, first_id=1):
    """People's entries, tax units, marital units and the unit's entries. The same variables are entered for everybody in every home."""
    own = state_module(); how, people = home["entered"], home["people"]; number = {q["id"]: first_id + i for i, q in enumerate(people)}; at = {q["id"]: i for i, q in enumerate(people)}
    filers = {x for f, _ in home["returns"] for x in f}; rows = []
    has_child = {x for q in people for x in q.get("parents") or []}
    for q in people:
        links = [number[x] for x in (q.get("parents") or []) if x in number] if how["ids"] != "none" else []
        if how["ids"] == "one":
            links = links[:1]
        if how.get("away") and len(links) == 1:  # the parent who lives elsewhere is named too, by a number that nobody at home has
            links.append(500_000_000 + links[0])
        pays = q.get("pays") or []
        rows.append({"age": q["age"], "person_id": number[q["id"]], "parent_1_id": links[0] if links else 0, "parent_2_id": links[1] if len(links) > 1 else 0,
                     "is_tax_unit_dependent": q["id"] not in filers, "is_disabled": bool(q.get("incapacitated") or q.get("ssi")), "is_pregnant": bool(q.get("pregnant")),
                     "is_in_secondary_school": bool(q.get("student") and how["student"]), "employment_income_before_lsr": 12 * float(q.get("wages") or 0), "pension_income": 12 * float(q.get("other") or 0),
                     "alimony_income": 12 * (q.get("alimony_in") or 0), "own_children_in_household": sum(q["id"] in (k.get("parents") or []) for k in people) if (home.get("young") and q["age"] < 18 or how["parent_flag"] and q["age"] < 25 and q["id"] in "mfg") and q["id"] in has_child else 0,
                     "child_support_expense": 12 * sum(x["amount"] for x in pays if not x.get("alimony")), "alimony_expense": 12 * sum(x["amount"] for x in pays if x.get("alimony")),
                     "child_support_received": 0, "financial_assistance": 0, "health_insurance_premiums": 12 * (q.get("premiums") or 0), "nd_tanf_minor_caretaker_may_live_apart": bool(how.get("settle") and home["good_cause"] and q["age"] < 18), "ssi": 500 if q.get("ssi") else 0, **own.person_entries(q, how)})
    for q in people:
        for g in q.get("gets") or []:
            to = q
            if g["for"] != "away" and how["for_parent"] and q["age"] < 18:  # the parent, or the relative, who collects it
                to = next((x for x in people if x["id"] in (*(q.get("parents") or [])[:1], q.get("caretaker"))), q)
            row = rows[at[to["id"]]]
            if how.get("settle") and not g.get("state"):  # paid directly to the family: a cash contribution
                row["financial_assistance"] += 12 * g["amount"]; continue
            row["child_support_received"] += 12 * g["amount"]
            if g.get("state") and how["exclusion"]:
                row[own.EXCLUDED] += g["amount"]
    for i, more in (home.get("extra") or {}).items():  # entries that replace the drawn ones
        rows[at[i]].update(more)
    wed = [sorted((at[q["id"]], at[q["spouse"]])) for q in people if q.get("spouse") in at and at[q["id"]] < at[q["spouse"]]]; paired = {i for w in wed for i in w}
    return dict(people=rows, tax_unit=[[at[x] for x in f + d] for f, d in home["returns"]], marital_unit=wed + [[i] for i in range(len(people)) if i not in paired],
                spm_unit=own.unit_entries(home))


def situation(homes):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1; monthly, state = state_module().MONTHLY, state_module().STATE
    put = lambda name, v: {m: v for m in MONTHS} if name in monthly else {"2026": v}
    for h, home in enumerate(homes):
        e = entries(home, next_id); next_id += len(e["people"]); names = [f"h{h}p{i}" for i in range(len(e["people"]))]
        for name, row in zip(names, e["people"]):
            s["people"][name] = {k: put(k, v) for k, v in row.items()}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]):
                s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}}
        s["families"][f"h{h}fam"] = {"members": names}
        s["households"][f"h{h}hh"] = {"members": names, "state_code": {"2026": state}}
    return s


if __name__ == "__main__":
    import collections, sys
    homes = draw(int(sys.argv[1]) if len(sys.argv) > 1 else 5000); print(collections.Counter(h["kind"] for h in homes).most_common())
