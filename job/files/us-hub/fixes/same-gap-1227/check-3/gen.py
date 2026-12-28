"""True families and every way to enter them. People: a = the parent (25), b = the second adult, c = the child in question, d = a second child.
Truth (who is whose parent, who is married, the lawful household) never goes into the entries except through the entry forms below."""
import itertools, random
from extra import extras

SPEC = {  # married?, parents of c, parents of d (None = no d), b shares the SPM unit, own children of a and of b in the home, parents of a and b
    "husband":     dict(m=1, c=("a", "b"), d=None, na=1, nb=1),
    "father":      dict(m=0, c=("a", "b"), d=None, na=1, nb=1),
    "grandma":     dict(m=0, c=("a", "x1"), d=None, na=1, nb=1, a=("b", "x3")),
    "sister":      dict(m=0, c=("a", "x1"), d=None, na=1, nb=0, a=("x4", "x3"), b=("x4", "x3")),
    "sisterkid":   dict(m=0, c=("a", "x1"), d=("b", "x2"), na=1, nb=1, a=("x4", "x3"), b=("x4", "x3")),
    "roommate":    dict(m=0, c=("a", "x1"), d=None, na=1, nb=0, apart=1),
    "stepfather":  dict(m=1, c=("a", "x1"), d=None, na=1, nb=1),
    "partner":     dict(m=0, c=("a", "x1"), d=None, na=1, nb=0),
    "partnerbaby": dict(m=0, c=("a", "x1"), d=("a", "b"), na=2, nb=1),
    "gmsecond":    dict(m=0, c=("a", "x1"), d=("a", "x2"), na=2, nb=1, a=("b", "x3")),
    "gmown":       dict(m=0, c=("a", "x1"), d=("b", "x2"), na=1, nb=2, a=("b", "x3")),
    # Families that other entries could stand for.
    "sister2":     dict(m=0, c=("a", "x1"), d=("a", "x2"), na=2, nb=0, a=("x4", "x3"), b=("x4", "x3")),
    "sistersep":   dict(m=0, c=("a", "x1"), d=None, na=1, nb=0, a=("x4", "x3"), b=("x4", "x3"), sep=1),
    "grandsep":    dict(m=0, c=("a", "x1"), d=None, na=1, nb=1, sep=1),  # check 3: a grandparent separated from a spouse elsewhere, and the separated mother
    "unclestep":   dict(m=0, c=("a", "x1"), d=("x5", "x6"), na=1, nb=1, a=("x4", "x3"), b=("x4", "x3")),  # check 3: b is a brother, d his stepchild
    "unclekid":    dict(m=0, c=("a", "x1"), d=("b", "x2"), na=1, nb=1, a=("x4", "x3"), b=("x4", "x3")),  # the uncle's child is on the mother's return
    "grandma2":    dict(m=0, c=("a", "x1"), d=("a", "x2"), na=2, nb=1, a=("b", "x3")),
}
GRAND = ("grandma", "gmsecond", "gmown", "grandma2", "fostersgm")
NUM = {"a": 1, "b": 2, "c": 3, "d": 4, "x1": 5, "x2": 6, "x3": 7, "x4": 8, "x5": 9, "x6": 10}


def forms(fam, age, wage_b, ties=True, spms=False, low_a=False):
    s = SPEC[fam]
    mus = ["shared", "apart", "omit"] if s["m"] else ["apart", "omit"]
    counts = ["none", "a"] + (["both", "b"] if s["nb"] else [])
    ids = ["none", "a", "c", "full"]
    if s.get("apart"):
        rets = [("two", 0), ("two", 1)]
    else:
        rets = [("one", 0), ("two", 0), ("two", 1)]
        if s["m"]:
            rets.append(("one", 1))
        elif not wage_b:
            rets += [("dep", 0), ("dep", 1)]
        if fam in ("husband", "father", "grandma", "partnerbaby", "sister2"):
            rets += [("twox", 0), ("twox", 1)]
        if low_a and fam in GRAND:  # the grandmother heads the return and lists her daughter
            rets += [("gm", 0), ("gm", 1)]
    tie = [0, 1] if ties and (s["m"] or fam in ("father", "partner", "partnerbaby") + GRAND) else [0]
    spm = [1, 2] if spms and not s["m"] and not s.get("apart") else [2 if s.get("apart") else 1]
    for mu, n, i, r, t, u, site in itertools.product(mus, counts, ids, rets, tie, spm, [0, 1]):
        if site and mu == "omit":
            continue
        yield dict(mu=mu, counts=n, ids=i, ret=r[0], roles=r[1], tie=t, spm=u, site=site)


def enter(fam, facts, f):
    """The entries for one home. facts: {person: {variable: value}} with ages and money."""
    s = SPEC[fam]
    who = [p for p in "abcd" if p in facts]
    people = {p: dict(facts[p]) for p in who}
    par = {"c": s["c"], "d": s["d"], "a": s.get("a"), "b": s.get("b")}
    if f["counts"] != "none":
        if f["counts"] != "b":
            people["a"]["own_children_in_household"] = s["na"]
        if f["counts"] in ("both", "b"):
            people["b"]["own_children_in_household"] = s["nb"]
    if f["ids"] != "none":
        for p in who:
            people[p]["person_id"] = NUM[p]
        if f["ids"] == "a":
            for k in "cd":
                if k in who and "a" in par[k]:
                    people[k]["parent_1_id"] = NUM["a"]
        else:
            for k in ("c",) if f["ids"] == "c" else who:
                if par[k]:
                    people[k]["parent_1_id"], people[k]["parent_2_id"] = NUM[par[k][0]], NUM[par[k][1]]
    if f["tie"]:
        people["a"]["is_household_head"] = True
        if s["m"]:
            people["b"]["is_household_spouse"] = True
        elif fam in GRAND:
            people["b"]["is_parent_of_filer_or_spouse"] = True
            del people["a"]["is_household_head"]
        else:
            people["b"]["is_unmarried_partner_of_household_head"] = True
    if f["ret"] in ("one", "dep", "gm"):
        units = [who]
    else:
        withb = {"twox": ["c"] if fam not in ("partnerbaby", "sister2") else ["d"], "two": ["d"] if fam in ("sisterkid", "gmsecond", "gmown", "unclestep") else []}[f["ret"]]
        units = [[p for p in who if p != "b" and p not in withb], ["b"] + [p for p in who if p in withb]]
    status = [None] * len(units)
    if f["roles"]:
        for u in units:
            head = "a" if "a" in u and f["ret"] != "gm" else "b"
            for p in u:
                spouse = p == "b" and head == "a" and s["m"] and f["ret"] == "one"
                people[p]["is_tax_unit_head"], people[p]["is_tax_unit_spouse"] = p == head, bool(spouse)
                people[p]["is_tax_unit_dependent"] = p != head and not spouse
        if s.get("sep") and f["ret"] == "two":  # two sisters, each separated from a husband who lives elsewhere
            status = ["SEPARATE", "SEPARATE"]
        if s["m"]:
            status = ["JOINT"] if f["ret"] == "one" else ["SEPARATE", "SEPARATE"]
    elif f["ret"] in ("dep", "gm"):
        for p in who:
            if p != ("a" if f["ret"] == "dep" else "b"):
                people[p]["is_tax_unit_dependent"] = True
    tax = [({"filing_status": x} if x else {}, u) for x, u in zip(status, units)]
    spm = [({}, who)] if f["spm"] == 1 else [({}, [p for p in who if p not in ("b", "d") or p == "d" and "b" not in s["d"]]), ({}, [p for p in who if p == "b" or p == "d" and "b" in s["d"]])]
    marital = [["a", "b"]] + [[p] for p in who if p in "cd"] if f["mu"] == "shared" else [[p] for p in who]
    groups = dict(tax_units=tax, spm_units=spm, families=[({}, who)], households=[({}, who)])
    if f["mu"] != "omit":
        groups["marital_units"] = [({}, g) for g in marital]
    return dict(people=people, groups=groups)


CLEAN = dict(mu="apart", counts="both", ids="full", ret="two", roles=1, tie=0, spm=1, site=0)


def clean(law, facts):
    """The lawful household alone, everything entered. law: names of the members, and as what family."""
    fam, who = law
    s = SPEC[fam]
    f = dict(CLEAN, mu="shared", ret="one") if s["m"] else dict(CLEAN)
    if "b" not in who:
        f = dict(CLEAN, counts="a", ret="one")
    home = enter(fam, {p: facts[p] for p in who}, f)
    if "b" not in who:
        for p in who:
            home["people"][p].pop("parent_2_id", None)
    return home


def put(home, group, entries, index=0):
    home["groups"][group][index][0].update(entries)
    return home


def homes(progs):
    out, num = [], {}

    def add(**k):
        num[k["prog"]] = num.get(k["prog"], 0) + 1
        out.append(dict(id=f"{k['prog']}-{num[k['prog']]}", **k))

    def cross(prog, year, fam, age, inc, facts, law, ties, spms, finish, keep=1.0, also=None, new=False):
        """law = (family, members) for a clean home, or a dict of amounts."""
        ref = f"{prog}|{year}|{fam}|{age}|{inc}"
        if isinstance(law, tuple):
            add(prog=prog, year=year, fam=fam, age=age, inc=inc, form=None, ref=ref, isref=1, law=None, site=0, omit=0, home=finish(clean(law, facts), 1))
        for f in forms(fam, age, inc.split("/")[1] not in ("0", "ss", "student", "4000"), ties, spms, inc.split("/")[0] in ("0", "student", "4000")):
            home = finish(enter(fam, facts, f), f["spm"])
            fresh = new or f["ret"] == "gm" or f["ret"] == "dep" and inc.split("/")[1] == "4000"
            only = prog in ("IN", "FCC", "WIC")  # run 1 did the older forms of these three
            r = random.Random(f"{prog}{year}{fam}{age}{inc}{sorted(f.items())}").random()
            add(prog=prog, year=year, fam=fam, age=age, inc=inc, form=f, ref=ref, isref=0, law=None if isinstance(law, tuple) else law, site=f["site"], omit=int(f["mu"] == "omit"), home=home, drop=int((not fresh or new and r > keep) if only else r > keep and f["ret"] != "gm" and not (also and also(f))))

    if "LA" in progs:
        lawla = {"husband": ("husband", "abc"), "father": ("father", "abc"), "grandma": ("grandma", "ac"), "sister": ("grandma", "ac"), "sisterkid": ("grandma", "ac"), "roommate": ("grandma", "ac"),
                 "stepfather": ("husband", "abc"), "partner": ("father", "abc"), "partnerbaby": ("partnerbaby", "abcd"), "gmsecond": ("gmsecond", "acd"), "gmown": ("grandma", "ac"),
                 "sister2": ("gmsecond", "acd"), "sistersep": ("grandma", "ac"), "grandma2": ("gmsecond", "acd"), "unclekid": ("gmsecond", "acd"), "grandsep": ("grandma", "ac"), "unclestep": ("grandma", "ac")}
        for fam in lawla:
            for age in ([45] if fam in GRAND + ("grandsep",) else [30, 45] if fam in ("partner", "father", "stepfather", "sistersep", "sister", "partnerbaby", "sister2") else [30]):
                for wa, wb in ((24_000, 0), (24_000, 30_000), (24_000, 60_000), (24_000, "ss"), (56_760, 9_425), (45_000, 9_425), ("student", 30_000)):
                    if wb == "ss" and age != 45:
                        continue
                    facts = {"a": dict(age=25, employment_income=wa, weekly_hours_worked_before_lsr=40), "b": dict(age=age),
                             "c": dict(age=4, childcare_hours_per_week=40, pre_subsidy_childcare_expenses=15_600)}
                    if wa == "student":
                        facts["a"] = dict(age=25, is_full_time_college_student=True)
                    if wb == "ss":
                        facts["b"].update(social_security_survivors=20_000)
                    elif wb:
                        facts["b"].update(employment_income=wb, weekly_hours_worked_before_lsr=25 if wb < 10_000 else 40)
                    if SPEC[fam]["d"]:
                        facts["d"] = dict(age=1 if fam != "unclestep" else 6)
                    cross("LA", 2026, fam, age, f"{wa}/{wb}", facts, lawla[fam], True, False, lambda h, u: put(h, "households", {"state_code": "LA"}), keep=0.4)
    if "CA" in progs:
        lawca = {"husband": ("husband", "abc"), "father": ("father", "abc"), "grandma": ("grandma", "ac"), "sister": ("grandma", "ac"), "roommate": ("grandma", "ac"),
                 "stepfather": ("husband", "abc"), "partner": ("grandma", "ac"), "partnerbaby": ("partnerbaby", "abcd"), "gmsecond": ("gmsecond", "acd")}
        for year, fam in itertools.product((2026, 2027), lawca):
            for age in ([45] if fam in GRAND else [30, 45] if fam in ("partner", "father", "stepfather") else [30]):
                for wa, wb in ((0, 0), (35_184, 0), (35_232, 0), (35_232, "student"), (23_232, 12_000), (0, 35_232)):
                    facts = {"a": dict(age=25, employment_income=wa), "b": dict(age=age, employment_income=wb) if wb != "student" else dict(age=age, employment_income=0, is_full_time_college_student=True, weekly_hours_worked_before_lsr=0), "c": dict(age=8 if wb != "student" else 13)}
                    if SPEC[fam]["d"]:
                        facts["d"] = dict(age=1)

                    def finish(h, u):
                        for e, _ in h["groups"]["spm_units"]:
                            e.update(is_tanf_enrolled=True)
                        return put(h, "households", {"state_code": "CA", "county": "LOS_ANGELES_COUNTY_CA"})
                    cross("CA", year, fam, age, f"{wa}/{wb}", facts, lawca[fam], True, False, finish, keep=0.05 if wa else 0.1, also=lambda f: f["mu"] == "omit" and f["ret"] == "one")
    if "FCC" in progs:
        for year, fam in itertools.product((2025, 2023), ("husband", "father", "grandma", "sister", "roommate", "partner", "stepfather")):
            line = {2025: lambda n: 15_650 + 5_500 * (n - 1), 2023: lambda n: 14_580 + 5_140 * (n - 1)}[year]
            for wa, wb, wc in ((35_000, 0, 0), (35_000, 4_000, 0), (35_000, 0, 3_000), (31_000, 4_000, 3_000), (48_000, 4_000, 0), (45_000, 4_000, 0), (30_000, "ss", 0),
                               (4_000, 35_000, 0), (4_000, 35_000, 3_000), (4_000, 31_000, 3_000), (4_000, 45_000, 0), (4_000, 48_000, 0), (0, 35_000, 3_000)):
                facts = {"a": dict(age=40, employment_income=wa), "b": dict(age=62 if fam == "grandma" else 45), "c": dict(age=17, employment_income=wc)}
                facts["b"].update(dict(social_security_retirement=12_000) if wb == "ss" else dict(employment_income=wb))
                # 47 CFR 54.400(f): gross income (IRC 61) of all members. 12,000 of Social Security alone has no taxable part on b's own return.
                income = wa + wc + (0 if fam == "roommate" or wb == "ss" else wb)
                ratio = round(income / line(2 if fam == "roommate" else 3), 6)
                law = dict(fcc_fpg_ratio=ratio, is_lifeline_income_eligible=float(ratio <= 1.35))
                if fam == "roommate" and wb == "ss":
                    continue
                cross("FCC", year, fam, facts["b"]["age"], f"{wa}/{wb}/{wc}", facts, law, False, False,
                      lambda h, u: put(put(h, "households", {"state_code": "WY"}), "spm_units", dict(phone_cost=600, broadband_cost=600)), keep=0.35, new=wa < 5_000)
    if "IN" in progs:
        top = {2027: 111_010, 2026: 107_554}  # 60% of the median for two is 45,292 and 43,882
        share = {1: .52, 2: .68, 3: .84, 4: 1.0}

        def award(year, size, income, vulnerable):
            smi = top[year] * share[size]
            if income > int(smi * .6 + .5):
                return 0.0
            low, mid = income / 4 <= int(smi * .3 / 4), income / 4 <= int(smi * .45 / 4)
            return float(((9 if low else 5 if mid else 2) + 3 + 1 + 2 * vulnerable) * 25 + (125 if low else 100 if mid else 50))
        for year, fam in itertools.product((2026, 2027), ("husband", "father", "grandma", "sister", "sisterkid", "roommate", "partner", "gmsecond", "foster", "fosterroom")):
            base = {"foster": "partner", "fosterroom": "roommate"}.get(fam, fam)
            for wa, wb in ((20_000, 0), (20_000, 14_000), (20_000, 30_000), (36_000, 4_000)):
                facts = {"a": dict(age=25, employment_income=wa), "b": dict(age=45, employment_income=wb), "c": dict(age=9)}
                if SPEC[base]["d"]:
                    facts["d"] = dict(age=1)
                size = len(facts)
                if fam.startswith("foster"):
                    facts["c"]["is_in_foster_care"] = True
                    size -= 1
                law = dict(in_eap=award(year, size, wa + wb, "d" in facts))

                def finish(h, u):
                    for e, m in h["groups"]["spm_units"]:
                        if "a" in m:
                            e.update(heating_type="NATURAL_GAS", heating_expense=1_200, pre_subsidy_electricity_expense=900)
                    return put(h, "households", {"state_code": "IN"})
                start = len(out)
                cross("IN", year, base, 45, f"{wa}/{wb}/{fam}", facts, law, False, True, finish, keep=0.12)
                for h in out[start:]:
                    h["fam"] = fam
        # A noncitizen of 17 in high school with a unit of their own: a nephew (counts in the home; pay of a minor doesn't) or an exchange student (doesn't count).
        for year, wa, wb in itertools.product((2026, 2027), (20_000, 36_000, 44_000), (0, 4_000)):
            facts = {"a": dict(age=40, employment_income=wa), "b": dict(age=17, employment_income=wb, immigration_status="UNDOCUMENTED", is_in_secondary_school=True), "c": dict(age=9)}

            def finish(h, u):
                for e, m in h["groups"]["spm_units"]:
                    if "a" in m:
                        e.update(heating_type="NATURAL_GAS", heating_expense=1_200, pre_subsidy_electricity_expense=900)
                return put(h, "households", {"state_code": "IN"})
            start = len(out)
            cross("IN", year, "partner", 17, f"{wa}/{wb}/nephew", facts, dict(in_eap=award(year, 2, wa, False)), False, True, finish, keep=0.3, new=True)
            for h in out[start:]:
                h["fam"] = "nephew of 17"
    if "WIC" in progs:
        W = {  # b's place, who gave birth in the last weeks, whose infant c is, is c a foster child
            "own infant, grandmother":            ("grandma", "a", False, dict(a="POSTPARTUM", b="NONE")),
            "own infant, sister":                 ("sister", "a", False, dict(a="POSTPARTUM", b="NONE")),
            "own infant, husband":                ("husband", "a", False, dict(a="POSTPARTUM", b="NONE")),
            "own infant, father":                 ("father", "a", False, dict(a="POSTPARTUM", b="NONE")),
            "infant fostered by its grandmother": ("grandma", "a", True, dict(a="POSTPARTUM", b="NONE")),
            "foster infant, a not postpartum":    ("fosters", None, True, dict(a="NONE", b="NONE")),
            "foster infant, a postpartum":        ("fosters", "a", True, dict(a="POSTPARTUM", b="NONE")),
            "foster infant, sister postpartum":   ("fosters", "b", True, dict(a="NONE", b="POSTPARTUM")),
            "foster infant and grandmother":      ("fostersgm", "a", True, dict(a="POSTPARTUM", b="NONE")),
        }
        SPEC["fosters"] = dict(m=0, c=("x1", "x2"), d=("a", "x2"), na=1, nb=0, a=("x4", "x3"), b=("x4", "x3"))
        SPEC["fostersgm"] = dict(m=0, c=("x1", "x2"), d=("a", "x2"), na=1, nb=1, a=("b", "x3"))
        SPEC["fostersb"] = dict(SPEC["fosters"], nb=1)
        for name, (base, birth, foster, law) in W.items():
            for told, wa in itertools.product((0, 1), (12_000, 0)):
                if told and not birth or not wa and base not in GRAND:
                    continue
                facts = {"a": dict(age=25, is_female=True, employment_income=wa), "b": dict(age=45 if base in ("grandma", "fostersgm") else 30, is_female=base not in ("husband", "father"), employment_income=6_000), "c": dict(age=0.1, is_female=False)}
                if foster:
                    facts["c"]["is_in_foster_care"] = True
                if SPEC[base]["d"]:
                    facts["d"] = dict(age=3, is_female=False)
                if told:
                    facts[birth]["under_60_days_postpartum"] = True
                start = len(out)
                cross("WIC", 2026, base, facts["b"]["age"], f"{wa}/6000/{name}/{'told' if told else 'untold'}", facts, {f"wic_category_{p}": x for p, x in law.items()}, False, False, lambda h, u: put(h, "households", {"state_code": "GA"}), keep=0.6)
                for h in out[start:]:
                    h["fam"] = name
    if "NM" in progs:
        def nm(fam, year, ages, money, f):
            """c = baby. f: mu, roles, status (entered or not), agi (entered or not), site."""
            who = [p for p in "abc" if p in ages]
            people = {p: dict(age=ages[p], **money.get(p, {})) for p in who}
            joint, sep = fam in ("couple 17 and 17", "couple 17 and 19", "couple 25 and 30"), fam == "couple 17 and 19, separate"
            units = [who] if joint or "b" not in who or fam == "teen mother on her mother's return" else [["a"] + [p for p in who if p == "c"], ["b"]]
            kids = "c" in who
            status = ["JOINT"] if joint else ["SEPARATE", "SEPARATE"] if sep else (["HEAD_OF_HOUSEHOLD"] if kids else ["SINGLE"]) + ["SINGLE"] * (len(units) - 1)
            tax = []
            for x, u in zip(status, units):
                e = {}
                if f["status"]:
                    e["filing_status"] = x
                if f["agi"]:
                    e["adjusted_gross_income"] = sum(money.get(p, {}).get(k, 0) for p in u if p == u[0] or joint for k in ("employment_income", "long_term_capital_gains"))
                tax.append((e, u))
                if f["roles"]:
                    for p in u:
                        people[p].update(is_tax_unit_head=p == u[0], is_tax_unit_spouse=joint and p == "b", is_tax_unit_dependent=p == "c" or p == "b" and fam == "teen mother on her mother's return")
            if f["counts"] and kids:
                people["a"]["own_children_in_household"] = 1
                if "b" in who and fam != "teen mother and grandmother":  # the grandmother's own child is the mother
                    people["b"]["own_children_in_household"] = 1
            g = dict(tax_units=tax, spm_units=[({}, who)], families=[({}, who)], households=[({"state_code": "NM"}, who)])
            if f["mu"] != "omit":
                g["marital_units"] = [({}, x) for x in ([["a", "b"]] + ([["c"]] if kids else []) if f["mu"] == "shared" else [[p] for p in who])]
            return dict(people=people, groups=g)
        fams = {"teen mother": dict(a=17, c=1), "teen alone": dict(a=17), "teen mother and grandmother": dict(a=17, b=45, c=1), "teen parents, two returns": dict(a=17, b=17, c=1),
                "couple 17 and 17": dict(a=17, b=17, c=1), "couple 17 and 19": dict(a=17, b=19, c=1), "couple 17 and 19, separate": dict(a=17, b=19, c=1), "couple 25 and 30": dict(a=25, b=30, c=1)}
        fams = {k: fams[k] for k in ("couple 17 and 19", "couple 17 and 19, separate")}
        fams["teen parents of 17 and 19, two returns"] = dict(a=17, b=19, c=1)
        for year, (fam, ages) in itertools.product((2024, 2025), fams.items()):
            for tag, ma, mb in (("high", dict(employment_income=70_000, long_term_capital_gains=10_000), dict(employment_income=8_000, long_term_capital_gains=3_000)),("0", {}, {}), ("wages", dict(employment_income=25_000), dict(employment_income=12_000)), ("gains", dict(employment_income=25_000, long_term_capital_gains=10_000), dict(employment_income=12_000)),
                                ("premiums", dict(employment_income=40_000, health_insurance_premiums=6_000), dict(employment_income=30_000)), ("only b", {}, dict(employment_income=30_000, long_term_capital_gains=6_000))):
                if tag == "only b" and "b" not in ages:
                    continue
                money = {"a": ma, "b": mb} if "b" in ages else {"a": ma}
                ref = f"NM|{year}|{fam}|{tag}"
                paired = fam.startswith("couple")
                full = dict(mu="shared" if paired else "apart", roles=1, status=1, agi=0, counts=1, site=0)
                add(prog="NM", year=year, fam=fam, age=17, inc=tag, form=None, ref=ref, isref=1, law=None, site=0, omit=0, home=nm(fam, year, ages, money, full))
                grown = {p: max(x, 19) if p != "c" else x for p, x in ages.items()}
                add(prog="NM", year=year, fam=fam, age=19, inc=tag, form=None, ref=ref + "|as19", isref=2, law=None, site=0, omit=0, home=nm(fam, year, grown, money, full))
                for mu, roles, status, agi, counts, site in itertools.product(["shared", "apart", "omit"] if paired else ["apart", "omit"], [0, 1], [0, 1], [0, 1], [0, 1], [0, 1]):
                    if site and mu == "omit":
                        continue
                    f = dict(mu=mu, roles=roles, status=status, agi=agi, counts=counts, site=site)
                    add(prog="NM", year=year, fam=fam, age=17, inc=tag, form=f, ref=ref, isref=0, law=None, site=site, omit=int(mu == "omit"), home=nm(fam, year, ages, money, f), drop=0)
    out = [h for h in out if h["prog"] == "LA"]  # check 3 draws only Louisiana again
    return out + [h for h in extras() if h["prog"] in progs]


OUTPUTS = {
    "LA": ["la_ccap"], "CA": ["ca_tanf", "snap"], "FCC": ["fcc_fpg_ratio", "is_lifeline_income_eligible", "lifeline", "acp"],
    "IN": ["in_eap"], "WIC": ["wic"], "NM": ["nm_income_tax", "nm_ctc", "nm_deduction_for_certain_dependents", "nm_net_capital_gains_deduction", "nm_medical_care_expense_deduction"],
}
