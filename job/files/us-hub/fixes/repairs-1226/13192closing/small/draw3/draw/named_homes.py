"""The households of the description: [name, year, months, home, [main, now] expected or None, by law]."""
KEYS = dict(w="employment_income_before_lsr", biz="self_employment_income_before_lsr", ss="social_security_retirement", other="miscellaneous_income", sup="child_support_received", ssdi="social_security_disability")
def p(age, **k):
    d = dict(age=age, _k=k); return d
def build(year, people, pairs=(), taxes=None):
    ids = {n: i + 1 for i, n in enumerate(people)}; out = {}
    for n, q in people.items():
        k = q["_k"]; d = dict(age=q["age"], person_id=ids[n], is_tax_unit_dependent=k.get("dep", q["age"] < 18), is_related_to_head_or_spouse=k.get("rel", True))
        for a, b in KEYS.items():
            if k.get(a): d[b] = round(k[a] * 12, 2)
        for a, b in (("p1", "parent_1_id"), ("p2", "parent_2_id")):
            if k.get(a): d[b] = ids[k[a]] if k[a] != "away" else 900 + ids[n]
        if k.get("ssi"): d["is_disabled"] = True; d["ssi"] = {f"{year}-{m:02d}": 700 for m in range(1, 13)}
        if k.get("dis"): d["is_disabled"] = True
        if k.get("h"): d["weekly_hours_worked_before_lsr"] = k["h"] * 12 / 52
        if k.get("und"): d["immigration_status"] = "UNDOCUMENTED"
        if k.get("preg"): d["is_pregnant"] = True
        if k.get("school"): d["is_full_time_student"] = True; d["is_in_secondary_school"] = q["age"] == 18
        if k.get("born"): d["social_security_birth_month"] = k["born"]
        out[n] = d
    used = {x for c in pairs for x in c}
    return dict(people=out, couples=[list(c) for c in pairs] + [[n] for n in people if n not in used], taxes=taxes or [list(people)])
def homes():
    H = []
    def h(name, people, law, want=None, year="2026", months=None, pairs=(), taxes=None):
        months = months or [f"{year}-01"]
        H.append([name, year, months, build(year, people, pairs, taxes), None if want is None else [[float(x)] * len(months) if not isinstance(x, list) else [float(y) for y in x] for x in want], law])
    kid = lambda age, p1="mother", p2="away", **k: p(age, p1=p1, p2=p2, **k); M = "mother"
    h("undocumented parent paid 400 of support, child of 6", {M: p(30, und=1, sup=400), "c": kid(6)}, "0", (83, 0))
    h("the same with 200", {M: p(30, und=1, sup=200), "c": kid(6)}, "83", (143, 83))
    h("parent, only child on SSI paid 300 of support", {M: p(30), "c": kid(8, ssi=1, sup=300)}, "200", None)
    h("parent with 340 of wages, only child of 18 out of school", {M: p(40, w=340), "c": kid(18, dep=True)}, "0", (0, 0))
    h("undocumented aunt paid 300 of support, niece of 6", {"u": p(35, und=1, sup=300), "c": p(6, p1="away", p2="away")}, "23", (113, 23))
    h("parent on SSI with 126 of wages, child of 6", {M: p(30, ssi=1, w=126), "c": kid(6)}, "200", (236, 200))
    h("parent on SSI without wages, child of 6", {M: p(30, ssi=1), "c": kid(6)}, "200", (236, 200))
    h("parent on SSI with 290 of wages, child of 6", {M: p(30, ssi=1, w=290), "c": kid(6)}, "200", (156, 200))
    h("parent on SSI paid 300 of support, child of 6", {M: p(30, ssi=1, sup=300), "c": kid(6)}, "23", (96, 23))
    h("parent and only child both on SSI", {M: p(30, ssi=1), "c": kid(6, ssi=1)}, "0", (236, 0))
    h("grandmother of 68 with 400 of Social Security, child of 6, SSI worked out by the model", {"g": p(68, ss=400), "c": p(6)}, "200", (36, 200))
    h("parent with 175 of wages, only child on SSI", {M: p(30, w=175), "c": kid(8, ssi=1)}, "152", (225, 152))
    h("unmarried parents, one unable to work, no income, child of 6", {M: p(30, dis=1), "f": p(31, rel=False), "c": kid(6, M, "f")}, "260", (236, 260), taxes=[[M, "c"], ["f"]])
    h("the same, the other parent earns 690", {M: p(30, dis=1), "f": p(31, rel=False, w=690), "c": kid(6, M, "f")}, "0", (236, 0), taxes=[[M, "c"], ["f"]])
    h("parent with 114 of wages, grandmother of 62, child of 6", {M: p(32, w=114, p1="g"), "g": p(62), "c": kid(6)}, "236", (260, 236), taxes=[[M, "c"], ["g"]])
    h("parent, grandmother with 1200 of Social Security, child of 6", {M: p(32, p1="g"), "g": p(62, ss=1200), "c": kid(6)}, "236", (0, 236), taxes=[[M, "c"], ["g"]])
    h("mother of 20 with 500 of wages and her baby, her own mother claims both", {"g": p(45), M: p(20, w=500, p1="g", dep=True), "c": kid(0)}, "30", (102, 30))
    h("parent with 340 of wages, only child of 18 in high school", {M: p(40, w=340), "c": kid(18, dep=True, school=1)}, "0", (126, 0))
    h("parent without income, children of 18 and 10", {M: p(40), "o": kid(18, dep=True), "c": kid(10)}, "236", (260, 236))
    h("parent without income, college student of 20 with 400 of wages, child of 9", {M: p(42), "o": kid(20, dep=True, w=400, school=1), "c": kid(9)}, "236", (162, 236))
    h("pregnant woman of 25 alone", {M: p(25, preg=1)}, "0", (200, 0))
    h("pregnant wife and husband without a child", {M: p(25, preg=1), "f": p(27)}, "0", (236, 0), pairs=[(M, "f")])
    h("only child turns 18 in June, in high school, June and July", {M: p(40), "c": kid(18, dep=True, school=1, born=6)}, "236, 0", None, months=["2026-06", "2026-07"])
    h("mother, her daughter of 17 with a baby", {M: p(40), "d": kid(17), "b": kid(0, "d")}, "260", None)
    un = [[M, "a", "b"], ["f"]]
    pair = lambda mo, fa, a=8, b=6: {M: p(33, **mo), "f": p(35, rel=False, **fa), "a": kid(a, M, "f"), "b": kid(b, M, "f")}
    h("unmarried parents, father 754 for 99 hours, children of 8 and 6", pair({}, dict(w=754, h=99)), "22", (260, 22), taxes=un)
    h("the same for 100 hours", pair({}, dict(w=754, h=100)), "father first 0, mother first 22", (260, 260), taxes=un)
    h("the same for 100 hours, mother's business 300 for 113 hours", pair(dict(biz=300, h=113), dict(w=754, h=100)), "0", (222, 0), taxes=un)
    h("the same without any wages or hours", pair({}, {}), "284, without the work history 0", (260, 284), taxes=un)
    h("the same, no wages, father 104 hours", pair({}, dict(h=104)), "0 or 284", (260, 260), taxes=un)
    mixed = lambda mo, fa, **c: {M: p(33, **mo), "f": p(35, rel=False, **fa), "a": kid(8), "b": kid(3, M, "f", **c)}
    h("her child of 8, common child of 3, father 754 for 99 hours", mixed({}, dict(w=754, h=99)), "22", (260, 22), taxes=un)
    h("the same, father 1300 for 160 hours, her business 300 for 113 hours", mixed(dict(biz=300, h=113), dict(w=1300, h=160)), "150", (222, 150), taxes=un)
    h("the same, father 1300 for 160 hours, she has no pay", mixed({}, dict(w=1300, h=160)), "father first 236, mother first 0", (260, 260), taxes=un)
    for n, fa in (("800 for 90 hours", dict(w=800, h=90)), ("no income", {}), ("700 of other income", dict(other=700))):
        h(f"her citizen child of 8, common child of 3 without a status, partner {n}", mixed({}, fa, und=1), "236", (236, 236), taxes=un)
    h("the same, both children citizens, partner 800 for 90 hours", mixed({}, dict(w=800, h=90)), "0", (260, 0), taxes=un)
    h("the same, common child on SSI, partner 800 for 90 hours", mixed({}, dict(w=800, h=90), ssi=1), "0", None, taxes=un)
    grown = lambda fa, mo={}: {M: p(38, **mo), "f": p(40, **fa), "s": p(18, dep=True, w=900), "a": p(10), "b": p(8)}; hw = [(M, "f")]
    h("couple without ids, 754 for 104 hours, son of 18 earns 900, children of 10 and 8", grown(dict(w=754, h=104)), "father first 0, mother first 22", (0, 0), pairs=hw)
    h("the same, 99 hours", grown(dict(w=754, h=99)), "22", (0, 22), pairs=hw)
    h("the same, no hours entered", grown(dict(w=754)), "22, or 0 from 100 hours on", (0, 22), pairs=hw)
    h("the same, a business that leaves 300, no hours entered", grown(dict(biz=300)), "284, or 0 from 100 hours on", (0, 284), pairs=hw)
    h("couple with ids, father 754 for 104 hours, two children", {M: p(33), "f": p(35, w=754, h=104), "a": kid(8, M, "f"), "b": kid(6, M, "f")}, "father first 0, mother first 22", (22, 22), pairs=hw)
    # Support on an adult
    two = lambda mo, y=dict(ssi=1), **o: {M: p(35, **mo), "a": kid(8, **o), "b": kid(5, **y)}
    h("360 of support on a parent, child of 8, child of 5 on SSI", two(dict(sup=360)), "60, 168 in equal parts, 236", (132, 132))
    h("the same, entered on the child of 8", two({}, sup=360), "60", None)
    h("the same, 180 entered on each child", two({}, dict(ssi=1, sup=180), sup=180), "168", None)
    h("570 of support on a parent on SSI, child of 8, child of 5 on SSI", two(dict(ssi=1, sup=570)), "0, 32 in equal parts, 200", (0, 0))
    h("360 of support on a parent, children of 18 and 8", {M: p(40, sup=360), "o": kid(18, dep=True), "c": kid(8)}, "60 if it is for the child of 8", (132, 132))
    # Who is the parent
    h("mother without income, her child of 9, a man who earns 1351, ids name only the mother", {M: p(33), "f": p(35, rel=False, w=1351), "c": p(9, p1=M)}, "0 or 236", (236, 236), taxes=[[M, "c"], ["f"]])
    wh = lambda *i, **k: {M: p(32, ssi=1), "f": p(34, w=431), "c": p(6, **dict(zip(("p1", "p2"), i)))}
    h("wife on SSI, husband 431, child of 6 without ids", wh(), "71 for a father, 200 for a stepfather", (144, 71), pairs=hw)
    h("the same, both ids name them", wh(M, "f"), "71", (144, 71), pairs=hw)
    h("the same, the ids show a stepfather", wh(M, "away"), "200", (144, 144), pairs=hw)
    t1 = [[M, "c"], ["f"]]
    h("two unmarried adults, she is on SSI, he earns 431, child of 6 without ids", wh(), "71 if he is the father, 200 if not", (144, 144), taxes=t1)
    h("two unmarried adults, both ids name them", wh(M, "f"), "71", (144, 71), taxes=t1)
    h("two unmarried adults, the ids show another father", wh(M, "away"), "200", (144, 200), taxes=t1)
    # Two sets, no adult
    h("mother on SSI, her child of 7, daughter of 24 with a baby", {M: p(45, ssi=1), "c": kid(7), "d": p(24, p1=M, p2="away"), "b": kid(1, "d")}, "436 in two cases", (284, 284), taxes=[[M, "c"], ["d", "b"]])
    h("couple with a child each, she earns 390, his child is on SSI", {M: p(35, w=390), "f": p(37), "a": kid(8), "b": kid(6, "f", ssi=1)}, "296 in two cases", (241, 241), pairs=hw)
    h("brother of 17 on SSI who earns 450, child of 6, no adult", {"b": p(17, ssi=1, w=450), "c": p(6, p1="away", p2="away")}, "0", (60, 60))
    h("the same, he has no income", {"b": p(17, ssi=1), "c": p(6, p1="away", p2="away")}, "0", (236, 200))
    # Stepparents
    sf = lambda s, mo=dict(ssi=1), **more: {M: p(35, **mo), "f": p(37, w=s), **more}
    for wage, teen, want in ((431, 0, 144), (431, 700, 144), (300, 0, 200), (300, 700, 200)):
        h(f"mother on SSI, stepfather {wage}, student of 16 with {teen}", sf(wage, t=kid(16, school=1, w=teen)), "200", (144 if wage == 431 else 222, want), pairs=hw)
    h("mother 90, stepfather 700, child of 6, student of 16 on SSI with 700", sf(700, dict(w=90), c=kid(6), t=kid(16, school=1, w=700, ssi=1)), "113", (55, 55), pairs=hw)
    h("mother without income, stepfather without income, child of 6", sf(0, {}, c=kid(6)), "236", (260, 260), pairs=hw)
    h("mother without income, stepfather 300, child of 6", sf(300, {}, c=kid(6)), "236", (222, 222), pairs=hw)
    y = lambda q: [f"{q}-{m:02d}" for m in range(1, 13)]
    h("2021: mother on SSI, stepfather 180, child of 7, each month", sf(180, c=kid(7)), "110 to March, 200 from April: 2130 a year", (166, 166), year="2021", months=y(2021), pairs=hw)
    h("2024: mother on SSI, stepfather 216.67, child of 7, each month", sf(216.67, c=kid(7)), "200: 2400 a year", ([144] * 11 + [260], [144] * 11 + [260]), year="2024", months=y(2024), pairs=hw)
    # A young mother, a pregnant daughter
    yg = lambda wage: {M: p(38, biz=wage, h=104), "f": p(39, rel=False, biz=wage, h=104), "d": kid(17, M, "f"), "b": kid(1, "d")}; yt = [[M, "d", "b"], ["f"]]
    h("daughter of 17 with a baby, both of her parents 300 for 104 hours", yg(300), "236", (222, 222), taxes=yt)
    h("the same in 2018", yg(300), "99", (94, 94), year="2018", taxes=yt)
    pg = lambda c={}, mo={}, wage=337, age=20: {M: p(43, **mo), "d": p(age, p1=M, p2="away", preg=1, w=wage), "c": kid(6, **c)}; pt = [[M, "c"], ["d"]]
    h("mother, pregnant daughter of 20 with 337, child of 6 on SSI", pg(dict(ssi=1)), "200", (200, 200), taxes=pt)
    h("mother on SSI, pregnant daughter of 20 with 337, child of 6", pg({}, dict(ssi=1)), "200", (200, 200), taxes=pt)
    h("mother, pregnant daughter of 22 without income, child of 6", pg(wage=0, age=22), "236", (260, 260), taxes=pt)
    # What stays open
    for wage in (426, 534): h(f"mother of 17 on SSI with {wage}, alone with her baby", {M: p(17, ssi=1, w=wage, dep=False), "c": kid(1)}, "200 with good cause, else 0", (74 if wage == 426 else 0, 200))
    h("aunt with 450, niece of 11, nephew of 15 on SSI", {"u": p(35, w=450), "a": p(11, p1="away", p2="away"), "b": p(15, p1="away", p2="away", ssi=1)}, "60, or 200 if she stays out", (132, 60))
    h("undocumented aunt with 300 of wages and 200 of support, niece of 6", {"u": p(35, und=1, w=300, sup=200), "c": p(6, p1="away", p2="away")}, "83", (107, 47))
    h("two grandparents without income, child of 6", {"g": p(62), "k": p(63), "c": p(6, p1="away", p2="away")}, "236", (260, 260), pairs=[("g", "k")])
    h("undocumented mother with 515, partner without income, common children of 3 and 7, the older one without a status", {M: p(33, und=1, w=515), "f": p(35, rel=False), "a": kid(7, M, "f", und=1), "b": kid(3, M, "f")}, "see the draw", None, taxes=un)
    yf = lambda she={}: {"g": p(40), "d": p(17, p1="g", p2="away", **she), "f": p(19, rel=False, w=1300, h=160), "b": kid(1, "d", "f")}; ft = [["g", "d", "b"], ["f"]]
    h("grandmother, daughter of 17 with a baby, the baby's father 1300 for 160 hours", yf(), "0", (260, 260), taxes=ft)
    h("the same, and the daughter has 300 for 104 hours", yf(dict(w=300, h=104)), "0", (222, 150), taxes=ft)
    h("mother's business 534 for 104 hours, her niece of 10, common child of 3, his 1300 for 160 hours", {M: p(35, biz=534, h=104), "f": p(36, rel=False, w=1300, h=160), "n": p(10, p1="away", p2="away"), "c": kid(3, M, "f")}, "0, or 200 if she stays out", (82, 0), taxes=[[M, "n", "c"], ["f"]])
    h("couple without ids, one child of 10, a son of 18 earns 900, father 725 of wages and no hours entered, a second child of 8", {M: p(38), "f": p(40, w=725), "s": p(18, dep=True, w=900), "a": p(10), "b": p(8)}, "0 at 100 hours, 40 below", (0, 40), pairs=hw)
    h("brother of 14 on SSI with 160 of wages, child of 7, no adult, January 2023", {"b": p(14, ssi=1, w=160), "c": p(7, p1="away", p2="away")}, "0", (133, 200), year="2023")
    # The largest amounts of the kinds that the entries can't tell apart, by hand from the tables
    jd = ["2026-01", "2026-12"]
    h("parent without income, only child of 18 in high school, no birth month, January and December", {M: p(40), "c": kid(18, dep=True, school=1)}, "236 through the month of the 18th birthday, then 0", (236, 0), months=jd)
    h("the same, born in December", {M: p(40), "c": kid(18, dep=True, school=1, born=12)}, "236", (236, 236), months=jd)
    h("married couple without income, their only child of 18 in high school, no birth month", {M: p(40), "f": p(41), "c": kid(18, M, "f", dep=True, school=1)}, "260 through the month of the 18th birthday, then 0", (260, 0), months=jd, pairs=hw)
    h("unmarried parents without wages, she has 444 of other income, child of 6", {M: p(33, other=444), "f": p(35, rel=False), "c": kid(6, M, "f")}, "82, without the work history 0", (0, 82), taxes=t1)
    h("the same with 84 in 2023", {M: p(33, other=84), "f": p(35, rel=False), "c": kid(6, M, "f")}, "260, without the work history 0", (125, 260), year="2023", taxes=t1)
    h("wife on SSI, husband 534, child of 6 without ids", {M: p(32, ssi=1), "f": p(34, w=534), "c": p(6)}, "0 for a father, 140 for a stepfather", (82, 0), pairs=hw)
    h("aunt with 534, niece of 11, nephew of 15 on SSI", {"u": p(35, w=534), "a": p(11, p1="away", p2="away"), "b": p(15, p1="away", p2="away", ssi=1)}, "0, or 200 if she stays out", (82, 0))
    h("aunt with 533.60, niece of 11, nephews of 15 and 13 on SSI", {"u": p(35, w=533.6), "a": p(11, p1="away", p2="away"), "b": p(15, p1="away", p2="away", ssi=1), "d": p(13, p1="away", p2="away", ssi=1)}, "0, or 200 if she stays out", (155, 0))
    h("mother of 17 on SSI with 655, alone with twins", {M: p(17, ssi=1, w=655, dep=False), "c": kid(1), "d": kid(1)}, "236 with good cause, else 0", (0, 236))
    h("brother of 14 on SSI with 165 of wages, child of 7, no adult, January 2023", {"b": p(14, ssi=1, w=165), "c": p(7, p1="away", p2="away")}, "0", (130, 200), year="2023")
    h("brother of 14 on SSI with 165 of wages, child of 7 with 34.66 of support, no adult, January 2023", {"b": p(14, ssi=1, w=165), "c": p(7, p1="away", p2="away", sup=34.66)}, "0", (110, 200), year="2023")
    h("undocumented aunt with 214.66 of wages and 34.66 of support, niece of 6, January 2023", {"u": p(35, und=1, w=214.66, sup=34.66), "c": p(6, p1="away", p2="away")}, "200", (200, 99), year="2023")
    h("undocumented aunt with 395 of wages and 215 of support, niece of 6", {"u": p(35, und=1, w=395, sup=215), "c": p(6, p1="away", p2="away")}, "74", (74, 0))
    # Must not move
    h("must not move: mother with 500, children of 8 and 5", {M: p(33, w=500), "a": kid(8), "b": kid(5)}, "102", (102, 102))
    h("must not move: pregnant woman and a child of 4", {M: p(28, preg=1), "c": kid(4)}, "236", (236, 236))
    # The unit entered by hand for everybody, in cases that stay open.
    def unit(name, people, law, want, inside, **k):
        h(name, people, law, want, **k)
        for n, q in H[-1][3]["people"].items(): q["ms_tanf_is_assistance_unit_member"] = {m: n in inside for m in H[-1][2]}
    unit("unit entered: mother, pregnant daughter of 20 with 337, child of 6 on SSI", pg(dict(ssi=1)), "200", None, (M,), taxes=pt)
    unit("unit entered: mother on SSI, pregnant daughter of 20 with 337, child of 6", pg({}, dict(ssi=1)), "200", None, ("c",), taxes=pt)
    unit("unit entered: daughter of 17 with a baby, both of her parents 300 for 104 hours", yg(300), "236", None, ("d", "b"), taxes=yt)
    unit("unit entered: brother of 17 on SSI who earns 450, child of 6, no adult", {"b": p(17, ssi=1, w=450), "c": p(6, p1="away", p2="away")}, "0", None, ())
    unit("unit entered: mother on SSI, stepfather 300, student of 16 with 700", {M: p(35, ssi=1), "s": p(37, w=300), "c": kid(16, w=700, school=1)}, "200", None, ("c",), pairs=[(M, "s")])
    unit("unit entered: mother without income, stepfather without income, child of 6", {M: p(35), "s": p(37), "c": kid(6)}, "236", None, (M, "c"), pairs=[(M, "s")])
    h("mother, pregnant daughter of 20 with 490, child of 6, grandmother of 62", {M: p(43, p1="g"), "d": p(20, p1=M, p2="away", preg=1, w=490), "c": kid(6), "g": p(62)}, "236", (181, 181), taxes=[[M, "c"], ["d"], ["g"]])
    h("wife on SSI, husband 431, child of 6, he is a relative who isn't her husband, no ids", {M: p(32, ssi=1), "f": p(34, w=431), "c": p(6)}, "71 or 200", (144, 144), taxes=[[M, "c"], ["f"]])
    return H
if __name__ == "__main__": print(len(homes()), "homes, names unique:", len({h[0] for h in homes()}) == len(homes()))
