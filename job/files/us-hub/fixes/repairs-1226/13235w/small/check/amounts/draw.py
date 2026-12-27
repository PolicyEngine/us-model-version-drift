"""Made-up households with employee tips, 2025 to 2028, and what 26 U.S.C. 224 allows. Knows nothing of the model's code."""
import random

LISTED = [102, 105, 107, 108, 109, 110, 301, 303, 806, 809, 810]
# Share of employees in industries outside the excluded fields that O*NET names (103: all outside health care and social assistance).
SHARE = {101: .79, 102: .92, 103: .35, 104: .83, 105: .906, 106: .834, 107: .87, 108: .86, 109: .93, 110: .86, 301: .86, 302: .74, 303: .94,
         304: .83, 401: .45, 402: .49, 403: .74, 404: .76, 405: .71, 406: .61, 407: .83, 408: .65, 409: .67, 801: .71, 802: .87, 803: .76,
         804: .65, 805: .61, 806: .96, 807: .39, 808: .78, 809: .89, 810: .91, 206: .10, 603: .90}
cents = lambda x: round(x + 1e-9, 2)


def money(r, low, high):
    return cents(r.uniform(low, high)) if r.random() < .5 else float(r.randint(int(low), int(high)))


def worker(r, kind):
    """What really happened, for one worker."""
    code = r.choice(list(SHARE)) if r.random() < .6 else r.choice(LISTED)
    p = dict(code=code, consulting=0.0, driving=0.0, jobs=[], drive_tips=0.0, consult_tips=0.0, split=True, kind=kind)
    employers = 2 if kind == "two employers" else 1
    room = r.choice([(20_000, 60_000), (60_000, 130_000)])
    p["wages"] = money(r, *room)
    left = min(p["wages"] / 2, 32_000)
    for _ in range(employers):
        t = money(r, 50, max(100, left / employers))
        p["jobs"].append((t, r.random() < SHARE[code]))
    if kind != "no consulting":
        p["consulting"] = money(r, 50, 24_000) if r.random() < .9 else -money(r, 50, 4_000)
    if kind == "own tips too":
        p["consult_tips"] = money(r, 20, 900)
    if kind == "driving too":
        p["driving"] = money(r, 500, 20_000) if r.random() < .8 else -money(r, 100, 3_000)
        p["drive_tips"] = money(r, 20, 6_000)
    if kind == "split left out":
        p["split"] = False
    return p


def se_deduction(p):
    base = .9235 * (p["consulting"] + p["driving"])
    return .0765 * base if base >= 400 else 0.0


def personal(p):
    """(eligible job tips, eligible business tips) under 224(c) and (d)(2)(B)."""
    job = sum(t for t, good in p["jobs"] if good)
    gains = max(0, p["driving"]) + max(0, p["consulting"])
    share = se_deduction(p) * max(0, p["driving"]) / gains if gains else 0
    return job, min(p["drive_tips"], max(0, p["driving"] - share))


def law(home):
    agi = sum(p["wages"] + p["consulting"] + p["driving"] - se_deduction(p) for p in home["people"])
    tips = sum(sum(personal(p)) for p in home["people"])
    start = 300_000 if home["status"] == "JOINT" else 150_000
    off = 100 * int(max(0, agi - start) // 1_000)
    return 0.0 if home["status"] == "SEPARATE" else max(0.0, min(25_000, tips) - off)


KINDS = ["job and consulting"] * 9 + ["two employers"] * 2 + ["own tips too"] * 2 + ["driving too"] * 2 + ["split left out"] * 2 + ["no consulting"] * 3


def homes(year, n):
    r = random.Random(f"reader-{year}")
    out = []
    for i in range(n):
        status = r.choices(["SINGLE", "JOINT", "HEAD_OF_HOUSEHOLD", "SEPARATE"], [50, 32, 15, 3])[0]
        people = [worker(r, r.choice(KINDS))]
        if status == "JOINT" and r.random() < .6:
            people.append(worker(r, r.choice(KINDS)))
        elif status == "JOINT":
            people.append(dict(code=0, consulting=0.0, driving=0.0, jobs=[], drive_tips=0.0, consult_tips=0.0, split=True, kind="no tips", wages=money(r, 0, 90_000)))
        child = r.randint(0, 16) if status == "HEAD_OF_HOUSEHOLD" or r.random() < .25 else None
        out.append(dict(status=status, people=people, child=child, age=[r.randint(20, 64) for _ in people]))
    return out


def entries(p, year, settled, has_new_input):
    """What a user enters. settled: also the entries that say who paid the tips."""
    y = str(year)
    job, business = personal(p)
    e = {"employment_income": p["wages"], "treasury_tipped_occupation_code": p["code"]}
    if p["consulting"]:
        e["sstb_self_employment_income"] = p["consulting"]
    if p["driving"]:
        e["self_employment_income"] = p["driving"]
    if settled:
        e["tip_income"] = cents(job + p["drive_tips"])
        e["self_employment_tip_income"] = p["drive_tips"]
        e["reported_qualified_business_tips"] = business
        e["tip_income_deduction_occupation_requirement_met"] = bool(job + business > 0)
    else:
        e["tip_income"] = cents(sum(t for t, _ in p["jobs"]) + p["drive_tips"] + p["consult_tips"])
        if p["split"]:
            e["self_employment_tip_income"] = cents(p["drive_tips"] + p["consult_tips"])
    if not has_new_input:
        e.pop("reported_qualified_business_tips", None)
    return {name: {y: value} for name, value in e.items()}


def situation(homes, year, settled, has_new_input):
    y = str(year)
    s = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
    for i, home in enumerate(homes):
        members = []
        for j, p in enumerate(home["people"]):
            name = f"a{i}_{j}"
            s["people"][name] = {"age": {y: home["age"][j]}, **(p["raw"] if "raw" in p else entries(p, year, settled, has_new_input))}
            members.append(name)
        s["marital_units"][f"m{i}"] = {"members": list(members)}
        if home["child"] is not None:
            s["people"][f"c{i}"] = {"age": {y: home["child"]}, "is_tax_unit_dependent": {y: True}}
            s["marital_units"][f"k{i}"] = {"members": [f"c{i}"]}
            members.append(f"c{i}")
        s["tax_units"][f"t{i}"] = {"members": list(members), "filing_status": {y: home["status"]}}
        for unit in ("families", "spm_units"):
            s[unit][f"{unit[0]}{i}"] = {"members": list(members)}
        s["households"][f"h{i}"] = {"members": list(members), "state_code": {y: "TX"}}
    return s


def sweep(year):
    """One waiter with $25,000 of job tips: which entries give the largest cut of federal tax?"""
    y, out = str(year), []
    for status in ("SINGLE", "JOINT", "HEAD_OF_HOUSEHOLD"):
        plan = [(25_000, p, g) for p in range(100_000, 560_000, 2_000) for g in (0, 25_000)]
        plan += [(w, 100, g) for w in range(26_000, 330_000, 2_000) for g in (0, 12_500, 25_000, 50_000)] + [(64_020, 100, 25_000), (25_000, 219_000, 0)]
        for wages, profit, gains in plan:
            raw = {"employment_income": {y: wages}, "sstb_self_employment_income": {y: profit}, "tip_income": {y: 25_000}, "self_employment_tip_income": {y: 0},
                   "treasury_tipped_occupation_code": {y: 102}, "long_term_capital_gains": {y: gains}}
            people = [dict(raw=raw)] + ([dict(raw={"employment_income": {y: 0}})] if status == "JOINT" else [])
            out.append(dict(status=status, people=people, child=8 if status == "HEAD_OF_HOUSEHOLD" else None, age=[40] * len(people), at=(status, wages, profit, gains)))
    return out
