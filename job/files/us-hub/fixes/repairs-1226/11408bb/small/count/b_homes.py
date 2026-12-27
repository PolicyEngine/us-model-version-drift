"""Homes for round bb. series(): the reader's two series, 500 sisters and 500 student mothers each, with the reader's entries. part_time(): 1,000 homes with somebody of 18 who goes to school part time beside other children.
Each home is {"n", "kind", "group", "rows" (people's entries), "wed", "unit" (the family's entries), "true" (for law_wa) or "law" (an amount)}."""
import math
from sweep_homes_wa import DrawWa, entries, true_home, holder
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]

def series():
    out = []
    for s, loss in (("first", lambda w: 2000 - w), ("second", lambda w: 1728 - w)):
        for i in range(500):
            w = 600 + 2 * i
            for own in (False, True):
                rows = [dict(age=41, person_id=1, parent_1_id=0, is_tax_unit_dependent=False, is_in_secondary_school=False, is_full_time_student=False, employment_income_before_lsr=24000, self_employment_income_before_lsr=-12 * loss(w)),
                        dict(age=18, person_id=2, parent_1_id=1, is_tax_unit_dependent=True, is_in_secondary_school=True, is_full_time_student=True, employment_income_before_lsr=12 * w, self_employment_income_before_lsr=0),
                        dict(age=0, person_id=3, parent_1_id=0, is_tax_unit_dependent=True, is_in_secondary_school=False, is_full_time_student=False, employment_income_before_lsr=0, self_employment_income_before_lsr=0)]
                g = math.floor(570 - max(w - 500, 0) / 2); out.append(dict(n=f"{s[0]}{i}{'m' if own else 's'}", kind="the student's baby" if own else "sisters", group=f"{s} series", rows=[dict(r, immigration_status="CITIZEN") for r in rows], wed=[], unit={}, law=(g if g >= 10 else 0) if own else 0))
    return out

def part_time(count, seed=20261601):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind = d.of([("one parent", .50), ("married parents", .32), ("unmarried parents", .08), ("aunt", .05), ("grandmother in the home", .05)]); people = []
        def adult(i, low, high, works=.6):
            q = dict(id=i, age=d.age(low, high))
            if d.yes(works): q["wages"] = d.dollars(850, .6, 80, 2600); q["hours"] = 30
            if q.get("wages") and d.yes(.12): q["business"] = -d.dollars(300, .8, 20, 1500)
            elif d.yes(.05): q["business"] = d.dollars(300, .7, 20, 1500)
            if d.yes(.08): q["other"] = d.dollars(220, .6, 30, 800)
            if d.yes(.07): q["ssi"] = True; q["incapacitated"] = True; q.pop("wages", None); q.pop("business", None)
            if d.yes(.07) and not q.get("ssi"): q["paid"] = d.dollars(170, .6, 20, 700); q["paid_for"] = 1
            return q
        a = adult("a", 36, 56); people.append(a)
        if kind in ("married parents", "unmarried parents"):
            b = adult("b", 36, 56); people.append(b)
            if kind == "married parents": a["spouse"], b["spouse"] = "b", "a"
        both = [q["id"] for q in people]; own = dict(caretaker="a") if kind == "aunt" else dict(parents=list(both))
        if kind == "grandmother in the home": people.append(adult("m", 60, 78, .25)); a["parents"] = ["m"]
        g = dict(id="g", age=18, student="part", **{k: (list(v) if isinstance(v, list) else v) for k, v in own.items()}); x = d.r()
        if x < .45: g["wages"] = d.dollars(700, .6, 50, 2000); g["hours"] = 15
        elif x < .55: g["other"] = d.dollars(220, .6, 30, 700)
        if d.yes(.03): g["ssi"] = True; g["incapacitated"] = True; g.pop("wages", None)
        kids = [dict(id=f"c{i}", age=d.age(1, 17) if d.yes(.7) else d.age(6, 17), **{k: (list(v) if isinstance(v, list) else v) for k, v in own.items()}) for i in range(d.of([(1, .5), (2, .35), (3, .15)]))]
        for k in kids:
            if k["age"] >= 14 and d.yes(.25): k["wages"] = d.dollars(350, .6, 30, 1200); k["hours"] = 10
            if k["age"] >= 15 and d.yes(.06): k["pupil"] = False
            if d.yes(.06): k["other"] = d.dollars(200, .6, 30, 600)
            if d.yes(.05): k["ssi"] = True; k["incapacitated"] = True; k.pop("wages", None)
        older = []
        if d.yes(.22): older = [dict(id="o", age=19 if d.yes(.55) else 20, student="full", **{k: (list(v) if isinstance(v, list) else v) for k, v in own.items()}, **(dict(wages=d.dollars(750, .55, 80, 2200), hours=20) if d.yes(.65) else {}))]
        elif d.yes(.10): older = [dict(id="o", age=d.age(21, 26), **{k: (list(v) if isinstance(v, list) else v) for k, v in own.items()}, **(dict(wages=d.dollars(900, .55, 80, 2200), hours=20) if d.yes(.6) else {}))]
        baby = [dict(id="y", age=d.age(0, 2), parents=["g"])] if d.yes(.04) else []
        rest = [*older, g, *kids, *baby]; people += rest; d.support(kids, .12)
        if d.yes(.10):
            for q in people: q["newcomer"] = True; q["tps"] = False
        elif d.yes(.05): d.of([(q, 1) for q in people])["alien"] = True
        how = dict(ssi="entered", ids=d.of([("all", .5), ("one", .05), ("none", .45)]), support=d.of([("parent", .5), ("child", .5)]), own=d.yes(.35), head=d.yes(.5) or kind == "grandmother in the home", school=d.of([("all", .6), ("none", .2), ("some", .2)]), cash="person")
        grown = [["a", "b"]] if kind == "married parents" else [[x] for x in both]
        if kind == "grandmother in the home": grown.append(["m"])
        h = dict(n=f"p{n}", kind=kind, part="part", year=2026, told=d.yes(.5), good_cause=True, people=people, returns=[[f, [q["id"] for q in rest] if i == 0 else []] for i, f in enumerate(grown)], entered=how)
        works = next((q for q in people if q["id"] in ("a", "b") and q.get("wages")), None); little = [k["id"] for k in kids if k["age"] < 13]
        if works and little and d.yes(.12): h["care"] = dict(amount=d.dollars(150, .6, 30, 380), by=works["id"], **{"for": little})
        e = entries(h, 1)
        for q, row in zip(people, e["people"]):
            row["pre_subsidy_childcare_expenses"] = round(12 * h["care"]["amount"] / len(little), 2) if h.get("care") and q["id"] in little else 0.0
            row["wa_tanf_attends_school_part_time"] = q["id"] == "g" and d.yes(.9)
        entered = next(r["wa_tanf_attends_school_part_time"] for q, r in zip(people, e["people"]) if q["id"] == "g")
        unit = {**e["spm_unit"], **({"is_tanf_enrolled": "after January", "wa_tanf_is_new_applicant": "January"} if h["told"] else {"is_tanf_enrolled": False, "wa_tanf_is_new_applicant": False})}
        out.append(dict(n=h["n"], kind=kind, group="part time, entered" if entered else "part time, not entered", rows=e["people"], wed=[w for w in e["marital_unit"] if len(w) > 1], unit=unit, true=true_home(h), care=h.get("care"), told=h["told"], how=how))
    return out
