"""Made-up families for the comparison of a stepparent's grants, a few written out by hand, and how they are entered.

Every child's ids name the parent here and a parent who lives elsewhere. Nobody has savings. "payee": the legal parent is entered as the payee ("entered") or nobody is ("blank").
"head": None, "a" (the parent) or "b" (the husband or wife) is entered as the household head."""
from sweep_homes_ms import DrawMs, draw as draw_mixed, entries

MONTHLY = {"ssi", "ms_ccpp", "ms_tanf_attends_school_at_least_half_time", "ms_tanf_is_payee"}
person = lambda i, age, wages=0, ssi=False, **k: dict(id=i, age=age, wages=wages, ssi=ssi, incapacitated=ssi, hours=round(min(wages / 10, 90), 1), history=True, **k)


def family(n, kind, people, payee="blank", head=None, good_cause=True, returns=None, entered=None, care=None):
    for q in people:
        if q["age"] < 18:
            q.setdefault("pupil", True)
    grown = [q["id"] for q in people if q["id"] in ("a", "b")]
    home = dict(n=n, kind=kind, people=people, good_cause=good_cause, payee=payee, head=head, returns=returns or [[grown, [q["id"] for q in people if q["id"] not in grown]]],
                entered=entered or dict(ssi="entered", ids="all", step=False, support="child", own=False, related={}))
    return dict(home, care=care) if care else home


def couple(age_a, wages_a, ssi_a, age_b, wages_b, **k):
    return [person("a", age_a, wages_a, ssi_a, parents=[], spouse="b", **k), person("b", age_b, wages_b, parents=[], spouse="a")]


def kid(i, age, wages=0, ssi=False):
    return person(i, age, wages, ssi, parents=["a"])


def by_hand():
    """(family, year, amount a month by law, worked out by hand)."""
    out = []
    add = lambda name, people, year, law, **k: out.append((family(name, "by hand", people, **k), year, law))
    for payee in ("blank", "entered"):
        for head in (None, "b"):
            t = f"payee {payee}, head {head or 'blank'}"
            add(f"mother of 17 on SSI $650, husband $431, one child; {t}", [*couple(17, 650, True, 20, 431), kid("c0", 1)], 2026, 200, payee=payee, head=head)  # 0.6 x (339 - 2) = 202, most 200
            add(f"mother of 17 $400, husband $275, a twin on SSI; {t}", [*couple(17, 400, False, 20, 275), kid("c0", 1), kid("c1", 1, 0, True)], 2026, 90, payee=payee, head=head)  # 0.6 x (460 - 310)
            add(f"mother of 17 $530, husband $230, a twin on SSI; {t}", [*couple(17, 530, False, 20, 230), kid("c0", 1), kid("c1", 1, 0, True)], 2026, 12, payee=payee, head=head)  # 0.6 x (460 - 440)
            add(f"mother of 17 $400, husband $600, a twin on SSI; {t}", [*couple(17, 400, False, 20, 600), kid("c0", 1), kid("c1", 1, 0, True)], 2026, 0, payee=payee, head=head)  # 0.6 x (460 - 310 - 171) < 0
            add(f"mother of 17 $300, husband $470, a twin on SSI; {t}", [*couple(17, 300, False, 20, 470), kid("c0", 1), kid("c1", 1, 0, True)], 2026, 125, payee=payee, head=head)  # 0.6 x (460 - 210 - 41)
            add(f"mother of 17 $400, husband of 17 $275 at school, a twin on SSI; {t}", [*couple(17, 400, False, 17, 275), kid("c0", 1), kid("c1", 1, 0, True)], 2026, 90, payee=payee, head=head)
            add(f"mother of 19 $400, husband of 17 $275 at school, a twin on SSI; {t}", [*couple(19, 400, False, 17, 275), kid("c0", 1), kid("c1", 1, 0, True)], 2026, 90, payee=payee, head=head)  # 0.6 x (460 - 310)
            add(f"mother of 17 $300 in her mother's home, husband $470; {t}", [person("z", 40, parents=[]), *[dict(q, parents=["z"]) if q["id"] == "a" else q for q in couple(17, 300, False, 20, 470)], kid("c0", 1)], 2026, 260, payee="blank", head=None)  # three people, her wages don't count, $41 of his do: 0.6 x (581 - 41), most 260
            add(f"mother of 17 $400, husband $100, one child, nobody on SSI; {t}", [*couple(17, 400, False, 20, 100), kid("c0", 1)], 2026, 90, payee=payee, head=head)  # 0.6 x (460 - 310)
            add(f"mother of 17 $0, husband $275, a twin on SSI; {t}", [*couple(17, 0, False, 20, 275), kid("c0", 1), kid("c1", 1, 0, True)], 2026, 236, payee=payee, head=head)  # 0.6 x 460 = 276, most 236
        add(f"mother, stepfather $250, student $475, two younger, one on SSI; payee {payee}", [*couple(38, 0, False, 40, 250), kid("c0", 15, 475), kid("c1", 4, 0, True), kid("c2", 5)], 2026, 260, payee=payee)  # 0.6 x 581 = 348, most 260
        add(f"mother on SSI, stepfather $183, student $265, 2020; payee {payee}", [*couple(38, 0, True, 40, 183), kid("c0", 15, 265)], 2020, 110, payee=payee)  # 0.6 x 218 = 130, most 110
        add(f"mother on SSI, stepfather $431, student $700; payee {payee}", [*couple(35, 0, True, 37, 431), kid("c0", 16, 700)], 2026, 200, payee=payee)  # 0.6 x (339 - 2) = 202, most 200
        add(f"mother on SSI, stepfather $300, student $700; payee {payee}", [*couple(35, 0, True, 37, 300), kid("c0", 16, 700)], 2026, 200, payee=payee)
        add(f"mother $90, stepfather $700, child, student $700 on SSI; payee {payee}", [*couple(35, 90, False, 37, 700), kid("c0", 6), kid("c1", 16, 700, True)], 2026, 113, payee=payee)  # 0.6 x (460 - 271)
    return out


class Mine(DrawMs):
    def pay(self, share, middle=420, high=1600):
        return self.dollars(middle, .6, 40, high) if self.yes(share) else 0

    def stepfamily(self, n):
        a_ssi = self.yes(.35)
        people = couple(self.age(24, 50), self.pay(.45), a_ssi, self.age(24, 58), self.pay(.80, 380))
        if self.yes(.10): people[self.yes(.5)]["other"] = self.dollars(150, .6, 20, 600)
        kids = []
        for i in range(self.of([(1, .30), (2, .35), (3, .22), (4, .13)])):
            age = self.age(14, 17) if i == 0 and self.yes(.70) else self.age(0, 17)
            kids.append(kid(f"c{i}", age, self.pay(.75, 400, 1200) if age >= 14 else 0, self.yes(.25 if i else .08)))
        for q in kids:
            q["pupil"] = self.yes(.93)
        if self.yes(.12): kids[0]["gets"] = [dict(amount=self.dollars(180, .5, 30, 500), **{"for": "c0"})]
        if self.yes(.03): kids[-1]["alien"] = True; kids[-1]["ssi"] = kids[-1]["incapacitated"] = False
        care = None
        if self.yes(.04) and people[0]["wages"] and any(q["age"] < 13 for q in kids): care = dict(amount=self.dollars(120, .4, 30, 300), by="a", **{"for": [q["id"] for q in kids if q["age"] < 13]})
        return family(f"s{n}", "stepfamily", [*people, *kids], "entered" if self.yes(.4) else "blank", self.of([(None, .6), ("a", .2), ("b", .2)]), care=care)

    def minor_mother(self, n):
        a = self.age(15, 17); b = self.age(16, 26)
        people = couple(a, self.pay(.75), self.yes(.30), b, self.pay(.80, 380))
        people[0]["pupil"] = self.yes(.9)
        kids = [kid(f"c{i}", self.age(0, 1), 0, self.yes(.35)) for i in range(self.of([(1, .55), (2, .45)]))]
        if self.yes(.10): kids[0]["gets"] = [dict(amount=self.dollars(150, .5, 30, 400), **{"for": "c0"})]
        return family(f"m{n}", "mother under 18, husband not the father", [*people, *kids], "entered" if self.yes(.4) else "blank", self.of([(None, .6), ("a", .1), ("b", .3)]))

    def young_husband(self, n):
        people = couple(self.age(18, 21), self.pay(.7), self.yes(.25), self.age(16, 17), self.pay(.85, 380)); people[1]["pupil"] = self.yes(.9)
        kids = [kid(f"c{i}", self.age(0, 2), 0, self.yes(.4)) for i in range(self.of([(1, .55), (2, .45)]))]
        return family(f"h{n}", "mother of 18 to 21, husband under 18 not the father", [*people, *kids], "entered" if self.yes(.4) else "blank")

    def grandparent(self, n):
        """A mother under 18 with a husband who isn't the father, in her own mother's home. By page 159 she is a dependent child there."""
        people = couple(self.age(15, 17), self.pay(.6), False, self.age(18, 26), self.pay(.7, 380)); people[0]["parents"] = ["z"]
        z = person("z", self.age(36, 50), self.pay(.5), self.yes(.2), parents=[])
        kids = [kid("c0", self.age(0, 1), 0, self.yes(.2))]
        return family(f"g{n}", "the same in her mother's home", [z, *people, *kids], returns=[[["z"], []], [["a", "b"], ["c0"]]])


def draw(steps=1500, minors=700, homes=150, mixed=1000, husbands=150):
    d = Mine(13407)
    out = [d.stepfamily(n) for n in range(steps)] + [d.minor_mother(n) for n in range(minors)] + [d.grandparent(n) for n in range(homes)] + [d.young_husband(n) for n in range(husbands)]
    more = [dict(h, n=f"x{h['n']}", kind="mixed: " + h["kind"], payee="blank", head=None) for h in draw_mixed(3 * mixed, seed=134070) if h["entered"]["ssi"] == "entered"][:mixed]
    return out + more


def situation(homes, year):
    s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; next_id = 1
    months = [f"{year}-{m:02d}" for m in range(1, 13)]
    put = lambda name, v: {m: v for m in months} if name in MONTHLY else {str(year): v}
    entered = {h["payee"] for h in homes}; assert len(entered) == 1
    for h, home in enumerate(homes):
        e = entries(home, next_id); names = [f"h{h}p{i}" for i in range(len(e["people"]))]
        for i, (name, row, q) in enumerate(zip(names, e["people"], home["people"])):
            if home["entered"]["ids"] == "all" and not home["kind"].startswith("mixed") and q.get("parents"):  # the other parent lives elsewhere
                row["parent_2_id"] = 1_000_000 + next_id + i
            row["is_household_head"] = home["head"] == q["id"]
            row["weekly_hours_worked"] = round(float(q.get("hours") or 0) * 12 / 52, 6)
            if entered == {"entered"}: row["ms_tanf_is_payee"] = q["id"] == "a"
            s["people"][name] = {k: put(k, v) for k, v in row.items()}
        next_id += len(e["people"])
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]):
                s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        s["spm_units"][f"h{h}spm"] = {"members": names, **{k: put(k, v) for k, v in e["spm_unit"].items()}}
        s["families"][f"h{h}fam"] = {"members": names}
        s["households"][f"h{h}hh"] = {"members": names, "state_code": {str(year): "MS"}}
    return s
