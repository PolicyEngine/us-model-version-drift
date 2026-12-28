"""Makes 1,000 Michigan homes and works out the lawful amount for October 2026 from the printed tables, apart from the model."""
import math, random

# RFT 270 p. 3: highest monthly income for each contribution column, by family size; the second one is the entry limit
TOPS = {1: (1330, 2660, 2990, 3320, 3651, 3981), 2: (1803, 3606, 4012, 4418, 4825, 5231), 3: (2277, 4554, 5036, 5518, 6000, 6482), 4: (2750, 5500, 6058, 6616, 7174, 7732),
        5: (3223, 6446, 7080, 7714, 8349, 8983), 6: (3697, 7394, 8104, 8814, 9523, 10233), 7: (4170, 8340, 8910, 9481, 10051, 10622)}
FEE = (0, 15, 30, 45, 60, 69, 78); CAP = (0, 45, 83, 121, 143, 164, 186)
# RFT 270 pp. 4 to 7: hourly rates, by age (birth to 2 1/2, to 5, 5 and over)
RATE = {"CENTER": {1: (7.15, 5.05, 4.90), 2: (7.55, 5.45, 5.35), 3: (8.40, 6.30, 6.15), 4: (8.75, 6.75, 6.55), 5: (9.60, 7.55, 7.35)},
        "FAMILY_HOME": {1: (5.70, 4.90, 4.80), 2: (6.15, 5.35, 5.20), 3: (7.00, 6.15, 6.00), 4: (7.35, 6.55, 6.45), 5: (8.20, 7.35, 7.25)},
        "LICENSE_EXEMPT": {1: (2.95, 2.95, 2.95), 2: (4.95, 4.40, 4.40)}}


def law(h):
    """BEM 703 pp. 4 and 15-16, BEM 706 pp. 2-3 and 10-12, BEM 710 pp. 1-2, BEM 205 pp. 1-2. A month's amount: 26 pay periods over 12."""
    need = max(math.ceil(2 * w + 10) for w in h["need"])                       # the parent with the most hours, plus 10 of travel
    allowed = next((t for t in (20, 40, 60, 80) if need <= t), 90)
    care = [k for k in h["kids"] if k["care"]]
    share = h["bill"] / len(care) if h["bill"] is not None else None            # a family bill pays for the children in care, equally
    income, size = h["group"]
    column = next((i for i, top in enumerate(TOPS[size]) if income <= top), 6)
    exempt = h["provider"] == "LICENSE_EXEMPT"
    paid = [k for k in care if k["waived"] or income <= TOPS[size][1]]
    owes = [k for k in paid if not k["waived"] and (exempt or h["star"] < 3)]
    fee = min(FEE[column] * len(owes), CAP[column]) / len(owes) if owes else 0
    total = 0
    for k in paid:
        hours = min(2 * k["hours"], allowed) if k["hours"] else allowed
        rate = RATE[h["provider"]][h["level"] if exempt else h["star"]][0 if k["age"] < 2.5 else 1 if k["age"] < 5 else 2]
        pay = rate * (math.floor(hours + 0.5) if exempt else 30 if hours <= 30 else 60 if hours <= 60 else 90)
        bill = (share if share is not None else k["bill"]) / 12
        total += max(min(pay * 26 / 12, bill) - (fee * 26 / 12 if k in owes else 0), 0)
    return round(total, 2)


KINDS = [("family bill, two or three children share it, no hours", 150), ("family bill, child in care, dependent of 18 without care, no hours", 120),
         ("family bill, child in care, disabled student of 18 without care, no hours", 60), ("family bill, hours for each of two children", 80),
         ("family bill, one of two children in care, its hours entered", 50), ("family bill, child in care, sibling of 14 to 17 without care, no hours", 40),
         ("one child, own bill and hours", 180), ("one child, family bill, no hours", 60), ("own bill, dependent of 18 without care", 40), ("foster child and sibling, own bills", 50),
         ("parent on SSI, no ids", 40), ("stepparent on SSI, joint return, ids", 40), ("stepparent on SSI files apart, ids", 30), ("grandparent on SSI, recorded parent lives elsewhere", 30),
         ("another adult on SSI, parent named", 30)]


def make(seed=11530):
    r = random.Random(seed); homes = []
    for number, kind in enumerate(k for k, n in KINDS for _ in range(n)):
        step, grand = "stepparent" in kind, "grandparent" in kind
        couple = step or (not grand and r.random() < 0.5)
        young = lambda: r.choice([0, 1, 1, 3, 4, 4, 5, 6, 8, 11])
        kid = lambda age, care=True, hours=0, bill=None, **k: dict(dict(age=age, care=care, hours=hours, bill=bill, waived=False), **k)
        hours = lambda: r.choice([6, 10, 14, 18, 22, 28, 32, 38, 42, 45]); own = lambda: r.choice([3000, 6000, 9000, 12000, 16000, 20000, 26000])
        pooled = r.choice([6000, 9000, 12000, 15000, 18000, 24000, 30000]) if kind.startswith("family bill") or "family bill" in kind else None
        if "share it" in kind: kids = [kid(young()) for _ in range(r.choice([2, 2, 3]))]
        elif "of 18" in kind and pooled: kids = [kid(young()) for _ in range(r.choice([1, 1, 2]))] + [kid(18, care=False, disabled="disabled" in kind)]
        elif "hours for each" in kind: kids = [kid(young(), hours=hours()) for _ in range(2)]
        elif "one of two" in kind: kids = [kid(young(), hours=hours()), kid(young(), care=False)]
        elif "14 to 17" in kind: kids = [kid(young()), kid(r.randint(14, 17), care=False)]
        elif kind == "one child, own bill and hours": kids = [kid(young(), hours=hours(), bill=own())]
        elif kind == "one child, family bill, no hours": kids = [kid(young())]
        elif "of 18" in kind: kids = [kid(young(), bill=own()), kid(18, care=False)]
        elif "foster" in kind: kids = [kid(r.randint(3, 4), hours=hours(), bill=own(), waived=True, foster=True), kid(young(), hours=hours(), bill=own())]
        else: kids = [kid(young(), hours=r.choice([0, hours()]), bill=own(), waived="another adult" not in kind)]
        wages = [r.randint(1500, 5000)] if not couple else [r.randint(1200, 4000), r.randint(0, 2200)]
        work = [r.choice([10, 20, 30, 40, 40]) for _ in wages]
        adults = [dict(who="grandparent" if grand else "parent", age=r.randint(50, 61) if grand else r.randint(38, 48) if any(k["age"] == 18 for k in kids) else r.randint(25, 45), wage=w, work=h, ssi=False, unit=0, role="HEAD")
                  for w, h in zip(wages, work)]
        if couple: adults[1].update(role="SPOUSE", who="stepparent" if step else "parent")
        if kind.startswith("parent on SSI") or grand: adults[0]["ssi"] = True
        if step: adults[1]["ssi"] = True
        if step and "apart" in kind: adults[1].update(unit=1, role="HEAD")
        need = [a["work"] for a in adults]
        ids = "none"
        if step or "another adult" in kind: ids = "first parent" if step else "parents"
        if grand: ids = "elsewhere"
        if ids == "none" and r.random() < 0.3 and "no ids" not in kind: ids = "parents"
        # BEM 205 pp. 1-2: parents and stepparents, children in care, unmarried siblings under 18. A grandparent isn't in the group.
        group = [sum(wages), len(adults) + sum(k["care"] or k["age"] < 18 for k in kids)] if not grand else [0, 1]
        if "another adult" in kind: adults.append(dict(who="other", age=r.randint(30, 60), wage=0, work=10, ssi=True, unit=1, role="HEAD"))
        provider = r.choice(["CENTER", "CENTER", "FAMILY_HOME", "LICENSE_EXEMPT"])
        h = dict(n=number, kind=kind, adults=adults, kids=kids, bill=pooled, need=need, ids=ids, group=group, provider=provider, star=r.choice([1, 1, 1, 2, 3, 4, 5]), level=r.choice([1, 2]))
        h["law"] = law(h); homes.append(h)
    assert len(homes) == 1000 and sum(h["bill"] is not None and len(h["kids"]) > 1 for h in homes) == 500
    return homes


def situation(homes):
    at = "2026"; months = [f"2026-{m:02d}" for m in range(1, 13)]
    every = lambda v: {m: v for m in months}
    s = {k: {} for k in ("people", "tax_units", "marital_units", "spm_units", "households", "families")}
    for h in homes:
        t = f"h{h['n']}"; names = []; base = 100 * h["n"]
        parents = [i + 1 for i, a in enumerate(h["adults"]) if a["who"] == "parent"]
        for i, a in enumerate(h["adults"]):
            name = f"{t}a{i + 1}"; names.append(name)
            s["people"][name] = {"person_id": {at: base + i + 1}, "age": {at: a["age"]}, "tax_unit_role_input": {at: a["role"]}, "employment_income_before_lsr": {at: a["wage"] * 12},
                                 "weekly_hours_worked_before_lsr": {at: a["work"]}, "receives_ssi": every(a["ssi"]), "immigration_status": {at: "CITIZEN"}}
            s["tax_units"].setdefault(f"{t}t{a['unit']}", {"members": []})["members"].append(name)
            s["marital_units"].setdefault(f"{t}m0" if a["who"] in ("parent", "stepparent") else f"{t}m{i + 1}", {"members": []})["members"].append(name)
        for i, k in enumerate(h["kids"]):
            name = f"{t}k{i + 1}"; names.append(name)
            e = {"person_id": base + 50 + i, "age": k["age"], "tax_unit_role_input": "DEPENDENT", "immigration_status": "CITIZEN", "childcare_hours_per_week": k["hours"], "takes_up_ssi_if_eligible": False}
            if k.get("disabled"): e.update(is_disabled=True, is_in_secondary_school=True)
            if h["bill"] is None and k["bill"] is not None: e["pre_subsidy_childcare_expenses"] = k["bill"]
            if h["ids"] in ("parents", "first parent"): e["parent_1_id"] = base + 1
            if h["ids"] == "parents" and len(parents) > 1: e["parent_2_id"] = base + 2
            if h["ids"] == "elsewhere": e["parent_1_id"] = base + 99
            s["people"][name] = {a: {at: v} for a, v in e.items()}
            s["people"][name].update(mi_ccap_provider_type=every(h["provider"]), mi_ccap_star_rating=every(f"STAR_{h['star']}"), mi_ccap_exempt_level=every(f"LEVEL_{h['level']}"))
            if k.get("foster"): s["people"][name]["is_in_foster_care"] = every(True)
            s["tax_units"][f"{t}t0"]["members"].append(name); s["marital_units"][f"{t}k{i}"] = {"members": [name]}
        s["spm_units"][t] = {"members": names}
        if h["bill"] is not None: s["spm_units"][t]["spm_unit_pre_subsidy_childcare_expenses"] = {at: h["bill"]}
        s["households"][t] = {"members": names, "state_code": {at: "MI"}}; s["families"][t] = {"members": names}
    return s


def named():
    """The homes of the texts. year = the lawful amount for 2026, worked out by hand."""
    a = lambda wage=3000, work=40, **k: dict(dict(who="parent", age=40, wage=wage, work=work, ssi=False, unit=0, role="HEAD"), **k)
    k = lambda age=1, care=True, hours=0, bill=None, **o: dict(dict(age=age, care=care, hours=hours, bill=bill, waived=False), **o)
    two = lambda **o: a(**{**dict(role="SPOUSE", wage=0, work=20), **o})
    rows = [("infant, dependent of 18 without care, family bill $12,000", [a()], [k(), k(18, False)], 12000, "none", [3000, 2], "CENTER", 1, 11610),
            ("the same, bill $16,731", [a()], [k(), k(18, False)], 16731, "none", [3000, 2], "CENTER", 1, 16341),
            ("the same, five stars, bill $22,464", [a()], [k(), k(18, False)], 22464, "none", [3000, 2], "CENTER", 5, 22464),
            ("infant, disabled student of 18 without care, family bill $18,000", [a()], [k(), k(18, False, disabled=True)], 18000, "none", [3000, 2], "CENTER", 1, 16341),
            ("infant and child of 4 share $18,000, no hours", [a()], [k(), k(4)], 18000, "none", [3000, 3], "CENTER", 1, 17220),
            ("infant and child of 4 share $18,000, only the infant's 40 hours entered", [a()], [k(hours=40), k(4)], 18000, "none", [3000, 3], "CENTER", 1, 17220),
            ("infant with its own bill of $12,000, dependent of 18", [a()], [k(bill=12000), k(18, False)], None, "none", [3000, 2], "CENTER", 1, 11610),
            ("couple $10,000, stepparent on SSI, joint return, infant and child of 4, own bills", [a(10000), two(who="stepparent", ssi=True)], [k(bill=30000, waived=True), k(4, bill=30000, waived=True)], None, "first parent", [10000, 4], "CENTER", 1, 28548),
            ("couple $3,000, stepparent on SSI, joint return, child of 4", [a(), two(who="stepparent", ssi=True)], [k(4, bill=30000, waived=True)], None, "first parent", [3000, 3], "CENTER", 1, 11817),
            ("the same, stepparent files apart", [a(), two(who="stepparent", ssi=True, unit=1, role="HEAD")], [k(4, bill=30000, waived=True)], None, "first parent", [3000, 3], "CENTER", 1, 11817),
            ("couple $10,000, stepparent on SSI, joint return, infant", [a(10000), two(who="stepparent", ssi=True)], [k(bill=30000, waived=True)], None, "first parent", [10000, 3], "CENTER", 1, 16731),
            ("grandparent on SSI, 15 hours of work, child of 4 with 18 hours a week, parent elsewhere", [a(1000, 15, who="grandparent", age=60, ssi=True)], [k(4, hours=18, bill=20000, waived=True)], None, "elsewhere", [0, 1], "CENTER", 1, 7878),
            ("couple $10,000, spouse on SSI files apart, no parent ids, infant", [a(10000), two(who="stepparent", ssi=True, unit=1, role="HEAD")], [k(bill=30000, waived=True)], None, "none", [10000, 3], "CENTER", 1, 16731),
            ("grandparent with $3,000 on SSI, 15 hours of work, child of 4 with 18 hours a week, parent elsewhere", [a(3000, 15, who="grandparent", age=60, ssi=True)], [k(4, hours=18, bill=20000, waived=True)], None, "elsewhere", [0, 1], "CENTER", 1, 7878),
            ("parent $3,000, another adult on SSI in the home, infant's parent named", [a(), a(0, 10, who="other", ssi=True, unit=1)], [k(bill=30000)], None, "parents", [3000, 2], "CENTER", 1, 16341),
            ("infant, five stars, 15 hours a week, own bill $23,544", [a()], [k(hours=15, bill=23544)], None, "none", [3000, 2], "CENTER", 5, 7488),
            ("couple $3,000 and $1,000, infant in care, child of 4 without, own bill $30,000", [a(3000), two(wage=1000)], [k(bill=30000), k(4, False)], None, "none", [4000, 4], "CENTER", 1, 16341),
            ("couple $10,000, infant in care, foster child without care, own bill $30,000", [a(10000), two()], [k(bill=30000), k(4, False, foster=True)], None, "none", [10000, 4], "CENTER", 1, 0),
            ("couple $10,000, infant and foster child of 4 in care, own bills", [a(10000), two()], [k(bill=30000), k(4, bill=30000, waived=True, foster=True)], None, "none", [10000, 4], "CENTER", 1, 11817)]
    out = []
    for i, (kind, adults, kids, bill, ids, group, provider, star, year) in enumerate(rows):
        h = dict(n=9000 + i, kind=kind, adults=adults, kids=kids, bill=bill, need=[x["work"] for x in adults if x["who"] != "other"], ids=ids, group=group, provider=provider, star=star, level=1)
        h["law"] = law(h); h["year"] = year; out.append(h)
    return out
