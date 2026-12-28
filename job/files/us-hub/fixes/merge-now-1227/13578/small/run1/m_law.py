"""Hand rule: 42 CFR 435.603(d) and (f) and 26 USC 6012 for the homes of m_homes.py. Imports nothing of the model."""
STANDARD = {2025: (15750, 31500), 2026: (16100, 32200)}
FLOOR, ADD = 1350, 450   # both years


def files(h):
    """Which units expect to file: as entered or told to Medicaid; else wages at zero don't call for a return, and $26,000 or more do."""
    p, f = h["people"], h["f"]
    out = {}
    for u in {q["unit"] for q in p}:
        pay = sum(q["wages"] for q in p if q["unit"] == u and q["role"] != "DEPENDENT")
        assert f and f["entered"] or pay == 0 or pay >= 26000, h
        out[u] = f["files"][u] or f["says"][u] if f else pay > 0
    return out


def must_file(h, i):
    p, y = h["people"], h["year"]; q = p[i]; single, joint = STANDARD[y]
    if q["role"] != "DEPENDENT":
        return True
    s = q["spouse"]
    if s is not None:   # both are listed on somebody's return
        if y == 2026:
            return True   # 6012(a)(1)(A): somebody else can claim the spouse
        wages, gross = q["wages"] + p[s]["wages"], q["wages"] + p[s]["wages"] + q["interest"] + p[s]["interest"]
        over = gross > min(joint, max(FLOOR, wages + ADD)) or max(q["interest"], p[s]["interest"]) > FLOOR
        return over and q["wages"] + q["interest"] > 0
    return q["interest"] > FLOOR or q["wages"] + q["interest"] > min(single, max(FLOOR, q["wages"] + ADD))


def law(h):
    """(size, income) for each person; None where a spouse under 19 has a parent who doesn't file, but must file themselves."""
    p, f = h["people"], files(h); N = range(len(p))
    must = [must_file(h, i) for i in N]
    money = [q["wages"] + q["interest"] for q in p]
    claimed = [q["role"] == "DEPENDENT" and f[q["unit"]] for q in p]
    unit = lambda u: {i for i in N if p[i]["unit"] == u}
    filers = lambda u: {i for i in unit(u) if p[i]["role"] != "DEPENDENT"}
    mate = lambda i: set() if p[i]["spouse"] is None else {p[i]["spouse"]}
    child = lambda i: p[i]["age"] < 19

    def rule_3(i):
        out = {i} | mate(i) | {j for j in N if i in p[j]["parents"] and child(j)}
        if child(i):
            out |= set(p[i]["parents"]) | {j for j in N if child(j) and set(p[j]["parents"]) & set(p[i]["parents"])}
        return out

    def household(i):
        u = p[i]["unit"]
        if p[i]["role"] != "DEPENDENT":
            return unit(u) | mate(i) if f[u] else rule_3(i)
        if not claimed[i]:
            return rule_3(i)
        parents = set(p[i]["parents"])
        if not parents & filers(u):   # (f)(2)(i)
            return rule_3(i)
        if child(i) and len(parents) == 2 and not parents <= filers(u):   # (f)(2)(ii)
            return rule_3(i)
        return unit(u) | mate(i)

    homes = [household(i) for i in N]
    out = []
    for i in N:
        total = 0
        for j in homes[i]:
            if not must[j] and any(j in homes[q] for q in p[j]["parents"]):
                continue   # (d)(2)(i)
            taxpayer = p[j]["unit"] if claimed[j] else None
            if j != i and not must[j] and taxpayer is not None and not set(p[j]["parents"]) & filers(taxpayer) and i in unit(taxpayer) and (p[i]["role"] != "DEPENDENT" or set(p[i]["parents"]) & filers(taxpayer)):
                continue   # (d)(2)(ii)
            total += money[j]
        unclear = p[i]["role"] == "DEPENDENT" and p[i]["spouse"] is not None and not claimed[i] and child(i) and must[i]
        out.append(None if unclear else (len(homes[i]), max(0, total)))
    return out
