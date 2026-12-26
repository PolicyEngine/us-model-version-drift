"""Made-up homes with two parents who can both work, their hours, what each earned in the 24 months before, and what somebody would enter. The law comes from hand rules (law_ms.py), not from the model."""
import copy, os, random
from sweep_homes_ms import DrawMs, MONTHLY, draw, draw_focus, entries

MONTHS = ["2026-01", "2026-10"]


class More(DrawMs):
    def worker(self, i, works, middle, **k):
        q = dict(id=i, **k)
        if self.yes(works):
            q["wages"] = self.dollars(middle, .7, 60, 4000); q["hours"] = round(q["wages"] / (7.25 + 10 * self.r()), 1)
            if self.yes(.25): q["business"] = True
        return q

    def extras(self, a, b, kids):
        """SSI, incapacity, immigration status, support for a child whose other parent lives elsewhere, savings."""
        x = self.r()
        if x < .05: self.on_ssi(kids[int(self.r() * len(kids))])
        elif x < .08: a["incapacitated"] = True
        elif x < .11: b["incapacitated"] = True
        elif x < .13: self.on_ssi(a)
        elif x < .15: self.on_ssi(b)
        elif x < .17: a["alien"] = True
        elif x < .19: b["alien"] = True
        elif x < .21: kids[0]["alien"] = True
        away = [k for k in kids if len(k.get("parents") or []) == 1]
        if away and self.yes(.30): self.give(away[0], 200)

    def entered(self, ids, **k):
        return dict(ssi="entered", ids=ids, step=False, support="parent" if self.yes(.5) else "child", own=False, related={}, hours=self.yes(.75), absent=self.yes(.5), **k)

    def blended(self, ids, turned=False):
        """b joins. a has one or two older children, and the two have one or two common ones. turned: the older children are b's."""
        a, b = self.worker("a", .40, 500, age=self.age(24, 45)), self.worker("b", .85, 1000, age=self.age(24, 50)); own = "b" if turned else "a"
        old = [dict(id=f"o{i}", age=self.age(5, min(15, a["age"] - 18, b["age"] - 18) if min(a["age"], b["age"]) > 23 else 5), parents=[own]) for i in range(self.of([(1, .7), (2, .3)]))]
        common = [dict(id=f"c{i}", age=self.age(0, 4), parents=["a", "b"]) for i in range(self.of([(1, .7), (2, .3)]))]; kids = old + common
        if self.yes(.08): (b if turned else a)["pregnant"] = True
        self.extras(a, b, kids); e = self.entered(ids); e["related"] = {"b": False}
        return dict(kind=f"{'the older child is of the parent who joins' if turned else 'a parent joins, the other has an older child'}, {'ids' if ids == 'all' else 'no ids'}", entered=e, people=[a, b, *kids], returns=[[["a"], [k["id"] for k in kids]], [["b"], []]])

    def couple(self, ids):
        a, b = self.worker("a", .35, 500, age=self.age(38, 55)), self.worker("b", .90, 1000, age=self.age(38, 58)); son = dict(id="g", age=self.of([(18, .6), (19, .2), (20, .2)]), parents=["a", "b"])
        if self.yes(.6): son["wages"] = self.dollars(600, .6, 80, 2500); son["hours"] = round(son["wages"] / 11, 1)
        kids = [dict(id=f"c{i}", age=self.age(son["age"] - 11, 17), parents=["a", "b"]) for i in range(self.of([(1, .4), (2, .4), (3, .2)]))]
        self.extras(a, b, kids); e = self.entered(ids); wed = self.yes(.6); son_here = self.yes(.8); mine = [*([son] if son_here else []), *kids]
        if wed: a["spouse"], b["spouse"] = "b", "a"
        return dict(kind=f"a couple{' and a grown child' if son_here else ''}, {'ids' if ids == 'all' else 'no ids'}", entered=e, people=[a, b, *mine], returns=[[["a", "b"], [k["id"] for k in mine]]] if wed else [[["a"], [k["id"] for k in mine]], [["b"], []]])

    def pregnant(self, ids):
        a, b = self.worker("a", .30, 500, age=self.age(22, 42), pregnant=True), self.worker("b", .85, 900, age=self.age(22, 50))
        kids = [dict(id=f"c{i}", age=self.age(0, min(a["age"], b["age"]) - 19), parents=["a", "b"]) for i in range(self.of([(1, .5), (2, .35), (3, .15)]))]
        self.extras(a, b, kids); e = self.entered(ids); e["related"] = {"b": False}
        return dict(kind=f"a parent joins, the mother is pregnant, {'ids' if ids == 'all' else 'no ids'}", entered=e, people=[a, b, *kids], returns=[[["a"], [k["id"] for k in kids]], [["b"], []]])

    def other(self):
        which = self.of([("niece", .4), ("mother of 17", .4), ("daughter of 17 with a baby", .2)]); e = self.entered("all"); e["absent"] = True; e["related"] = {"b": False}
        if which == "niece":
            a, b = self.worker("a", .40, 500, age=self.age(24, 45)), self.worker("b", .85, 1000, age=self.age(24, 50)); kids = [dict(id="o", age=self.age(5, 14), parents=[], caretaker="a"), dict(id="c", age=self.age(0, 4), parents=["a", "b"])]; people = [a, b, *kids]; up = ["a"]
        elif which == "mother of 17":
            z = self.worker("z", .45, 700, age=self.age(35, 50)); m = dict(id="m", age=17, parents=["z"]); b = self.worker("b", .85, 900, age=self.age(18, 24)); people = [z, m, b, dict(id="c", age=self.age(0, 1), parents=["m", "b"])]; up = ["z"]
        else:
            a, b = self.worker("a", .45, 700, age=self.age(35, 45)), self.worker("b", .85, 1000, age=self.age(35, 50)); people = [a, b, dict(id="m", age=17, parents=["a", "b"]), dict(id="y", age=self.age(0, 1), parents=["m"])]; up = ["a"]
            if self.yes(.4): people.append(dict(id="o", age=self.age(5, 14), parents=["a"]))
        return dict(kind=f"a parent joins, the other child is a {which}" if not which.startswith("daughter") else "a parent joins, their daughter of 17 has a baby", entered=e, people=people, returns=[[up, [q["id"] for q in people if q["id"] not in ("b", *up)]], [["b"], []]])


    def joined(self):
        """Two unmarried parents of common children only. b joins. Some hours are next to the limit."""
        a, b = self.worker("a", .55, 500, age=self.age(28, 45)), self.worker("b", .85, 800, age=self.age(28, 50))
        kids = [dict(id=f"c{i}", age=self.age(0, min(a["age"], b["age"]) - 20 if min(a["age"], b["age"]) < 37 else 16), parents=["a", "b"]) for i in range(self.of([(1, .3), (2, .3), (3, .2), (4, .1), (5, .1)]))]
        limit = self.yes(.15)
        for q in (a, b):
            if limit and q.get("wages") and self.yes(.6): q["hours"] = self.of([(99.99998, 1), (99.99999, 1), (100, 1), (100.00001, 1), (100.00002, 1)])
        if self.yes(.06): a["pregnant"] = True
        self.extras(a, b, kids); e = self.entered("all"); e["related"] = {"b": False}; e["hours"] = limit or self.yes(.85)
        return dict(kind="a parent joins, common children only" + (", hours next to the limit" if limit else ""), entered=e, people=[a, b, *kids], returns=[[["a"], [k["id"] for k in kids]], [["b"], []]])

    def grown(self):
        """A grown child names both adults, and a younger child is entered with one parent, or with both."""
        a, b = self.worker("a", .40, 500, age=self.age(40, 55)), self.worker("b", .85, 900, age=self.age(40, 58)); g = dict(id="g", age=self.of([(18, .3), (19, .2), (20, .3), (22, .2)]), parents=["b", "a"] if self.yes(.5) else ["a", "b"])
        if self.yes(.3): g["wages"] = self.dollars(600, .6, 80, 2500); g["hours"] = round(g["wages"] / 11, 1)
        both = self.yes(.7); kids = [dict(id=f"c{i}", age=self.age(2, 15), parents=["a", "b"] if both else ["a"]) for i in range(self.of([(1, .6), (2, .4)]))]
        self.extras(a, b, kids); e = self.entered("all"); full = self.yes(.3)
        if both and not full: e["cut"] = [k["id"] for k in kids]
        e["absent"] = full
        if self.yes(.5): e["related"] = {"b": False}
        wed = self.yes(.2)
        if wed: a["spouse"], b["spouse"] = "b", "a"; e["related"] = {}  # nobody marks a husband or wife as not related
        mine = [g, *kids]
        return dict(kind=f"a grown child names both adults, the younger child {'is entered in full' if full else 'names one parent'}", entered=e, people=[a, b, *mine], returns=[[["a", "b"], [k["id"] for k in mine]]] if wed else [[["a"], [k["id"] for k in mine]], [["b"], []]])


class Again(More):
    """The kinds of the last list: children without an adult, a couple without a common child, a pregnancy as the only claim, a daughter of 17 with a baby."""
    def some(self, q, works, middle):
        if self.yes(works): q["wages"] = self.dollars(middle, .7, 60, 2500); q["hours"] = round(q["wages"] / (7.25 + 10 * self.r()), 1)
        return q

    def alone(self):
        n = self.of([(2, .6), (3, .3), (4, .1)]); kids = [dict(id="k0", age=self.age(13, 17), parents=[])]; kids += [dict(id=f"k{i}", age=self.age(0, 15), parents=[]) for i in range(1, n)]
        for k in kids:
            if k["age"] >= 14: self.some(k, .5, 350)
            if k.get("wages"): k["pupil"] = self.yes(.5)
            if self.yes(.3): self.give(k, 200)
        pair = kids[0]["age"] >= 16 and self.yes(.35)
        if pair: kids[-1].update(age=self.age(0, 1), parents=["k0"]); kids[-1].pop("wages", None)
        if self.yes(.9): q = kids[0 if self.yes(.6) else int(self.r() * n)]; q["ssi"] = True; q["incapacitated"] = True
        if self.yes(.06): kids[1]["alien"] = True; kids[1].pop("ssi", None)
        e = self.entered("all" if self.yes(.75) else "none"); names = [k["id"] for k in kids]
        return dict(kind=f"children without an adult, {'a mother of 16 or 17' if pair else 'no parent'}", entered=e, people=kids, returns=[[[], names]] if self.yes(.5) else [[["k0"], names[1:]]], good_cause=self.yes(.75))

    def sides(self):
        a, b = self.worker("a", .50, 450, age=self.age(24, 50)), self.worker("b", .60, 600, age=self.age(24, 50)); a["spouse"], b["spouse"] = "b", "a"
        kids = [dict(id=f"{own}{i}", age=self.age(0, min(17, q["age"] - 19)), parents=[own]) for own, q in (("a", a), ("b", b)) for i in range(self.of([(1, .7), (2, .3)]))]
        if self.yes(.10): kids.append(dict(id="c", age=self.age(0, 4), parents=["a", "b"]))
        for q in kids:
            if self.yes(.20): self.on_ssi(q)
            if self.yes(.25): self.give(q, 200)
        for q in (a, b):
            if self.yes(.14): self.on_ssi(q)
            elif self.yes(.05): q["alien"] = True
            elif self.yes(.04): q["incapacitated"] = True
        people = [a, b, *kids]
        if a["age"] > 38 and self.yes(.4): people.append(self.some(dict(id="g", age=self.age(18, 20), parents=["a"]), .5, 500))
        return dict(kind="a couple with a child each" + (" and a common child" if kids[-1]["id"] == "c" else ""), entered=self.entered("all"), people=people, returns=[[["a", "b"], [q["id"] for q in people[2:]]]])

    def step(self):
        a, b = self.worker("a", .45, 450, age=self.age(26, 52)), self.worker("b", .60, 600, age=self.age(26, 55)); a["spouse"], b["spouse"] = "b", "a"
        kids = [dict(id=f"a{i}", age=self.age(0, min(17, a["age"] - 19)), parents=["a"]) for i in range(self.of([(1, .45), (2, .35), (3, .2)]))]; people = [a, b, *kids]
        for q in kids:
            if self.yes(.20): self.on_ssi(q)
            if self.yes(.25): self.give(q, 200)
        if self.yes(.14): self.on_ssi(a)
        elif self.yes(.05): a["alien"] = True
        elif self.yes(.05): a["incapacitated"] = True
        if self.yes(.10): self.on_ssi(b)
        elif self.yes(.06): b["alien"] = True
        if min(a["age"], b["age"]) > 38 and self.yes(.6): people.append(self.some(dict(id="g", age=self.age(18, 20), parents=self.of([(["a", "b"], .4), (["a"], .3), (["b"], .3)])), .6, 500))
        if self.yes(.12): z = dict(id="z", age=a["age"] + self.age(20, 30), other=self.dollars(700, .5, 200, 1800)); a["parents"] = ["z"]; people.append(z)
        e = self.entered("all"); e["absent"] = self.yes(.85); z_here = people[-1]["id"] == "z"; rest = [q["id"] for q in people[2:] if q["id"] != "z"]
        return dict(kind="a parent, a stepparent", entered=e, people=people, returns=[[["a", "b"], rest]] + ([[["z"], []]] if z_here else []))

    def expecting(self):
        turned = self.yes(.25); a, b = self.worker("a", .35, 350, age=self.age(22, 42)), self.worker("b", .70, 450, age=self.age(22, 45)); (b if turned else a)["pregnant"] = True
        kids = [dict(id=f"c{i}", age=self.age(0, 3), parents=["a", "b"]) for i in range(self.of([(1, .6), (2, .4)]))]; every = self.yes(.8)
        for k in kids if every else kids[:1]: k["alien"] = True
        if self.yes(.06): a["alien"] = True
        elif self.yes(.06): b["alien"] = True
        elif self.yes(.05): a["incapacitated"] = True
        e = self.entered("all"); e["related"] = {"b": False}
        return dict(kind=f"{'a pregnant mother' if turned else 'a father'} joins, an undocumented child", entered=e, people=[a, b, *kids], returns=[[["a"], [k["id"] for k in kids]], [["b"], []]])

    def young(self):
        a, b = self.worker("a", .45, 700, age=self.age(35, 45)), self.worker("b", .85, 1000, age=self.age(35, 50)); people = [a, b, dict(id="m", age=17, parents=["a", "b"]), dict(id="y", age=self.age(0, 1), parents=["m"])]
        if self.yes(.3): people.append(dict(id="o", age=self.age(5, 14), parents=["a"]))
        e = self.entered("all"); e["absent"] = True; e["related"] = {"b": False}; e["hours"] = self.yes(.3)
        return dict(kind="a parent joins, their daughter of 17 has a baby", entered=e, people=people, returns=[[["a"], [q["id"] for q in people[2:]]], [["b"], []]])


def again(seed=1319229):
    d = Again(seed); return [{"good_cause": True, **make(), "set": "again"} for make, count in ((d.alone, 2500), (d.sides, 3000), (d.step, 3000), (d.expecting, 2000), (d.young, 1000)) for _ in range(count)]


def more(seed=1319227):
    d = More(seed); return [dict(make(), good_cause=True, set="more") for make, count in ((d.joined, 6000), (d.grown, 3000)) for _ in range(count)]


def with_history(homes, seed=1319228):
    """before: a month's pay in the 24 months before the application. In 7 of 10 homes it is the pay of now."""
    d = More(seed)
    for h in homes:
        same = d.yes(.7)
        for q in h["people"]:
            if q["age"] >= 18: fresh = 0 if d.yes(.3) else d.dollars(900, .8, 60, 4000); q["before"] = (q.get("wages") or 0) if same else fresh
    return homes


def mine(seed=1319226):
    d = More(seed); out = []
    for make, count in ((lambda: d.blended("all"), 5000), (lambda: d.blended("none"), 2000), (lambda: d.blended("all", True), 1500), (lambda: d.couple("none"), 5000), (lambda: d.couple("all"), 2000), (lambda: d.pregnant("all"), 2500), (lambda: d.pregnant("none"), 1000), (d.other, 2500)):
        out += [dict(make(), good_cause=True, set="mine") for _ in range(count)]
    return out


def everything():
    sweep = [dict(h, set="sweep") for h in draw(12000)]; hours = copy.deepcopy(sweep)
    for h in hours: h["set"] = "sweep with hours"; h["entered"]["hours"] = True
    homes = sweep + [dict(h, set="focus") for h in draw_focus()] + with_history(hours + mine() + more()) + with_history(again(), seed=1319230)
    return [dict(h, n=i) for i, h in enumerate(homes)]


def situation(homes):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1
    put = lambda name, v: {m: v for m in MONTHS} if name in MONTHLY else {"2026": v}
    for h, home in enumerate(homes):
        e = entries(home, next_id); next_id += len(e["people"]); names = [f"h{h}p{i}" for i in range(len(e["people"]))]
        for name, row, q in zip(names, e["people"], home["people"]):
            if q["id"] in home["entered"].get("cut", []): row["parent_2_id"] = 0
            how = home["entered"]; here = {x["id"] for x in home["people"]}
            if how.get("absent") and how["ids"] == "all":  # an id that nobody here has, for a parent who lives elsewhere
                for k in ("parent_1_id", "parent_2_id"):
                    if q["age"] < 18 and not row[k]: row[k] = 10 ** 8 + next_id
            row["weekly_hours_worked_before_lsr"] = (q.get("hours") or 0) * 12 / 52 if how.get("hours") else 0
            row["self_employment_income_before_lsr"] = 0.0
            if q.get("business"): row["self_employment_income_before_lsr"], row["employment_income_before_lsr"] = row["employment_income_before_lsr"], 0.0
            s["people"][name] = {k: put(k, v) for k, v in row.items()}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]): s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}}
        s["families"][f"h{h}fam"] = {"members": names}; s["households"][f"h{h}hh"] = {"members": names, "state_code": {"2026": "MS"}}
    return s
