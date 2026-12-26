"""Made-up homes of three groups that sweep_homes_nj.py doesn't draw, for the count of 13251 after 85aea4dc.
parents at school: a student of 17 or 18 with a child, with her parents, with the child's father or a partner, with a relative, or alone; and look-alikes: the small child is her brother or sister.
a cent: yearly income a cent under, at or a cent over the initial limit, in five patterns.
full-time: families with a pupil who earns money, and is_full_time_student entered for everybody.
Every person can have "row": yearly entries that replace the drawn ones. Truth for law_own.py is in the same home."""
import os, random
import sweep_homes_nj as s
from sweep_homes_nj import MONTHS, DrawNj

plain = s.entries


def entries(home, first=1):
    """The entries of sweep_homes_nj, with support on the person named in "on" and the rows replaced."""
    bare = dict(home, people=[{k: v for k, v in q.items() if k != "gets"} for q in home["people"]]); e = plain(bare, first)
    at = {q["id"]: i for i, q in enumerate(home["people"])}
    for q in home["people"]:
        row = e["people"][at[q["id"]]]
        for g in q.get("gets") or []: e["people"][at[g["on"]]]["child_support_received"] += 12 * g["amount"]
        row.update(q.get("row") or {})
        if home["group"] == "a cent": row.setdefault("alimony_expense", 0.0); row.setdefault("workers_compensation", 0.0)
        if home["group"].startswith("cases"): row.setdefault("alimony_expense", 0.0)
        if home["group"] == "full-time": row["is_full_time_student"] = bool(q.get("full_time"))
        for k in [k for k, v in row.items() if v is None]: del row[k]  # nothing entered
    return e


s.entries = entries


def situation(homes):
    """The families of case_homes.py are new applicants in every month."""
    made = s.situation(homes)
    for i, h in enumerate(homes):
        if h["group"].startswith("cases"): made["spm_units"][f"h{i}spm"]["is_tanf_enrolled"] = {m: False for m in MONTHS}
    return made


run_of = lambda home: (home["entered"]["ssi"], home["entered"]["style"], home["group"])


class DrawOwn(DrawNj):
    def entered(self):
        return dict(ssi="entered", style=self.of([("full", .75), ("roles", .25)]), ids=self.of([("all", .40), ("none", .55), ("one", .05)]), away=self.yes(.5), step=False, own=self.of([("nobody", .5), ("every", .40), ("filer", .10)]),
                    raising=False, support="parent", hours="total", school="default")

    def parent_at_school(self, n):
        how = self.of([("her parent", .45), ("the father", .20), ("a partner", .06), ("a relative", .06), ("alone", .05), ("look-alike", .18)])
        home = dict(n=f"s{n}", group="parents at school", kind=how, entered=self.entered(), good_cause=True)
        m = dict(id="m", age=18 if self.yes(.72) else 17, parents=[], student=True, full_time=True); grown = []; kids = []; returns = None
        if self.yes(.25): m["wages"] = self.dollars(400, .5, 60, 1500); m["hours"] = round(m["wages"] * 12 / 52 / (15.92 + 4 * self.r()), 1)
        if self.yes(.08): m["other"] = self.dollars(200, .6, 40, 700)
        babies = [dict(id=f"y{i}", age=self.age(0, 2), parents=["m"]) for i in range(2 if self.yes(.25) else 1)]
        if how in ("her parent", "look-alike"):
            a = self.adult("a", .45, age=self.age(35, 54)); grown = [a]; m["parents"] = ["a"]
            if self.yes(.28):
                b = self.mate(a, .60, low=34, i="b", spouse="a"); a["spouse"] = "b"; grown.append(b); m["parents"] = ["a", "b"]
            if how == "look-alike":
                babies = [dict(id=f"y{i}", age=self.age(0, 7), parents=list(m["parents"])) for i in range(len(babies))]
            elif self.yes(.30): kids = [dict(id="c0", age=self.age(1, 15), parents=list(m["parents"]))]
            names = ["m", *[q["id"] for q in (*babies, *kids)]]; filers = [q["id"] for q in grown]
            returns = [[filers, names]] if self.yes(.75) or how == "look-alike" else [[filers, [q["id"] for q in kids]], [["m"], [q["id"] for q in babies]]]
        elif how in ("the father", "a partner"):
            a = self.adult("a", .65, 1000, age=self.age(18, 27)); a["age"] = max(a["age"], 19); grown = [a]
            for q in babies:
                if how == "the father" and (q is babies[0] or self.yes(.4)): q["parents"] = ["m", "a"]
            names = [q["id"] for q in babies]; returns = [[["m"], names], [["a"], []]] if self.yes(.6) or how == "a partner" else [[["a"], names], [["m"], []]]
        elif how == "a relative":
            a = self.adult("a", .45, age=self.age(35, 66)); grown = [a]; m["caretaker"] = "a"; returns = [[["a"], ["m", *[q["id"] for q in babies]]]]
        else:
            returns = [[["m"], [q["id"] for q in babies]]]
        if home["entered"]["ids"] == "all" and not m["parents"] and self.yes(.7): m["row"] = {"parent_1_id": 20_000_000 + n}  # her own parent lives elsewhere
        people = [*grown, m, *kids, *babies]
        if self.yes(.55): self.on_ssi(m)
        if grown and self.yes(.12): self.on_ssi(grown[-1])
        young = [q for q in babies if how != "the father" or "a" not in q["parents"]]
        if young and self.yes(.65):
            for q in young if self.yes(.5) else young[:1]: q.setdefault("gets", []).append(dict(amount=self.dollars(220, .6, 30, 900), **{"for": q["id"]}, on=self.of([("m" if how != "look-alike" else "a", .55), (q["id"], .45)])))
        if self.yes(.30): m.setdefault("gets", []).append(dict(amount=self.dollars(220, .6, 30, 900), **{"for": "m"}, on=self.of([("m", .7), (grown[0]["id"] if grown else "m", .3)])))
        home.update(people=people, returns=returns); return home

    def full_time(self, n):
        home = dict(n=f"f{n}", group="full-time", kind="pupil with pay", entered=self.entered(), good_cause=True); home["entered"]["ids"] = self.of([("all", .5), ("none", .5)])
        a = self.adult("a", .45, age=self.age(35, 55)); grown = [a]
        if self.yes(.35): b = self.mate(a, .6, low=33, i="b", spouse="a"); a["spouse"] = "b"; grown.append(b)
        up = [q["id"] for q in grown]; age = self.of([(15, .2), (16, .25), (17, .30), (18, .25)]); full = self.yes(.70)
        k = dict(id="k", age=age, parents=up, student=True, full_time=full, pupil=full); k["wages"] = self.dollars(420, .5, 60, 1300); k["hours"] = round(k["wages"] * 12 / 52 / (15.92 + 4 * self.r()), 1)
        kids = [k] + ([dict(id="c0", age=self.age(1, 13), parents=up)] if self.yes(.5) else [])
        for q in kids[1:]: q["full_time"] = q["age"] >= 5
        if self.yes(.12): self.on_ssi(a)
        home.update(people=[*grown, *kids], returns=[[up, [q["id"] for q in kids]]]); return home


    def one_school(self, n):
        """is_in_k12_school is entered as false for one child or more, so the model reads false for everybody (policyengine-core#810). Every row holds what the model reads."""
        how = self.of([("one left, a pupil has pay", .30), ("a child of 5 at home, a pupil has pay", .15), ("two left, one has pay", .15), ("one left and has pay", .20), ("one left and has pay, another of 5, 16 or 17", .20)])
        home = dict(n=f"o{n}", group="false on school", kind=how, entered=self.entered(), good_cause=True); home["entered"]["ids"] = self.of([("all", .4), ("none", .6)]); home["entered"]["own"] = self.of([("nobody", .35), ("every", .65)])
        a = self.adult("a", .45, age=self.age(36, 56)); grown = [a]
        if self.yes(.35): b = self.mate(a, .6, low=35, i="b", spouse="a"); a["spouse"] = "b"; grown.append(b)
        up = [q["id"] for q in grown]; k = dict(id="k", parents=up); others = []
        if "a pupil has pay" in how:
            k.update(age=self.age(10, 17), pupil=True); others = [dict(id="c0", age=5 if "of 5" in how else self.age(16, 17), parents=up, pupil=False)]
            if k["age"] >= 14 and self.yes(.35): k["row"] = {"is_in_secondary_school": True}
        elif how == "two left, one has pay": k.update(age=self.age(16, 17), pupil=False); others = [dict(id="c0", age=self.age(16, 17), parents=up, pupil=False)]
        else:
            k.update(age=self.age(16, 17), pupil=False)
            if "another" in how: others = [dict(id="c0", age=self.of([(5, .3), (16, .35), (17, .35)]), parents=up)]
        if self.yes(.35): others.append(dict(id="c1", age=self.of([(self.age(0, 4), .4), (self.age(6, 15), .6)]), parents=up))
        k["wages"] = self.dollars(420, .5, 60, 1300); k["hours"] = round(k["wages"] * 12 / 52 / (15.92 + 4 * self.r()), 1); people = [*grown, *others, k]
        for q in people: q["row"] = {"is_in_k12_school": False, **q.get("row", {})}
        if self.yes(.35): self.on_ssi(a); a.setdefault("ss", self.dollars(250, .5, 40, 900))
        if self.yes(.15): a["paid"] = self.dollars(220, .5, 40, 800)
        home.update(people=people, returns=[[up, [q["id"] for q in people if q["id"] not in up]]]); return home


def cents(count=300):
    """count amounts of pay a cent apart, each a cent under, at and a cent over the limit. "cent": -1, 0 or 1. Amounts are in cents, so they are exact."""
    out = []; r = random.Random(13251)
    e = dict(ssi="entered", style="full", ids="none", away=False, step=False, own="every", raising=False, support="parent", hours="total", school="default"); D = lambda c: c / 100
    for name, start, profit, hours in (("wages from $65,536", 6553600, 0, 40), ("wages from $41,234 and $16,543.21 of profit", 4123400, 1654321, 15), ("wages from $48,000 and $3,000 of profit", 4800000, 300000, 15), ("wages from $48,000 at 40 hours and $3,000 of profit", 4800000, 300000, 40), ("wages from $131,072", 13107200, 0, 40)):
        for k in range(count):
            for d in (-1, 0, 1):
                w = start + k; paid = w + profit - 765600 - d
                a = dict(id="a", age=39, row=dict(employment_income_before_lsr=D(w), self_employment_income_before_lsr=D(profit), weekly_hours_worked_before_lsr=hours, alimony_expense=D(paid)))
                out.append(dict(n=f"c{len(out)}", group="a cent", kind=name, cent=d, count=12, entered=e, good_cause=True, people=[a, dict(id="c", age=8, parents=["a"])], returns=[[["a"], ["c"]]]))
    for k in range(count):  # ordinary incomes: two earners, a pension, workers' compensation, support for two children, support paid
        for d in (-1, 0, 1):
            limit = 12 * 96600; w1, w2, p, wc, s1, s2, paid = (r.randrange(lo, hi) for lo, hi in ((20000, 260000), (20000, 260000), (1000, 90000), (100, 60000), (1000, 120000), (1000, 120000), (0, 150000)))
            w1 += limit + d - (w1 + w2 + p + wc + s1 + s2 - paid); assert w1 > 0
            a = dict(id="a", age=39, spouse="b", row=dict(employment_income_before_lsr=D(w1), weekly_hours_worked_before_lsr=12, alimony_expense=D(paid), workers_compensation=D(wc)))
            b = dict(id="b", age=38, spouse="a", row=dict(employment_income_before_lsr=D(w2), weekly_hours_worked_before_lsr=9, pension_income=D(p)))
            kids = [dict(id="c", age=8, parents=["a", "b"], row=dict(child_support_received=D(s1))), dict(id="d", age=5, parents=["a", "b"], row=dict(child_support_received=D(s2)))]
            out.append(dict(n=f"c{len(out)}", group="a cent", kind="ordinary incomes, four people", cent=d, count=12, entered=e, good_cause=True, people=[a, b, *kids], returns=[[["a", "b"], ["c", "d"]]],
                            sums=dict(earned=w1 + w2, unearned=p + wc, support=s1 + s2, paid=paid)))
    return out


def draw(count=0):
    if os.environ.get("SET") == "same": return s.draw(count or 100000)
    if os.environ.get("SET") == "cases":
        from case_homes import CASES
        return CASES
    if os.environ.get("SET") == "school":
        d = DrawOwn(26121326); return [d.one_school(n) for n in range(3000)]
    d = DrawOwn(1325126); return [d.parent_at_school(n) for n in range(3000)] + [d.full_time(n) for n in range(900)] + cents()


if __name__ == "__main__":
    import collections
    h = draw(); print(len(h), collections.Counter((x["group"], x["kind"]) for x in h)); x = [q for q in h if q["group"] == "parents at school"]
    print("student on SSI", sum(any(p["id"] == "m" and p.get("ssi") for p in q["people"]) for q in x), "support on her", sum(any(g["on"] == "m" for p in q["people"] for g in p.get("gets") or []) for q in x)); print(x[0]); print(entries(x[0])["people"][0]); print(h[-1])
