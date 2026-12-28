"""Makes the 1,500 homes and works out the lawful yearly amount from the printed tables, apart from the model."""
import random

LIMIT = [3632, 4749, 5867, 6985, 8102, 9220, 9429, 9639]
TOPS = [[1198, 1377, 1557, 1737, 1916, 2096, 2276, 2455, 2755, 3632], [1621, 1864, 2107, 2350, 2593, 2836, 3079, 3323, 3728, 4749],
        [2045, 2351, 2658, 2965, 3272, 3578, 3885, 4192, 4703, 5867], [2468, 2838, 3208, 3578, 3948, 4319, 4689, 5059, 5676, 6985],
        [2891, 3324, 3758, 4191, 4625, 5059, 5492, 5926, 6649, 8102], [3315, 3812, 4309, 4806, 5304, 5801, 6298, 6795, 7624, 9220],
        [3738, 4298, 4859, 5420, 5980, 6541, 7102, 7662, 8597, 9429], [4161, 4785, 5409, 6033, 6657, 7281, 7905, 8530, 9570, 9639]]
FPG = {2022: (15630, 5430), 2023: (16770, 5910), 2024: (17310, 6190), 2025: (17990, 6330), 2026: (18360, 6530)}
CAP = {"REGISTERED_FAMILY": 600, "LICENSED_CENTER_OR_GROUP_HOME": 795}


def law(year, size, income, provider, bill, part_time=False):
    # 17-798.3-15(1)(B) and Exhibit I: with two caretakers the overlapping hours count. Ten hours a week are part-time care, $334 in a registered home.
    total = 0; cap = 334 if part_time and provider == "REGISTERED_FAMILY" else CAP[provider]
    for month in range(1, 13):
        if income > LIMIT[size - 1]:
            continue
        fee = income * next(i for i, top in enumerate(TOPS[size - 1]) if income <= top) / 100
        first, more = FPG[year]
        if (year, month) >= (2024, 10) and income * 12 <= first + more * (size - 1):
            fee = 0
        if provider != "REGISTERED_FAMILY":
            fee = max(fee - 100, 0)
        total += max(min(bill, cap) - fee, 0)
    return round(total, 2)


OTHERS = [("dependent grandparent", 140), ("dependent student", 100), ("dependent relative with a job", 40), ("grandparent files alone, no work", 40),
          ("grown child files alone, works", 60), ("relative files alone, works", 50), ("unmarried second parent files alone, works", 70)]


def make(n=1500, seed=11603):
    r = random.Random(seed)
    kinds = ["one parent"] * 500 + ["couple"] * 500 + [k for k, c in OTHERS for _ in range(c)]
    assert len(kinds) == n
    homes = []
    for number, kind in enumerate(kinds):
        year = r.choice(sorted(FPG))
        couple = kind == "couple" or (kind not in ("one parent", OTHERS[-1][0]) and r.random() < 0.45)
        kids = r.choice([1, 1, 2, 2, 3])
        wages = [r.randint(1500, 5200)] if not couple else [r.randint(1200, 3600), r.randint(600, 2800)]
        age = r.randint(24, 40) if "grown" not in kind and "student" not in kind else r.randint(40, 48)
        people = [dict(id=1, who="parent", age=age, role="HEAD", unit=0, wage=wages[0], own=kids, p1=0, p2=0)]
        if couple:
            people.append(dict(id=2, who="parent", age=age + r.randint(-3, 3), role="SPOUSE", unit=0, wage=wages[1], own=kids, p1=0, p2=0))
        other = None
        if kind not in ("one parent", "couple"):
            alone = "alone" in kind
            other = dict(id=9, who=kind, role="HEAD" if alone else "DEPENDENT", unit=1 if alone else 0, wage=0, own=0, p1=0, p2=0)
            if "grandparent" in kind:
                other.update(age=r.randint(66, 80), ss=r.randint(800, 2200), own=1); people[0]["p1"] = 9
            elif "student" in kind:
                other.update(age=r.randint(18, 22), wage=r.randint(100, 900), student=True, p1=1, p2=2 if couple else 0)
                for p in people: p["own"] += 1
            elif "grown" in kind:
                other.update(age=r.randint(20, 25), wage=r.randint(900, 3200), p1=1, p2=2 if couple else 0)
                for p in people: p["own"] += 1
            elif "relative" in kind:
                other.update(age=r.randint(26, 60), wage=r.randint(200, 420) if not alone else r.randint(900, 3200))
            else:
                other.update(age=age + r.randint(-4, 4), wage=r.randint(900, 3600), own=kids)
        second = 2 if couple else 9 if kind == OTHERS[-1][0] else 0
        for k in range(kids):
            people.append(dict(id=20 + k, who="child", age=r.randint(3, 5) if k == 0 else r.randint(6, 15), role="DEPENDENT", unit=0, wage=0, own=0, p1=1, p2=second, care=k == 0))
        if other: people.append(other)
        entry = r.choices(["nothing", "parent ids", "own children"], [60, 25, 15])[0]
        provider = r.choice(sorted(CAP)); bill = r.choice([500, 600, 700, 800, 900, 1000])
        members = [p for p in people if p["who"] in ("parent", "child") or p is other and kind == OTHERS[-1][0]]
        income = sum(p["wage"] for p in members)
        homes.append(dict(n=number, kind=kind, year=year, couple=couple, entry=entry, provider=provider, bill=bill, people=people,
                          size=len(members), income=income, law=law(year, len(members), income, provider, bill, any(0 < p["wage"] < 900 for p in members))))
    return homes


def situation(homes, year):
    at = str(year)
    s = {k: {} for k in ("people", "tax_units", "marital_units", "spm_units", "households", "families")}
    for h in homes:
        t = f"h{h['n']}"; names = []
        for p in h["people"]:
            name = f"{t}p{p['id']}"; names.append(name)
            e = {"age": p["age"], "tax_unit_role_input": p["role"], "employment_income_before_lsr": p["wage"] * 12, "weekly_hours_worked_before_lsr": (30 if p["wage"] >= 900 else 10) if p["wage"] else 0,
                 "social_security_retirement": p.get("ss", 0) * 12, "is_full_time_student": bool(p.get("student")), "immigration_status": "CITIZEN"}
            if h["entry"] == "parent ids": e.update(parent_1_id=p["p1"] + 100 * h["n"] if p["p1"] else 0, parent_2_id=p["p2"] + 100 * h["n"] if p["p2"] else 0)
            if h["entry"] == "own children": e["own_children_in_household"] = p["own"]
            e["person_id"] = p["id"] + 100 * h["n"]
            if p.get("care"): e.update(is_in_k12_school=False, childcare_hours_per_week=30)
            s["people"][name] = {k: {at: v} for k, v in e.items()}
            if p.get("care"): s["people"][name]["hi_ccap_provider_category"] = {f"{year}-{m:02d}": h["provider"] for m in range(1, 13)}
            s["tax_units"].setdefault(f"{t}t{p['unit']}", {"members": []})["members"].append(name)
            s["marital_units"].setdefault(f"{t}m0" if p["who"] == "parent" else f"{t}m{p['id']}", {"members": []})["members"].append(name)
        s["spm_units"][t] = {"members": names, "spm_unit_pre_subsidy_childcare_expenses": {at: h["bill"] * 12}, "takes_up_tanf_if_eligible": {at: False}}
        s["households"][t] = {"members": names, "state_code": {at: "HI"}, "is_homeless": {at: "homeless" in h["kind"]}}
        s["families"][t] = {"members": names}
    return s


def named():
    """The homes of the new test cases and of the texts, all 2026 unless the row says so, registered care at $600."""
    par = lambda w, **k: dict(id=1, who="parent", age=35, role="HEAD", unit=0, wage=w, own=0, p1=0, p2=0, **k)
    kid = lambda i=20, age=4, **k: dict(dict(id=i, who="child", age=age, role="DEPENDENT", unit=0, wage=0, own=0, p1=0, p2=0, care=i == 20), **k)
    dep = lambda age, **k: dict(dict(id=9, who="other", age=age, role="DEPENDENT", unit=0, wage=0, own=0, p1=0, p2=0), **k)
    lone = lambda age, wage=0, **k: dict(dict(id=9, who="other", age=age, role="HEAD", unit=1, wage=wage, own=0, p1=0, p2=0), **k)
    two = lambda w: dict(id=2, who="parent", age=34, role="SPOUSE", unit=0, wage=w, own=0, p1=0, p2=0)
    rows = [("parent 3,500, dependent grandparent 1,500 Social Security", 2026, "nothing", [par(3500), kid(), dep(70, ss=1500)], 2, 3500),
            ("parent 4,500, dependent student of 19 with 300", 2026, "nothing", [par(4500), kid(), dep(19, wage=300, student=True)], 2, 4500),
            ("parent 4,500, dependent student of 20 with 300", 2022, "nothing", [par(4500), kid(), dep(20, wage=300, student=True)], 2, 4500),
            ("parent 2,500, dependent grandparent 1,200 Social Security", 2026, "nothing", [par(2500), kid(), dep(70, ss=1200)], 2, 2500),
            ("parent 3,000", 2026, "nothing", [par(3000), kid()], 2, 3000), ("parent 4,800", 2026, "nothing", [par(4800), kid()], 2, 4800),
            ("parent 3,000, homeless (law 7,200)", 2026, "nothing", [par(3000), kid()], 2, 3000),
            ("parent 2,000, dependent adult 500", 2026, "nothing", [par(2000), kid(), dep(30, wage=500)], 2, 2000),
            ("parent 4,680, dependent student of 20 with 585", 2025, "nothing", [par(4680), kid(), dep(20, wage=585, student=True)], 2, 4680),
            ("couple 2,000 and 2,000", 2026, "nothing", [par(2000), two(2000), kid()], 3, 4000),
            ("parent 4,500, two children", 2026, "nothing", [par(4500), kid(), kid(21, 8)], 3, 4500),
            ("parent 3,500, aunt files alone 2,000, child's parent named", 2026, "parent ids", [par(3500), kid(p1=1), lone(38, 2000)], 2, 3500),
            ("parent 3,500, aunt files alone 2,000, nothing entered", 2026, "nothing", [par(3500), kid(), lone(38, 2000)], 2, 3500),
            ("parent 2,000, unmarried second parent files alone 2,000", 2026, "nothing", [par(2000), kid(), lone(36, 2000)], 3, 4000),
            ("couple 2,000 and 2,000, grown son files alone 1,500", 2026, "nothing", [par(2000), two(2000), kid(), lone(22, 1500)], 3, 4000),
            ("couple 2,000 and 2,000, grandparent files alone, 1,500 Social Security, no work", 2026, "nothing", [par(2000), two(2000), kid(), lone(70, ss=1500)], 3, 4000),
            ("parent 3,500, grandparent files alone, 1,500 Social Security, no work", 2026, "nothing", [par(3500), kid(), lone(70, ss=1500)], 2, 3500),
            ("grandparent 3,000, dependent mother of 20 with 1,000, named", 2026, "parent ids", [par(3000), kid(p1=9), dep(20, wage=1000)], 3, 4000),
            ("grandparent 1,000, dependent mother of 20 with 3,500, nothing entered", 2026, "nothing", [par(1000), kid(), dep(20, wage=3500)], 3, 4500)]
    return [dict(n=9000 + i, kind=k, year=y, couple=False, entry=e, provider="REGISTERED_FAMILY", bill=600, people=p, size=z, income=c, law=law(y, z, c, "REGISTERED_FAMILY", 600)) for i, (k, y, e, p, z, c) in enumerate(rows)]
