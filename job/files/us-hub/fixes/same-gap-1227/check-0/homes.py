"""The first test's homes (homes0.py), two more families, and the entries that it left out."""
import copy, itertools
import homes0 as B
from homes0 import canon, signature

# program label -> (variable, year of the entries, month)
PROGS = {"in_ssp_rcap": ("in_ssp_rcap", "2026", "2026-12"), "va_tanf": ("va_tanf", "2026", "2026-12"), "ar_tea": ("ar_tea", "2026", "2026-12"),
         "nd_tanf": ("nd_tanf", "2026", "2026-12"), "ia_cca": ("ia_cca", "2026", "2026-12"), "ia_27": ("ia_cca", "2027", "2027-01"), "dc_ccsp": ("dc_ccsp", "2026", "2026-12")}
VAR = {k: v[0] for k, v in PROGS.items()}
STATE = {k: B.STATE[v[0]] for k, v in PROGS.items()}
B.FAMS["hm"] = ((32, 30, 7, 2), True, (1, None), (1, 2), (1, 0))    # married, her child from before and a common child
B.FAMS["hm2"] = ((32, 30, 7, 2), True, (0, None), (2, 1), (1, 0))   # married, his child from before and a common child
B.FAMS["blu"] = ((32, 30, 7, 2), False, (1, None), (1, 1), (0, None))  # unmarried, a child each: law not worked out, only whether a repair moves it
B.INC["ia_cca"]["6"] = (0, 14400, 0, 0, 40)
MARRIED = {f for f, d in B.FAMS.items() if d[1]}
_counted, _kernel, _label = B.counted, B.kernel, [None]
VET = dict(immigration_status="LEGAL_PERMANENT_RESIDENT", years_since_us_entry=10)


def counted(prog, fam, inc):
    if inc == "6" or fam in ("c2", "u2") and prog == "ia_cca":
        return _label[0] == "ia_27" and fam in ("c2", "u2") and inc == "6"
    if fam == "hm":
        return not (prog == "nd_tanf" and inc not in "13" or prog == "va_tanf" and inc == "5")
    if fam == "hm2":
        return not (prog == "nd_tanf" and inc != "1" or prog == "va_tanf" and inc == "5")
    if fam == "blu":
        return prog in ("ar_tea", "dc_ccsp") and inc in "12"
    return _counted(prog, fam, inc)


B.counted = counted


def kernel(label, fam, inc):
    """A home whose amount is the lawful one, a monthly amount, a list of homes, or None (not worked out)."""
    prog = VAR[label]
    if fam == "blu":
        return None
    if prog == "ia_cca" and fam in ("c2", "u2"):
        return 800.0                    # the teen's own application: no income, $9,600 / 12
    if fam == "hm" and prog == "nd_tanf":
        return B.home(prog, "hm", inc, ret="two", mar="apart", cnt="m", ids="full", roles="full", drop=("p0", "p3"))
    if fam == "hm2" and prog == "nd_tanf":
        return 739.0
    if fam in ("hm", "hm2"):
        return B.home(prog, fam, inc, ret="one", mar="shared", cnt="both", ids="full", roles="full")
    return _kernel(prog, fam, inc)


def tweak(h, people=None, taxd=None, gone=()):
    h = copy.deepcopy(h)
    for p, d in (people or {}).items():
        if p in h["people"]:
            h["people"][p].update(d)
    for p in gone:
        for x in ("parent_1_id", "parent_2_id"):
            h["people"][p].pop(x, None)
    h["taxd"].update(taxd or {})
    return h


def student(h):
    return tweak(h, {"p1": dict(is_full_time_student=True)})


def base(label):
    prog = VAR[label]
    _label[0] = label
    skip = B.SKIP[prog] if prog in B.SKIP else set()
    if label == "ia_27":
        B.SKIP[prog] = {"g", "n"}
    for e in B.entries(prog):
        if label == "ia_27" and e["fam"] in ("c2", "u2"):
            e["home"] = student(e["home"])
            e["key"] = canon(e["home"])
        yield dict(e, set="base")
    if prog in B.SKIP:
        B.SKIP[prog] = skip


def extra(label):
    prog = VAR[label]
    incs = [i for i in B.INC[prog] if i != "6" and not (prog == "va_tanf" and i == "5")]
    def out(kind, fam, inc, h, k="", **how):
        if h is None:
            return []
        at = dict(ret="two", mar="omit", cnt="none", ids="none", roles="none", spm="one")
        at.update(how)
        e = dict(prog=label, fam=fam, inc=inc, set=kind, home=h, key=canon(h), weak=fam in MARRIED and at["mar"] == "apart", **at)
        if k != "":
            e["kernel"] = k
        return [e]
    P = itertools.product
    # 1. A couple on two returns that say so (cohabitating_spouses), with or without the filing status.
    for fam, inc, mar, cnt, ids, status in P(("a", "a2", "f", "f2", "hm"), incs, ("omit", "apart"), ("none", "m", "both"), ("none", "m", "full"), (0, 1)):
        if counted(prog, fam, inc):
            h = B.home(prog, fam, inc, "two", mar, cnt, ids, "none")
            yield from out("cohabiting" + ("+separate" if status else ""), fam, inc, h and tweak(h, taxd=dict(cohabitating_spouses=True, **({"filing_status": "SEPARATE"} if status else {}))), mar=mar, cnt=cnt, ids=ids)
    # 2. Two people who aren't a couple, each separated from a spouse elsewhere.
    for fam, inc, mar, cnt, ids, roles, status in P(("e", "e3", "d"), incs, ("omit", "apart"), ("none", "m"), ("none", "m", "full"), ("none", "child"), (0, 1)):
        if counted(prog, fam, inc):
            h = B.home(prog, fam, inc, "two", mar, cnt, ids, roles)
            yield from out("separated" + ("+separate" if status else ""), fam, inc, h and tweak(h, {"p0": dict(is_separated=True), "p1": dict(is_separated=True)}, {"filing_status": "SEPARATE"} if status else {}), mar=mar, cnt=cnt, ids=ids, roles=roles)
    # 3. The father is entered as a father or a parent, without a count.
    for fam, inc, ret, ids, how in P(("b", "b2"), incs, ("one", "two"), ("none", "m"), ("father", "parent")):
        h = B.home(prog, fam, inc, ret, "apart", "none", ids, "none")
        who = {p: {"is_father": p == "p0", "is_mother": p == "p1"} if how == "father" else {"is_parent": p in ("p0", "p1")} for p in h["people"]}
        yield from out("is_" + how, fam, inc, tweak(h, who), ret=ret, mar="apart", ids=ids)
    # 4. One child has ids and the other has none.
    for fam, inc, ret, mar, cnt, ids, roles, gone in P(("a2", "h", "hm", "hm2", "bl", "eh"), incs, ("one", "two"), ("shared", "apart", "omit"), ("none", "m", "x", "both"), ("m", "full"), ("none", "child"), ("p2", "p3")):
        if counted(prog, fam, inc) and (cnt not in ("x", "both") or B.FAMS[fam][3][0]):
            h = B.home(prog, fam, inc, ret, mar, cnt, ids, roles)
            yield from out("mixed ids, " + ("older" if gone == "p2" else "younger") + " without", fam, inc, h and tweak(h, gone=(gone,)), ret=ret, mar=mar, cnt=cnt, ids=ids, roles=roles)
    # 5. Virginia: parents who are permanent residents themselves. A child of a citizen parent would be a citizen (8 USC 1431).
    if prog == "va_tanf":
        both = {"p0": VET, "p1": VET}
        for fam, ret, mar, cnt, ids, roles in P(("a", "b", "b2", "d", "e", "e3"), ("one", "two", "twoX"), ("shared", "apart", "omit"), ("none", "m", "x", "both"), ("none", "m", "x", "full"), ("none", "child", "full", "sep")):
            if ret == "twoX" and fam not in ("b", "b2"):
                continue
            h, k = B.home(prog, fam, "5", ret, mar, cnt, ids, roles), _kernel(prog, fam, "5")
            yield from out("resident parents", fam, "5", h and tweak(h, both), tweak(k, both), ret=ret, mar=mar, cnt=cnt, ids=ids, roles=roles)


def indiana():
    for e in B.indiana():
        kind, _, one = e["fam"].partition("/")
        if one and kind.startswith("couple"):   # the wife lives at home: only his own savings count, up to $2,000 (405 IAC 2-3-14(c)(2))
            alone = {"people": {"p0": {k: v for k, v in e["home"]["people"]["p0"].items() if not k.startswith("is_tax")}}, "tax": [["p0"]], "taxd": {}, "spm": [["p0"]], "mar": [["p0"]]}
            e["kernel"] = alone if int(e["inc"].split("+")[0]) <= 2000 else 0.0
        yield dict(e, set="base")
        if one and kind == "couple":            # she lives in the same facility and gets nothing: both count, up to $3,000
            r0, r1 = map(int, e["inc"].split("+"))
            h = tweak(e["home"], {"p1": dict(in_resides_in_licensed_residential_facility=True)})
            k = dict(alone) if r0 + r1 <= 3000 else 0.0
            if k:
                k["people"] = {"p0": dict(k["people"]["p0"], bank_account_assets=0)}
            yield dict(e, set="wife in the facility too", home=h, key=canon(h), kernel=k)


def entries(label):
    E = list(indiana()) if label == "in_ssp_rcap" else list(base(label)) + list(extra(label))
    return [dict(e, label=label) for e in E]


def law_of(e):
    return e["kernel"] if "kernel" in e else kernel(e["label"], e["fam"], e["inc"])


def is_home(k):
    return isinstance(k, dict)


if __name__ == "__main__":
    import collections
    for label in PROGS:
        E = entries(label)
        n = [law_of(e) for e in E[:: max(len(E) // 400, 1)]]
        print(label, len(E), dict(collections.Counter(e["set"] for e in E)), "pools", len({signature(e["home"]) for e in E}))
