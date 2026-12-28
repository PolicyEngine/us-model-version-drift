"""True families, each entered in every reasonable way. No model code here: only entries and the amounts by law."""
import itertools

AMONG = {"a": "married parents", "b": "unmarried parents", "c": "grandmother, daughter, daughter's child", "d": "two sisters, one with a child",
         "d2": "two single sisters, a child each", "e": "parent and unrelated roommate", "f": "parent and stepparent (married)",
         "h": "grandmother raising a grandchild, her grown son", "g": "grandmother raising a grandchild", "k": "adult and unrelated child",
         "p": "one parent and child", "a2": "married parents of two", "b2": "unmarried parents of two"}
MARRIED, COMMON, SPLIT, ALONE = {"a", "f", "a2"}, {"a", "b", "a2", "b2"}, {"d2", "a2", "b2"}, ("g", "k", "p")
Y = "2026"


def ways(f, spm=True, order=True, ages=True):
    """Every way of entering family f, as dicts."""
    two = f not in ALONE
    rets = {"a": ["one", "two", "twoB"], "b": ["one", "dep", "two", "twoB"], "c": ["one", "dep", "two", "twoB"], "f": ["one", "two"],
            "g": ["one", "two"], "k": ["one", "two"], "p": ["one", "two"], "a2": ["one", "two"]}.get(f, ["one", "dep", "two"])
    ids = {"c": ["none", "one", "both", "all"], "d": ["none", "one", "both", "all"], "h": ["none", "one", "both", "all"], "f": ["none", "one", "both", "step"]}.get(f, ["none", "one", "both"])
    cnts = ["none", "A", "B", "both"] if two else ["none", "A"]
    for ret, i, cnt, mu, role, sp, od, bo, gf in itertools.product(
            rets, ids, cnts, ["omit", "given"], ["none", "kids", "full"], ["tog", "apart"] if spm and f in ("c", "d", "d2", "e", "h") else ["tog"],
            [0, 1] if order and two else [0], ([0, 1, 2, 3] if f in ("a", "b", "e", "f") else [0, 1]) if ages and f in ("a", "b", "d", "d2", "e", "f") else [0], [0, 1] if f in ("g", "h") else [0]):
        if ret == "dep" and role == "none":
            continue
        if role == "full" and ret == "one" and f not in MARRIED and two:
            continue  # neither spouse nor dependent: no true role to enter
        w = dict(ret=ret, ids=i, cnt=cnt, mu=mu, role=role, spm=sp, ord=od, bo=bo, gf=gf, fill=0)
        yield w
        if role == "kids" and od == 0 and bo == 0 and mu == "given":
            yield {**w, "fill": 1}


def home(f, w, number, ages, extra, state, kids=("C",)):
    """ages: {A, B, C...}; extra: {person: {variable: value}} for the facts of the program."""
    two = "B" in ages
    names = [p for p in (("B", "A") if w["ord"] else ("A", "B")) if p in ages] + [p for p in ages if p not in "AB"]
    p = {n: {"age": ages[n]} for n in names}
    for n, d in extra.items():
        if n in p:
            p[n].update(d)
    mine = {k: ("B" if f in SPLIT and k == "C2" else "A") for k in kids}
    base = 10 * number + 10
    pid = {n: base + 1 + i for i, n in enumerate(["A", "B", "C", "C2", "C3", "C4"][:6])}
    gone, gone2 = base + 8, base + 9
    if w["ids"] != "none":
        for n in names:
            p[n]["person_id"] = pid[n]
        for k in kids:
            real = mine[k] if f not in ("h", "g", "k") else None
            p[k]["parent_1_id"] = pid[real] if real else gone
            if w["ids"] in ("both", "all"):
                p[k]["parent_2_id"] = pid["B"] if f in COMMON else (gone if real else gone2)
                if f == "d2" and k == "C2":
                    p[k]["parent_2_id"] = gone2
            if w["ids"] == "step":
                p[k]["parent_2_id"] = pid["B"]
        if w["ids"] == "all":
            if f == "c":
                p["A"]["parent_1_id"] = pid["B"]
            if f == "h":
                p["B"]["parent_1_id"] = pid["A"]
            if f == "d":
                p["A"]["parent_1_id"] = p["B"]["parent_1_id"] = gone2
    n_kids = len(kids)
    own = {"A": {"h": 1, "g": 0, "k": 0, "d2": 1}.get(f, n_kids), "B": {"a": n_kids, "b": n_kids, "a2": 2, "b2": 2, "c": 1, "d2": 1}.get(f, 0)}
    for n in ("A", "B"):
        if n in p and w["cnt"] in (n, "both"):
            p[n]["own_children_in_household"] = own[n]
    if w["gf"]:
        p["A"]["is_grandparent_raising_grandchild"] = True
    ks = list(kids)
    of = lambda who: [k for k in ks if mine[k] == who]
    if not two:
        tax = [["A"] + ks] if w["ret"] == "one" else [["A"], ks]
    elif w["ret"] in ("one", "dep"):
        tax = [[n for n in names]]
    elif w["ret"] == "two":
        tax = [["A"] + of("A"), ["B"] + of("B")]
    else:
        tax = [["A"], ["B"] + ks]
    heads = ["A"] if not two else (["B"] if f == "c" and w["ret"] in ("one", "dep") else ["A"]) if w["ret"] in ("one", "dep") else ["A", "B"]
    lower = {"c": "A"}.get(f, "B")  # who is the other's dependent on a "dep" return
    dependents = ks + ([lower] if w["ret"] == "dep" else [])
    if w["role"] in ("kids", "full"):
        for n in names:
            p[n]["is_tax_unit_dependent"] = n in dependents
    if w["role"] == "full":
        for n in names:
            p[n]["is_tax_unit_head"] = n in heads and n not in dependents
            p[n]["is_tax_unit_spouse"] = w["ret"] == "one" and f in MARRIED and n == "B"
    marital = None
    if w["mu"] == "given":
        marital = ([["A", "B"]] if f in MARRIED else [[n] for n in names if n in "AB"]) + [[k] for k in ks]
    spm = [names] if w["spm"] == "tog" or not two else [["A"] + of("A"), ["B"] + of("B")]
    return dict(people=p, tax=tax, marital=marital, spm=spm, spmv={}, state=state, fill=w["fill"])


CLEAR = dict(ret="one", ids="both", cnt="both", mu="given", role="kids", spm="tog", ord=0, bo=0, gf=0, fill=0)


def clear(f, **more):
    w = dict(CLEAR, ret="one" if f in MARRIED or f in ALONE else "two")
    if f in ALONE:
        w["cnt"] = "A"
    return {**w, **more}


def grown(f, bo, child=4):
    young, old_one = (25, 55) if child < 8 else (30, 58) if child < 16 else (34, 60)
    if bo in (2, 3):  # two people as far apart in age as a mother and her daughter: the same entries can fit both homes
        return {"A": young, "B": old_one, "C": child} if bo == 2 else {"A": old_one, "B": young, "C": child}
    if f in ("c", "h"):
        return {"A": young, "B": old_one, "C": child} if f == "c" else {"A": old_one, "B": young, "C": child}
    old = {"c": (25, 55), "h": (55, 30), "g": (55, None), "k": (37, None), "p": (37, None)}.get(f, (33, 35 if bo else 31))
    if child >= 16:
        old = {"c": (34, 60), "h": (60, 35), "g": (60, None), "k": (37, None), "p": (37, None)}.get(f, (40, 42 if bo else 38))
    out = {"A": old[0]}
    if old[1]:
        out["B"] = old[1]
    out["C"] = child
    return out


# ---------------------------------------------------------------- unemployment, Connecticut and Maine
def ui():
    facts = {"U1 A 10 weeks, B 26": (10, 26, None), "U2 A 26 weeks, B 10": (26, 10, None), "U3 10 weeks each, from January 4 and July 5": (10, 10, (4, 186)),
             "U4 as U1, A pregnant": (10, 26, None), "U5 only A claims, 20 weeks": (20, 0, None), "U6 only B claims, 20 weeks; A never worked": (0, 20, None), "U7 as U1, three children": (10, 26, None)}
    for state in ("CT", "ME"):
        for fact, (wa, wb, days) in facts.items():
            if state == "ME" and fact.startswith("U4"):
                continue
            for f in ("a", "b", "c", "d", "e", "f", "h"):
                paid = (lambda x: min(x, 26)) if state == "CT" else (lambda x: max(x - 1, 0))
                three = fact.startswith("U7")
                if three and f not in ("a", "b", "c", "d", "e"):
                    continue
                rate, each = (500, 15) if state == "CT" else (400, 25)
                a, b = paid(wa), paid(wb)
                union = a + b if days else max(a, b)
                weeks = union if f in ("a", "b", "f") else a if f != "h" or state == "CT" else 0
                spouse = 0
                if state == "CT" and f in MARRIED:
                    spouse = (union - a if fact.startswith("U4") else 0) + (b if fact.startswith("U6") else 0)
                law = [rate * (a + b) + each * (weeks * (3 if three else 1) + spouse)]
                q = {"CT": dict(ct_ui_high_quarter_wages=13000, ct_ui_second_high_quarter_wages=13000, ct_ui_base_period_wages=30000),
                     "ME": dict(me_ui_high_quarter_wages=8800, me_ui_second_high_quarter_wages=8800, me_ui_base_period_wages=35200)}[state]
                worker = lambda w: {**({k: x if w or not fact.startswith("U6") else 0 for k, x in q.items()}), "weeks_unemployed": w,
                                    "employment_income": 26000 if w or not fact.startswith("U6") else 0}
                extra = {"A": worker(wa), "B": worker(wb)}
                if days:
                    extra["A"]["unemployment_insurance_benefit_year_start_day"], extra["B"]["unemployment_insurance_benefit_year_start_day"] = days
                if fact.startswith("U4"):
                    extra["A"]["is_pregnant"], extra["B"]["is_pregnant"] = True, False
                kids = ("C", "C2", "C3") if three else ("C",)
                for w in ways(f, spm=False, order=False):
                    ages = {**grown(f, w["bo"]), **({"C2": 6, "C3": 2} if three else {})}
                    yield (f, f"{state} {fact}", ""), w, (lambda n, w=w, f=f, extra=extra, state=state, ages=ages, kids=kids: home(f, w, n, ages, extra, state, kids=kids)), law, None


# ---------------------------------------------------------------- North Carolina Work First, railroad benefits
def nc():
    facts = {"C1 B has $2,400 of railroad benefits": ({}, {"railroad_benefits": 2400}), "C2 A has $2,400 of railroad benefits": ({"railroad_benefits": 2400}, {}),
             "C3 A earns $6,000, B has $3,000 of railroad benefits": ({"employment_income": 6000}, {"railroad_benefits": 3000}),
             "C4 A has $18,000 of railroad benefits": ({"railroad_benefits": 18000}, {}), "C5 B has $18,000 of railroad benefits": ({}, {"railroad_benefits": 18000})}
    for fact, (ea, eb) in facts.items():
        for f in ("a", "b", "c", "d", "e", "f", "h", "g"):
            if f == "g" and fact[:2] not in ("C2", "C4"):
                continue
            extra = {"A": ea, "B": eb}
            counted = {"a": "AB", "b": "AB", "f": "AB", "h": "", "g": ""}.get(f, "A")
            size = {"a": 3, "b": 3, "f": 3}.get(f, 2)  # WF-114 page 2: a caretaker who is no parent can be in the unit; the income stays out

            def law(n, spm, strict, f=f, extra=extra, counted=counted, size=size):
                h = home(f, clear(f, spm=spm), n, grown(f, 0), extra, "NC")
                for who, d in h["people"].items():
                    d["nc_tanf_countable_railroad_benefits"] = d.get("railroad_benefits", 0) if who in counted else 0
                if strict:
                    h["spmv"] = {"nc_tanf_household_size": size}
                return h
            for w in ways(f, order=False):
                yield ((f, fact, ""), w, (lambda n, w=w, f=f, extra=extra: home(f, w, n, grown(f, w["bo"]), extra, "NC")),
                       [("point", f, fact, w["spm"])], [("strict", f, fact, "tog")])
            for sp in ("tog", "apart") if f in ("c", "d", "e", "h") else ("tog",):
                yield ("LAW", ("point", f, fact, sp)), None, (lambda n, sp=sp, law=law: law(n, sp, False)), None, None
            yield ("LAW", ("strict", f, fact, "tog")), None, (lambda n, law=law: law(n, "tog", True)), None, None


# ---------------------------------------------------------------- New Jersey WFNJ, by hand (N.J.A.C. 10:90; two people $425, three $559 a month)
def nj():
    ssi = {"receives_ssi": True}
    facts = {
        "N1 B on SSI with $300 of Social Security a month": dict(A={}, B={**ssi, "social_security_disability": 3600}),
        "N2 A has $300 of unemployment pay and pays $130 of support; B on SSI": dict(A={"unemployment_compensation": 3600, "child_support_expense": 1560}, B=ssi),
        "N3 pupil of 16 earns $800 in 10 hours a week; B on SSI": dict(A={}, B=ssi, C={"employment_income_before_lsr": 9600, "weekly_hours_worked_before_lsr": 10, "is_in_secondary_school": True}),
        "N4 A has $400 of profit, 30 hours entered; B on SSI": dict(A={"self_employment_income_before_lsr": 4800, "weekly_hours_worked_before_lsr": 30}, B=ssi),
        "N5 B is a veteran; A and C have had green cards for a year": dict(A={"immigration_status": "LEGAL_PERMANENT_RESIDENT", "years_since_us_entry": 1},
                                                                          B={"is_veteran": True}, C={"immigration_status": "LEGAL_PERMANENT_RESIDENT", "years_since_us_entry": 1})}
    pays = {"weekly_hours_worked_before_lsr": 40, "child_support_expense": 1200}
    facts["N6 A earns $900 a month and pays $100 of support; B has no work and no SSI"] = dict(A={"employment_income_before_lsr": 10800, **pays}, B={})
    facts["N7 A earns $800 a month and pays $100 of support; B earns $100 a month"] = dict(A={"employment_income_before_lsr": 9600, **pays}, B={"employment_income_before_lsr": 1200, "weekly_hours_worked_before_lsr": 4})
    amounts = {"N1": {"a": 1500, "b": 1500, "f": 1500}, "N2": {}, "N3": {}, "N4": {}, "N5": {"a": 6708, "f": 6708, "b": 5100, "c": 0, "d": 0, "e": 0, "h": 0, "g": 0}}
    usual = {"N1": 5100, "N2": 3060, "N3": 5100, "N4": 2900, "N5": 0}
    for fact, extra in facts.items():
        key = fact[:2]
        for f in ("a", "b", "c", "d", "e", "f", "h", "g", "k", "p"):
            if f in ALONE and key in ("N1", "N5", "N6", "N7"):
                continue
            if key in ("N6", "N7"):  # by law: the parents with the child, and anybody else apart
                if f != "h":
                    yield ("LAW", ("law", f, fact)), None, (lambda n, f=f, extra=extra: home(f, clear(f, spm="tog" if f in MARRIED | COMMON else "apart"), n, grown(f, 0), extra, "NJ")), None, None
                law = [("law", "d" if f == "h" else f, fact)]
            else:
                law = [0 if f == "k" else amounts[key].get(f, usual[key])]
            for w in ways(f, order=False):
                yield (f, fact, ""), w, (lambda n, w=w, f=f, extra=extra, key=key: home(f, w, n, grown(f, w["bo"], 16 if key == "N3" else 4), extra, "NJ")), law, None


# ---------------------------------------------------------------- New York HEAP
def heap():
    child = {"is_disabled": True, "meets_ssi_disability_criteria": True, "receives_ssi": True, "ssi": 8000}
    for wages in (30000, 50000):
        for f in ("a", "b", "c", "d", "e", "f", "h", "g"):
            for arr in ("not entered", "entered") if f in ("a", "b", "c", "d", "e", "f") else ("not entered",):
                e = dict(child, **({"ssi_federal_living_arrangement": "CHILD_IN_PARENTAL_HOUSEHOLD"} if arr == "entered" else {}))
                fact = f"H A earns ${wages:,}, C of 10 on SSI"

                def make(n, w, law=False, f=f, wages=wages, e=e):
                    h = home(f, w, n, grown(f, w["bo"], 10), {"A": {"employment_income": wages}, "B": {}, "C": e}, "NY")
                    h["spmv"] = dict(heating_type="NATURAL_GAS", gas_expense=1500, tanf=0, snap=0)
                    if law:
                        for d in h["people"].values():
                            d["ny_heap_is_excluded_person"] = False
                    return h
                for w in ways(f, spm=False, order=False, ages=False):
                    yield (f, fact, ""), {**w, "arr": arr}, (lambda n, w=w, make=make: make(n, w)), [("law", f, fact)], None
                if arr == "not entered":
                    yield ("LAW", ("law", f, fact)), None, (lambda n, f=f, make=make: make(n, clear(f), True)), None, None
        # A foster child of 8 on SSI beside the parent's own child of 10: 18 NYCRR 393.4(b) leaves the foster child out.
    for wages in (30000, 50000, 70000):
        for when in ("year", "January", "March to December", "November and December", "not entered", "own child", "nephew"):
            for arr in ("not entered", "entered") if when == "own child" else ("not entered",):
                foster = when not in ("own child", "nephew")
                mine = when == "own child"
                fact = f"H A earns ${wages:,}, {'foster' if foster else 'own' if mine else 'related'} child of 8 on SSI and own child of 10"

                def make(n, w, law=False, wages=wages, when=when, arr=arr, foster=foster, mine=mine):
                    own = {"employment_income": wages}
                    h = home("a", w, n, {"A": 40, "B": 42, "C": 10, "C2": 8}, {"A": own, "C2": dict(child, **({"ssi_federal_living_arrangement": "CHILD_IN_PARENTAL_HOUSEHOLD"} if arr == "entered" else {}))}, "NY", kids=("C", "C2"))
                    x = h["people"]["C2"]
                    if not mine:
                        x.pop("parent_1_id", None); x.pop("parent_2_id", None)
                    for who in "" if mine else "AB":
                        if "own_children_in_household" in h["people"][who]:
                            h["people"][who]["own_children_in_household"] = 1
                    if when == "year" or law and foster:
                        x["is_in_foster_care"] = True
                    elif when in ("January", "March to December", "November and December"):
                        x["is_in_foster_care"] = {f"{Y}-{m:02}": True for m in ([1] if when == "January" else range(3, 13) if when[0] == "M" else (11, 12))}
                    h["spmv"] = dict(heating_type="NATURAL_GAS", gas_expense=1500, tanf=0, snap=0)
                    if law:
                        for who, d in h["people"].items():
                            d["ny_heap_is_excluded_person"] = foster and who == "C2"
                    return h
                for w in ways("a", spm=False, order=False, ages=False):
                    if w["ret"] == "twoB":
                        continue
                    yield ("foster", fact, when), {**w, "arr": arr}, (lambda n, w=w, make=make: make(n, w)), [("law", "foster", fact)], None
                if when in ("year", "own child", "nephew") and arr == "not entered":
                    yield ("LAW", ("law", "foster", fact)), None, (lambda n, make=make: make(n, clear("a"), True)), None, None


# ---------------------------------------------------------------- Arizona child care
def az():
    kinds = {  # name: (adults {name: (age, wages)}, children {name: (age, whose)}, foster child or None, families)
        "married parents, 2 children": ({"A": (33, 20000), "B": (35, 20000)}, {f"K{i}": (2 + 2 * i, "A") for i in range(2)}, None, [["A", "B"]]),
        "married parents, 7 children": ({"A": (38, 30000), "B": (39, 20000)}, {f"K{i}": (1 + i, "A") for i in range(7)}, None, [["A", "B"]]),
        "unmarried parents, 2 children": ({"A": (33, 20000), "B": (35, 20000)}, {f"K{i}": (2 + 2 * i, "A") for i in range(2)}, None, [["A", "B"]]),
        "two sisters, 4 and 4 children": ({"A": (33, 24000), "B": (35, 24000)}, {**{f"K{i}": (1 + 2 * i, "A") for i in range(4)}, **{f"L{i}": (2 + 2 * i, "B") for i in range(4)}}, None, [["A"], ["B"]]),
        "two sisters, 4 and 3 children": ({"A": (33, 24000), "B": (35, 24000)}, {**{f"K{i}": (1 + 2 * i, "A") for i in range(4)}, **{f"L{i}": (2 + 2 * i, "B") for i in range(3)}}, None, [["A"], ["B"]]),
        "two sisters, 3 and 3 children": ({"A": (33, 24000), "B": (35, 24000)}, {**{f"K{i}": (1 + 2 * i, "A") for i in range(3)}, **{f"L{i}": (2 + 2 * i, "B") for i in range(3)}}, None, [["A"], ["B"]]),
        "grandmother with 2 children, her daughter of 25 with 5": ({"A": (25, 24000), "B": (50, 24000)}, {**{f"K{i}": (i + 1, "A") for i in range(5)}, "L0": (9, "B"), "L1": (11, "B")}, None, [["A"], ["B"]]),
        "unmarried parents, 7 children": ({"A": (33, 24000), "B": (35, 24000)}, {**{f"K{i}": (1 + 2 * i, "A") for i in range(4)}, **{f"L{i}": (2 + 2 * i, "B") for i in range(3)}}, None, [["A", "B"]]),
        "unmarried parents, 8 children": ({"A": (33, 24000), "B": (35, 24000)}, {**{f"K{i}": (1 + 2 * i, "A") for i in range(4)}, **{f"L{i}": (2 + 2 * i, "B") for i in range(4)}}, None, [["A", "B"]]),
        "married parents, 8 children": ({"A": (33, 24000), "B": (35, 24000)}, {**{f"K{i}": (1 + 2 * i, "A") for i in range(4)}, **{f"L{i}": (2 + 2 * i, "B") for i in range(4)}}, None, [["A", "B"]]),
        "one parent, 7 children, one of them in foster care": ({"A": (38, 24000)}, {f"K{i}": (1 + i, "A") for i in range(7)}, "K2", [["A"]]),
        "one parent, 2 children, one of them in foster care": ({"A": (38, 24000)}, {f"K{i}": (3 + i, "A") for i in range(2)}, "K1", [["A"]]),
        "parent with 2 children and an unrelated roommate": ({"A": (33, 24000), "B": (35, 24000)}, {f"K{i}": (3 + i, "A") for i in range(2)}, None, [["A"], ["B"]]),
    }
    for name, (adults, kids, foster, families) in kinds.items():
        married = name.startswith("married")
        two = len(adults) == 2

        def make(n, w, law=False, adults=adults, kids=kids, foster=foster, families=families, married=married, name=name):
            p, year = {}, 12000
            for a, (age, pay) in adults.items():
                p[a] = {"age": age, "employment_income": pay, "weekly_hours_worked_before_lsr": 40}
            for k, (age, whose) in kids.items():
                p[k] = {"age": age, "childcare_attending_days_per_month": 20, "az_ccap_provider_type": "CENTER"}
                if w["bill"] in ("each child", "home and each child"):
                    p[k]["pre_subsidy_childcare_expenses"] = year
            total = year * len(kids)
            if w["bill"] == "home, and all of it on the parent":
                p["A"]["pre_subsidy_childcare_expenses"] = total
            if w["bill"] == "home, and all of it on one child":
                p[next(iter(kids))]["pre_subsidy_childcare_expenses"] = total
            if foster and (w["foster"] == "year" or law):
                p[foster]["is_in_foster_care"] = True
            base = 100 * n + 100
            pid = {x: base + 1 + i for i, x in enumerate(p)}
            if w["ids"] == "both":
                for x in p:
                    p[x]["person_id"] = pid[x]
                for k, (age, whose) in kids.items():
                    if k != foster:
                        p[k]["parent_1_id"] = pid[whose]
                        p[k]["parent_2_id"] = pid["B"] if "arents" in name else base + 90
            if w["cnt"] == "both":
                for a in adults:
                    p[a]["own_children_in_household"] = sum(who == a or "arents" in name for k, (_, who) in kids.items() if k != foster) + (name.startswith("grandmother") and a == "B")
            of = lambda a: [k for k, (_, who) in kids.items() if who == a]
            tax = [list(adults) + list(kids)] if w["ret"] == "one" else [[a] + of(a) for a in adults]
            if w["role"] == "kids":
                for x in p:
                    p[x]["is_tax_unit_dependent"] = x in kids
            marital = None
            if w["mu"] == "given":
                marital = ([["A", "B"]] if married else [[a] for a in adults]) + [[k] for k in kids]
            spm = [list(p)] if not law else [fam + [k for a in fam for k in of(a)] for fam in families]
            h = dict(people=p, tax=tax, marital=marital, spm=spm, spmv={}, state="AZ", fill=w["fill"])
            if w["bill"] != "each child":
                h["spmv"] = {"spm_unit_pre_subsidy_childcare_expenses": [year * sum(x in kids for x in unit) for unit in spm]}
            return h
        for ret, ids, cnt, mu, role, bill, fo in itertools.product(["one", "two"] if two and (not married or "8" in name) else ["one"], ["none", "both"], ["none", "both"], ["omit", "given"], ["none", "kids"],
                                                                   ["home", "home and each child", "each child", "home, and all of it on the parent", "home, and all of it on one child"],
                                                                   ["year", "not entered"] if foster else ["-"]):
            w = dict(ret=ret, ids=ids, cnt=cnt, mu=mu, role=role, bill=bill, foster=fo, fill=0)
            for fill in ([0, 1] if role == "kids" and mu == "given" else [0]):
                ww = {**w, "fill": fill}
                yield (name, "the whole bill is entered on the parent" if "parent" in bill else "AZ $12,000 of care a child", ("foster entry: " + fo) if foster else ""), ww, (lambda n, ww=ww, make=make: make(n, ww)), [("law", name)], None
        yield ("LAW", ("law", name)), None, (lambda n, make=make: make(n, dict(ret="two" if two and not married else "one", ids="both", cnt="both", mu="given", role="kids", bill="home and each child", foster="year", fill=0), True)), None, None


# ---------------------------------------------------------------- SNAP, student parents
def snap():
    work = {"employment_income": 9600, "weekly_hours_worked_before_lsr": 15}
    ft, pt = {"is_full_time_college_student": True}, {"is_part_time_college_student": True}
    not_ft = {"is_full_time_college_student": False}
    facts = {"S1 both study, A earns $9,600": ({**ft, **work}, ft), "S2 both study, B earns $9,600": (ft, {**ft, **work}), "S3 both study, no pay": (ft, ft),
             "S4 only A studies, B earns $9,600": (ft, {**not_ft, **work}), "S5 A studies part time and earns $9,600, B full time": ({**not_ft, **pt, **work}, ft)}
    for state in ("NJ", "TX", "KY"):
        for fact, (ea, eb) in facts.items():
            if state == "TX" and fact[:2] not in ("S1", "S5") or state == "KY" and fact[:2] != "S1":
                continue
            for f in ("a", "b", "c", "d", "d2", "e", "a2", "b2"):
                kids = ("C", "C2") if f in SPLIT else ("C",)
                b_studies = not fact.startswith("S4")
                outs = {"a": ["B", "A"], "b": ["B", "A"], "a2": ["B", "A"], "b2": ["B", "A"], "d2": [""]}.get(f, ["B"]) if b_studies else [""]

                def make(n, w, out=None, f=f, ea=ea, eb=eb, kids=kids, state=state):
                    ages = grown(f, w["bo"])
                    if f == "c":
                        ages["B"] = 46
                    if f in SPLIT:
                        ages["C2"] = 8
                    h = home(f, w, n, ages, {"A": ea, "B": eb}, state, kids=kids)
                    h["spmv"] = {"tanf": 0}
                    if out is not None:
                        for who, d in h["people"].items():
                            d["is_snap_ineligible_student"] = who == out
                    return h
                for w in ways(f, ages=False):
                    share = "" if f in COMMON else {"tog": "one SNAP household", "apart": "two SNAP households"}[w["spm"]]
                    yield (f, f"{state} {fact}", share), w, (lambda n, w=w, make=make: make(n, w)), [("law", f, state, fact, w["spm"], o, w["bo"]) for o in outs], None
                for sp in ("tog", "apart") if f in ("c", "d", "d2", "e") else ("tog",):
                    for o in outs:
                        for bo in (0,):
                            yield ("LAW", ("law", f, state, fact, sp, o, bo)), None, (lambda n, sp=sp, o=o, bo=bo, f=f, make=make: make(n, clear(f, spm=sp, bo=bo), o)), None, None


PROGRAMS = {"UI": (ui, {"CT": ["ct_ui"], "ME": ["me_ui"]}), "NC": (nc, {"NC": ["nc_tanf"]}), "NJ": (nj, {"NJ": ["nj_wfnj"]}), "HEAP": (heap, {"NY": ["ny_heap"]}),
            "AZ": (az, {"AZ": ["az_ccap"]}), "SNAP": (snap, {"NJ": ["snap"], "TX": ["snap"], "KY": ["snap"]})}
PRS = {"UI": 13282, "NC": 10764, "NJ": 13251, "HEAP": 13367, "AZ": 11510, "SNAP": 13072}


def build(program):
    rows = []
    for number, (key, way, make, law, strict) in enumerate(PROGRAMS[program][0]()):
        rows.append(dict(key=key, way=way, home=make(number), law=law, strict=strict))
    for label, way, make, law in HAND.get(program, lambda: [])():
        rows.append(dict(key=("hand", label, ""), way=way, home=make(len(rows)), law=law, strict=None))
    return rows


def hand_ui():
    """Two sisters; the second one has $50 a week of unemployment pay and no wages this year, so she can be a dependent."""
    big = dict(ct_ui_high_quarter_wages=13000, ct_ui_second_high_quarter_wages=13000, ct_ui_base_period_wages=30000, weeks_unemployed=10, employment_income=26000)
    small = dict(ct_ui_high_quarter_wages=1300, ct_ui_second_high_quarter_wages=1300, ct_ui_base_period_wages=2600, weeks_unemployed=26, employment_income=0)
    for ret, role, mu in (("one", "none", "given"), ("one", "none", "omit"), ("dep", "full", "given"), ("two", "full", "given")):
        w = dict(CLEAR, ret=ret, role=role, mu=mu, ids="both")
        yield f"sister with $1,300 of pay, return {ret}, roles {role}, marital units {mu}", w, (lambda n, w=w: home("d", w, n, {"A": 33, "B": 31, "C": 4}, {"A": big, "B": small}, "CT")), [5000 + 150 + 1300]


def hand_heap():
    """A couple who adopt their foster child in the year: foster care February to June, both ids name them."""
    child = {"is_disabled": True, "meets_ssi_disability_criteria": True, "receives_ssi": True, "ssi": 8000}
    for months, label in ((range(2, 7), "February to June"), ((), "no foster entry")):
        for ids in ("both", "none"):
            w = dict(CLEAR, ids=ids)
            def make(n, w=w, months=months):
                h = home("a", w, n, {"A": 40, "B": 42, "C": 10, "C2": 8}, {"A": {"employment_income": 30000}, "C2": dict(child)}, "NY", kids=("C", "C2"))
                if months:
                    h["people"]["C2"]["is_in_foster_care"] = {f"{Y}-{m:02}": True for m in months}
                h["spmv"] = dict(heating_type="NATURAL_GAS", gas_expense=1500, tanf=0, snap=0)
                return h
            yield f"adopted child of 8 on SSI, {label}, ids {ids}", w, make, [496]


HAND = {"UI": hand_ui, "HEAP": hand_heap}


if __name__ == "__main__":
    import collections
    for name in PROGRAMS:
        rows = build(name)
        pools = collections.Counter()
        for r in rows:
            h = r["home"]
            pools[(h["fill"], h["marital"] is None, frozenset((v) for d in h["people"].values() for v in d), frozenset(h["spmv"]))] += 1
        print(name, "homes", sum(r["key"][0] != "LAW" for r in rows), "law homes", sum(r["key"][0] == "LAW" for r in rows), "pools", len(pools), "smallest", min(pools.values()))
