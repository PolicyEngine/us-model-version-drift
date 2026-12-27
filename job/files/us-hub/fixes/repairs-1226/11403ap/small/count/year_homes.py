"""Made-up homes for a whole year. A home holds what is true in each month ("months": twelve homes for law_nd.py) and what is entered ("rows").
Every group is one reason for which the model lets everybody stay in the grant. A home comes back once for each truth that fits its entries."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); os.environ.setdefault("COUNT_STATE", "nd")
from sweep_homes import Draw, entries
Y = os.environ.get("YEAR", "2026")
MONTHLY = ("ssi", "nd_tanf_excluded_child_support", "nd_tanf_is_full_time_student", "nd_tanf_expected_to_finish_school_before_19", "nd_tanf_work_child_care_expenses", "nd_ccap", "nd_tanf_minor_caretaker_may_live_apart", "is_tanf_enrolled", "tanf_gross_earned_income", "nd_tanf_child_support_received")


def people(d, sort, hers=.6, his=.9, plain=True, kids=None, common=.35):
    """sort: stepfather, partner, grown (her son of 19 to 23 with a return of his own), son (the same, her dependent), relatives."""
    a = dict(id="a", age=d.age(23, 45)); b = dict(id="b", age=d.age(23, 50)); count = kids or d.of([(1, .42), (2, .38), (3, .20)])
    if d.yes(hers): a["wages"] = d.dollars(900, .8, 50, 4000)
    if d.yes(his): b["wages"] = d.dollars(1300, .6, 100, 5000)
    small = [dict(id="c0", age=d.age(0, 12), parents=["a"])]
    for i in range(1, count):
        both = sort in ("stepfather", "partner") and d.yes(common); small.append(dict(id=f"c{i}", age=d.age(0, 5) if both else d.age(0, 17), parents=["a", "b"] if both else ["a"]))
    if sort == "stepfather": a["spouse"], b["spouse"] = "b", "a"
    if sort in ("grown", "son"): a["age"] = d.age(42, 55); b.update(id="g", age=d.age(19, 23), parents=["a"])
    if sort == "relatives":
        a["age"], b["age"] = d.age(48, 62), d.age(48, 62); a["spouse"], b["spouse"] = "b", "a"
        for k in small: k["parents"] = []; k["caretaker"] = "a"
    if not plain:
        if d.yes(.10): b["other"] = d.dollars(350, .6, 30, 1500)
        if d.yes(.08): a["pays"] = [dict(amount=d.dollars(250, .5, 40, 900), ordered=True, alimony=False)]
        if d.yes(.10) and sort != "partner": b["pays"] = [dict(amount=d.dollars(250, .5, 40, 900), ordered=True, alimony=False)]
        if d.yes(.10): b["premiums"] = d.dollars(160, .5, 20, 600)
    names = [k["id"] for k in small]; other = b["id"]
    returns = {"stepfather": [[["a", other], names]], "relatives": [[["a", other], names]], "son": [[["a"], [*names, other]]]}.get(sort, [[["a"], names], [[other], []]])
    return [a, b, *small], returns


def spell(d, first=1):
    """Months in which a fact holds: a start and a length."""
    start = d.age(first, 12); return set(range(start, min(12, start + d.of([(2, .4), (5, .3), (12, .3)])) + 1))


def build(n, group, ps, returns, ids="all", care=None, changes=None, alt=None, extra=None):
    """changes(home, month) turns the home into what is true in a month. alt: the names of the truths that fit the same entries."""
    how = dict(ids=ids, away=ids == "all", for_parent=False, exclusion=False, parent_flag=True, student=True); truths = {}
    for truth in alt or ["one"]:
        months = []
        for m in range(1, 13):
            h = dict(people=copy.deepcopy(ps), returns=returns, good_cause=True, entered=how, extra=dict(extra or {}))
            if changes: changes(h, m, truth)
            months.append(h)
        truths[truth] = months
    return dict(n=n, kind=group, truths=truths)


def rows_of(h, first_id):
    """What is entered: a year's value from January, and each month's own for what the model takes by month."""
    e = [entries(m, first_id) for m in next(iter(h["truths"].values()))]; out = []
    for i, row in enumerate(e[0]["people"]):
        r = {k: ({f"{Y}-{m:02d}": e[m - 1]["people"][i][k] for m in range(1, 13)} if k in MONTHLY else {Y: v}) for k, v in row.items()}
        if h.get("monthly"):
            r["tanf_gross_earned_income"] = {f"{Y}-{m:02d}": e[m - 1]["people"][i]["employment_income_before_lsr"] / 12 for m in range(1, 13)}
            r["nd_tanf_child_support_received"] = {f"{Y}-{m:02d}": e[m - 1]["people"][i]["child_support_received"] / 12 for m in range(1, 13)}
        r["is_disabled"] = {Y: any(x["people"][i]["is_disabled"] for x in e)}; out.append(r)
    unit = {k: {f"{Y}-{m:02d}": e[m - 1]["spm_unit"][k] for m in range(1, 13)} for k in e[0]["spm_unit"]}
    return dict(people=out, tax_unit=e[0]["tax_unit"], marital_unit=e[0]["marital_unit"], spm_unit=unit)


def at(h, i): return next(q for q in h["people"] if q["id"] == i)


def draws(size, seed=1395):
    d, out = Draw(seed), []
    add = lambda *a, monthly=False, **k: out.append({**build(*a, **k), "monthly": monthly})
    CARE = [("all year", .4), ("from April", .3), ("some months", .3)]; when = lambda w: set(range(1, 13)) if w == "all year" else set(range(4, 13)) if w == "from April" else spell(d)
    for who, share in (("both", 2), ("he", 1), ("she", .5)):  # 1. costs of child care in a stepfamily with every id
        for i in range(int(size * share)):
            ps, ret = people(d, "stepfather", hers=who != "he", his=1 if who != "she" else 0, plain=d.yes(.5)); w = d.of(CARE); months = when(w); amount = d.dollars(330, .7, 30, 900)
            if d.yes(.3): amount += d.age(1, 99) / 100
            def change(h, m, truth, months=months, amount=amount):
                if m in months: h["care"] = dict(amount=amount, by=truth)
            add(f"care-{who}-{i}", f"care, {who} earn{'' if who == 'both' else 's'}, {w}", ps, ret, changes=change, alt=[x for x in ("a", "b") if at(dict(people=ps), x).get("wages")])
    for sort in ("stepfather", "partner", "grown", "relatives"):  # 2. support for the child all year, not entered who paid it out
        for i in range(size // 2):
            ps, ret = people(d, sort, plain=d.yes(.5)); each = d.yes(.5); amounts = {k["id"]: d.dollars(230, .6, 30, 800) for k in ps[2:] if each or k["id"] == "c0"}
            amounts = {k: v for k, v in amounts.items() if at(dict(people=ps), k).get("parents") != ["a", "b"]}
            def change(h, m, truth, amounts=amounts):
                for k, v in amounts.items(): at(h, k)["gets"] = [{"amount": v, "for": k, "state": truth == "agency"}]
            add(f"support-{sort}-{i}", f"support all year, {sort}", ps, ret, changes=change, alt=["direct", "agency"], extra={k["id"]: dict(parent_1_id=700_000_001, parent_2_id=700_000_002) for k in ps[2:]} if sort == "relatives" else None)
    for sort in ("stepfather", "partner"):  # 3. the same, only from some month on, or until some month
        for i in range(size // 2):
            ps, ret = people(d, sort, plain=d.yes(.5)); v = d.dollars(230, .6, 30, 800); months = spell(d)
            def change(h, m, truth, v=v, months=months):
                if m in months: at(h, "c0")["gets"] = [{"amount": v, "for": "c0", "state": truth == "agency"}]
            add(f"some-{sort}-{i}", f"support in some months, {sort}", ps, ret, changes=change, alt=["direct", "agency"], monthly=True)
    for i in range(size // 2):  # 4. one id: with costs of care in some months nobody can tell a stepfather from a father
        ps, ret = people(d, "stepfather", plain=True, common=0); months = spell(d, 4); amount = d.dollars(330, .7, 30, 900); payer = next((x for x in ("b", "a") if at(dict(people=ps), x).get("wages")), None)
        if not payer: continue
        def change(h, m, truth, months=months, amount=amount):
            if m in months: h["care"] = dict(amount=amount, by=truth)
        add(f"oneid-{i}", "one id, care in some months, stepfather", ps, ret, ids="one", changes=change, alt=[x for x in ("a", "b") if at(dict(people=ps), x).get("wages")])
    for sort in ("stepfather", "partner"):
        for i in range(size // 2):  # 5. the mother gets SSI from some month on; and support for the child, entered for her, in some months
            ps, ret = people(d, sort, plain=True); months = set(range(d.age(2, 12), 13)); ps[0]["incapacitated"] = True
            def change(h, m, truth, months=months):
                if m in months: at(h, "a").pop("wages", None); at(h, "a")["ssi"] = True
            add(f"ssi-{sort}-{i}", f"the mother gets SSI from some month on, {sort}", ps, ret, changes=change, monthly=True)
        for i in range(size // 2):
            ps, ret = people(d, sort, plain=True); months = spell(d); v = d.dollars(230, .6, 30, 800); ps[0].pop("wages", None); ps[0]["ssi"] = True
            def change(h, m, truth, months=months, v=v):
                if m in months: at(h, "c0")["gets"] = [{"amount": v, "for": "c0", "state": False}]; h["entered"] = {**h["entered"], "for_parent": True}
            add(f"ssisup-{sort}-{i}", f"mother on SSI, support entered for her in some months, {sort}", ps, ret, changes=change, monthly=True)
    for sort in ("stepfather", "partner"):  # 6. her son of 19 to 23, her dependent, earns in some months
        for i in range(size // 2):
            ps, ret = people(d, sort, plain=True); g = dict(id="g", age=d.age(19, 23), parents=["a"]); ps[0]["age"] = d.age(42, 55); w = d.dollars(700, .6, 80, 3000); months = spell(d); ret[0][1].append("g")
            def change(h, m, truth, months=months, w=w):
                if m in months: at(h, "g")["wages"] = w
            add(f"son-{sort}-{i}", f"her grown dependent earns in some months, {sort}", [*ps, g], ret, changes=change, monthly=True)
    for i in range(size // 2):  # 7. a stepfamily that gets TANF from some month on
        ps, ret = people(d, "stepfather", plain=True); start = d.age(2, 12)
        def change(h, m, truth, start=start):
            if m >= start: h["enrolled"] = True; h["six_months"] = truth == "married in the month before" and m < start + 5
        add(f"tanf-{i}", "stepfamily on TANF from some month on", ps, ret, changes=change, alt=["married long ago", "married in the month before"])
    for i in range(size // 2):  # 8. a girl under 18 with her baby and a return of her own beside her mother; the mother has a partner
        ps, ret = people(d, "partner", plain=True, kids=1); ps[0]["age"] = d.age(35, 50); m17 = dict(id="m", age=d.age(15, 17), parents=["a"]); y = dict(id="y", age=0, parents=["m"]); own = d.yes(.5)
        if d.yes(.5): m17["wages"] = d.dollars(500, .5, 80, 1500)
        add(f"girl-{i}", "a mother under 18 with a return of her own beside her mother" if own else "a mother under 18, her mother's dependent", [*ps, m17, y], [*ret, [["m"], ["y"]]] if own else [[ret[0][0], [*ret[0][1], "m", "y"]], ret[1]])
    for start in (0, 1):  # 9. costs of care all year, and one of the two earns only in some months: who pays is open only while both earn
        for i in range(size // 2):
            ps, ret = people(d, "stepfather", hers=1, his=1, plain=True); months = spell(d, 2); amount = d.dollars(330, .7, 30, 900); who = "ab"[start]
            def change(h, m, truth, months=months, amount=amount, who=who):
                if m not in months: at(h, who).pop("wages", None)
                h["care"] = dict(amount=amount, by=truth if m in months else "ba"[start])
            add(f"works-{start}-{i}", f"care all year, {'she' if who == 'a' else 'he'} earns in some months", ps, ret, changes=change, alt=["a", "b"], monthly=True)
    for i in range(size):  # 10. one parent who pays support and gets some for the child, all year. This isn't about leaving people out.
        a = dict(id="a", age=d.age(23, 45), pays=[dict(amount=d.dollars(250, .5, 40, 900), ordered=True, alimony=False)]); v = d.dollars(230, .6, 30, 800); kids = [dict(id=f"c{j}", age=d.age(1, 12), parents=["a"]) for j in range(d.of([(1, .5), (2, .5)]))]
        if d.yes(.75): a["wages"] = d.dollars(900, .8, 50, 4000)
        def change(h, m, truth, v=v): at(h, "c0")["gets"] = [{"amount": v, "for": "c0", "state": truth == "agency"}]
        add(f"pays-{i}", "one parent pays and gets support all year", [a, *kids], [[["a"], [k["id"] for k in kids]]], changes=change, alt=["direct", "agency"])
    return out
