"""True families, entered in every reasonable way. p0 is the other adult, p1 the mother (or parent), p2 the child, p3 a common child."""
import itertools, json

FAMS = {  # ages of p0, p1, p2 (p3), married?, who are the parents of p2, count of own children (p0, p1)
    "a": ((32, 30, 4), True, (1, 0), (1, 1)),      # married parents
    "b": ((32, 30, 4), False, (1, 0), (1, 1)),     # unmarried parents of the child
    "b2": ((52, 25, 4), False, (1, 0), (1, 1)),    # the same, ages of a grandmother and her daughter
    "c": ((52, 25, 4), False, (1, None), (1, 1)),  # grandmother, daughter, the daughter's child
    "c2": ((45, 17, 1), False, (1, None), (1, 1)), # grandmother, a mother of 17, her baby
    "d": ((32, 30, 4), False, (1, None), (0, 1)),  # two sisters, one with a child
    "e": ((32, 30, 4), False, (1, None), (0, 1)),  # parent and an unmarried partner or roommate who isn't a parent
    "e3": ((52, 25, 4), False, (1, None), (0, 1)),
    "f": ((32, 30, 4), True, (1, None), (1, 1)),   # stepfather
    "f2": ((52, 25, 4), True, (1, None), (1, 1)),
    "g": ((58, 56, 4), True, (None, None), (0, 0)),# grandparents who raise a child whose parents live elsewhere
    "h": ((32, 30, 7, 2), False, (1, None), (1, 2)),# unmarried couple, her child and a common child
}
CARE = {
    "ia_cca": dict(childcare_hours_per_week=40, childcare_days_per_week=5, pre_subsidy_childcare_expenses=9600),
    "dc_ccsp": dict(pre_subsidy_childcare_expenses=14400, dc_ccsp_childcare_provider_category="CHILD_CENTER", dc_ccsp_schedule_type="FULL_TIME_TRADITIONAL", childcare_attending_days_per_month=20),
}
STATE = {"ia_cca": "IA", "ar_tea": "AR", "dc_ccsp": "DC", "nd_tanf": "ND", "va_tanf": "VA", "in_ssp_rcap": "IN"}
INC = {  # wages of p1 (mother), p0 (other adult), p0 disabled?, hours p1, p0. The first two are also run with every default stored.
    "ia_cca": {"1": (28800, 0, 0, 40, 0), "2": (28800, 20000, 0, 40, 40), "3": (28800, 10000, 0, 40, 35), "4": (36000, 6000, 0, 40, 35), "5": (0, 28800, 0, 0, 40)},
    "dc_ccsp": {"1": (30000, 0, 0), "2": (30000, 45000, 0), "3": (30000, 0, 1), "4": (0, 30000, 0), "5": (30000, 70000, 0)},
    "ar_tea": {"1": (0, 0, 0), "2": (0, 21600, 0), "3": (4800, 0, 0), "4": (0, 7200, 0)},
    "nd_tanf": {"1": (0, 0, 0), "2": (0, 24000, 0), "3": (9600, 0, 0), "4": (0, 0, 1), "5": (0, 3600, 0)},
    "va_tanf": {"1": (0, 0, 0), "2": (0, 24000, 0), "3": (4800, 0, 0), "4": (0, 6000, 0)},
}
SKIP = {"ia_cca": {"c2", "g"}, "dc_ccsp": set(), "ar_tea": set(), "nd_tanf": {"c2"}, "va_tanf": {"g"}}


def counted(prog, fam, inc):
    """Incomes for which the lawful amount is settled by a plain family."""
    if prog == "nd_tanf" and inc == "4":
        return fam in ("a", "b", "b2", "c", "d", "e", "e3")
    if prog == "nd_tanf" and fam in ("f", "f2") and inc not in ("1", "3"):
        return False
    if prog == "va_tanf" and fam in ("f", "f2") and inc not in ("1", "3"):
        return False
    if fam == "g" and prog in ("ar_tea", "nd_tanf"):
        return inc == "1"
    return True


def home(prog, fam, inc, ret="one", mar="apart", cnt="none", ids="none", roles="none", spm="one", drop=()):
    """One home as entered: people, groups. None if the entry would be false."""
    ages, married, parents, counts = FAMS[fam]
    w1, w0, disabled, *hours = INC[prog][inc]
    n = len(ages)
    P = {f"p{i}": {"age": ages[i]} for i in range(n)}
    P["p0"]["employment_income"], P["p1"]["employment_income"] = w0, w1
    if prog == "ia_cca":
        P["p1"]["weekly_hours_worked_before_lsr"], P["p0"]["weekly_hours_worked_before_lsr"] = hours
    if disabled:
        P["p0"]["is_disabled"] = True
    for i in range(2, n):
        P[f"p{i}"].update(CARE.get(prog, {}))
    if cnt in ("m", "both") and counts[1]:
        P["p1"]["own_children_in_household"] = counts[1]
    if cnt in ("x", "both"):
        if not counts[0]:
            return None
        P["p0"]["own_children_in_household"] = counts[0]
    if ids != "none":
        for i in range(n):
            P[f"p{i}"]["person_id"] = i + 1
        away = 900
        for i in range(2, n):
            both = parents if i == 2 else (1, 0)
            first = both[0]
            if first is None:                      # both parents live elsewhere
                if ids != "full":
                    return None
                P[f"p{i}"]["parent_1_id"], P[f"p{i}"]["parent_2_id"] = away + 1, away + 2
                continue
            P[f"p{i}"]["parent_1_id"] = first + 1
            if ids == "full":
                P[f"p{i}"]["parent_2_id"] = both[1] + 1 if both[1] is not None else away + i
        if fam in ("c", "c2") and ids in ("full", "mg"):
            P["p1"]["parent_1_id"] = 1
            if ids == "full":
                P["p1"]["parent_2_id"] = away + 9
        elif ids == "mg":
            return None
    kids = [f"p{i}" for i in range(2, n)]
    adults = ["p0", "p1"]
    T = {"one": [adults + kids], "two": [["p0"], ["p1"] + kids], "twoX": [["p0"] + kids, ["p1"]]}[ret]
    unit = {}
    if roles in ("child", "joint"):
        for k in kids:
            P[k]["is_tax_unit_dependent"] = True
        if roles == "joint":
            if not (married and ret == "one"):
                return None
            unit["filing_status"] = "JOINT"
    elif roles.startswith("full"):
        role = dict.fromkeys(kids, "d")
        if ret != "one":
            role["p0"] = role["p1"] = "h"
        elif married:
            role["p0"], role["p1"] = "h", "s"
        elif w0 < 5000 and not (fam in ("c", "c2") and w1 < 5000) and roles == "full":
            role["p0"], role["p1"] = "d", "h"
        elif w1 < 5000:
            role["p0"], role["p1"] = "h", "d"
        else:
            return None
        for p, x in role.items():
            P[p]["is_tax_unit_head"], P[p]["is_tax_unit_spouse"], P[p]["is_tax_unit_dependent"] = x == "h", x == "s", x == "d"
        if roles == "fullrel":                     # she and (if he isn't the father) her child aren't related to the man who claims them
            if ret != "one" or married or fam not in ("b", "b2", "e", "e3", "h") or role["p1"] != "d":
                return None
            for p in P:
                P[p]["is_related_to_head_or_spouse"] = not (p == "p1" or (p == "p2" and parents[1] is None))
    if fam in ("c2",) and ret != "one" and roles == "full":
        return None
    M = None
    if mar == "shared":
        if not married:
            return None
        M = [adults] + [[k] for k in kids]
    elif mar == "apart":
        M = [[p] for p in P]
    S = [adults + kids] if spm == "one" else [["p0"], ["p1"] + kids]
    if drop:
        P = {p: d for p, d in P.items() if p not in drop}
        cut = lambda G: [g for g in ([p for p in g if p in P] for g in G) if g]
        T, S, M = cut(T), cut(S), cut(M) if M else None
        used = {d["person_id"] for d in P.values() if "person_id" in d}
    return {"people": P, "tax": T, "taxd": unit, "spm": S, "mar": M}


def kernel(prog, fam, inc):
    """The family that the rule sees, alone and entered in full. Its amount is the lawful one; the notes check it by hand."""
    couple = dict(ret="one", mar="shared", cnt="both", ids="full", roles="full")
    alone = dict(ret="two", mar="apart", cnt="m", ids="full", roles="full", drop=("p0",))
    if fam in ("a", "b", "b2"):
        if prog == "nd_tanf" and inc != "4":
            return 0.0
        return home(prog, "a", inc, **couple)
    if fam in ("c", "d", "e", "e3"):
        return home(prog, "e", inc, **alone)
    if fam in ("f", "f2"):
        if prog == "va_tanf":
            return home(prog, "e", inc, **alone)
        return home(prog, "f", inc, **{**couple, "cnt": "m"})
    if fam == "h":
        if prog == "nd_tanf":
            return home(prog, "h", inc, **{**alone, "drop": ("p0", "p3")})
        return home(prog, "h", inc, ret="two", mar="apart", cnt="both", ids="full", roles="none")
    if fam == "g":
        return home(prog, "g", inc, ret="one", mar="shared", cnt="none", ids="full", roles="full")
    if fam == "c2":
        return home(prog, "c2", inc, ret="one", mar="apart", cnt="both", ids="full", roles="none")


def entries(prog):
    for fam in FAMS:
        if fam in SKIP[prog]:
            continue
        for inc in INC[prog]:
            if not counted(prog, fam, inc):
                continue
            seen = set()
            for ret, mar, cnt, ids, roles, spm in itertools.product(("one", "two", "twoX"), ("shared", "apart", "omit"), ("none", "m", "x", "both"), ("none", "m", "mg", "full"), ("none", "child", "full", "fullrel", "joint"), ("one", "sep")):
                if spm == "sep" and fam not in ("e", "e3"):
                    continue
                if ret == "twoX" and fam not in ("b", "b2", "c", "c2"):
                    continue
                h = home(prog, fam, inc, ret, mar, cnt, ids, roles, spm)
                if h is None:
                    continue
                key = canon(h)
                if key in seen:
                    continue
                seen.add(key)
                yield dict(prog=prog, fam=fam, inc=inc, ret=ret, mar=mar, cnt=cnt, ids=ids, roles=roles, spm=spm, home=h, key=key, weak=FAMS[fam][1] and mar == "apart")


def canon(h):
    # ids by who they name: an id that names nobody at home is only "away"
    P = {p: dict(d) for p, d in h["people"].items()}
    here = {d.get("person_id") for d in P.values()} - {None}
    for d in P.values():
        for x in ("parent_1_id", "parent_2_id"):
            if x in d and d[x] not in here:
                d[x] = "away"
        for x in [x for x in d if x == "own_children_in_household" and d[x] == 0]:
            del d[x]
    return json.dumps([P, sorted(map(sorted, h["tax"])), h["taxd"], sorted(map(sorted, h["spm"])), sorted(map(sorted, h["mar"])) if h["mar"] else None], sort_keys=True)


def signature(h):
    # Two plain inputs with an ordinary default don't separate pools: nobody else's 0 or false says more than a blank.
    names = {n for d in h["people"].values() for n in d} - {"own_children_in_household", "is_disabled"}
    return (h["mar"] is None, tuple(sorted(h["taxd"])), tuple(sorted(names)))


def indiana():
    """Two residents of a licensed facility. Yearly pension and savings of each; married, mother and daughter, or unrelated."""
    for kind, ages in (("couple", (75, 72)), ("mother+daughter", (75, 50)), ("friends", (75, 72))):
        for name, (r0, r1, p0, p1) in {"2500+0": (2500, 0, 0, 0), "1250+1250": (1250, 1250, 0, 0), "1600+1600": (1600, 1600, 0, 0), "1900+900": (1900, 900, 0, 0), "2900+0 pension": (2900, 0, 13200, 13200), "2000+500 pension": (2000, 500, 13200, 13200), "2500+0 one pension": (2500, 0, 15600, 0)}.items():
            for ret, mar, ids, roles in itertools.product(("one", "two"), ("shared", "apart", "omit"), ("none", "full"), ("none", "full", "joint")):
                married = kind == "couple"
                if (mar == "shared" or roles == "joint") and not married or (roles == "joint" and ret == "two") or (ids == "full" and kind != "mother+daughter") or (kind == "friends" and ret == "one"):
                    continue
                P = {}
                for i, (a, r, p) in enumerate(((ages[0], r0, p0), (ages[1], r1, p1))):
                    P[f"p{i}"] = dict(age=a, is_disabled=True, medicaid_enrolled=True, bank_account_assets=r, social_security_retirement=p if a >= 62 else 0, social_security_disability=p if a < 62 else 0, in_resides_in_licensed_residential_facility=True)
                if ids == "full":
                    P["p0"]["person_id"], P["p1"]["person_id"], P["p1"]["parent_1_id"], P["p1"]["parent_2_id"] = 1, 2, 1, 909
                if roles == "full":
                    for p, x in {"p0": "h", "p1": "h" if ret == "two" else "s" if married else "d"}.items():
                        P[p]["is_tax_unit_head"], P[p]["is_tax_unit_spouse"], P[p]["is_tax_unit_dependent"] = x == "h", x == "s", x == "d"
                T = [["p0", "p1"]] if ret == "one" else [["p0"], ["p1"]]
                M = {"shared": [["p0", "p1"]], "apart": [["p0"], ["p1"]], "omit": None}[mar]
                h = {"people": P, "tax": T, "taxd": {"filing_status": "JOINT"} if roles == "joint" else {}, "spm": [["p0", "p1"]], "mar": M}
                if married:
                    law = r0 + r1 <= 3000
                    k = dict(h, tax=[["p0", "p1"]], mar=[["p0", "p1"]], taxd={}, people={p: {n: x for n, x in d.items() if not n.startswith(("is_tax", "person", "parent"))} for p, d in P.items()}) if law else 0.0
                else:
                    k = [dict(people={p: {n: x for n, x in P[p].items() if not n.startswith(("is_tax", "person", "parent"))}}, tax=[[p]], taxd={}, spm=[[p]], mar=[[p]]) for p, r in (("p0", r0), ("p1", r1)) if r <= 2000] or 0.0
                yield dict(prog="in_ssp_rcap", fam=kind, inc=name, ret=ret, mar=mar, cnt="none", ids=ids, roles=roles, spm="one", home=h, key=canon(h), weak=married and mar == "apart", kernel=k)


if __name__ == "__main__":
    for prog in INC:
        E = list(entries(prog))
        print(prog, len(E), "homes,", len({signature(e["home"]) for e in E}), "pools; with defaults", sum(e["inc"] in "12" and e["mar"] != "omit" for e in E), len({signature(e["home"]) for e in E if e["inc"] in "12" and e["mar"] != "omit"}))
        for fam in FAMS:
            print("  ", fam, sum(e["fam"] == fam for e in E), end="")
        print()
    E = list(indiana())
    print("in", len(E), len({signature(e["home"]) for e in E}))
