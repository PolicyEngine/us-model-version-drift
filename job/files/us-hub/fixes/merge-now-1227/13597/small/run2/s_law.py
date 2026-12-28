"""Hand rule: 42 CFR 435.4, 435.110, 435.119, 435.603(f), ARM 37.82.701 and HAR 17-1717-10 for the homes of s_homes.py. Imports nothing of the model.
Taken as a fact from outside: which returns are expected to be filed (files)."""
import s_homes as K


def households(p, files):
    N = range(len(p))
    child = lambda i: p[i]["age"] < 19
    unit = lambda u: {i for i in N if p[i]["unit"] == u}
    filers = lambda u: {i for i in unit(u) if p[i]["role"] != "DEPENDENT"}

    def rule_3(i):
        out = {i} | ({p[i]["spouse"]} - {None}) | {j for j in N if i in p[j]["parents"] and child(j)}
        if child(i):
            out |= set(p[i]["parents"]) | {j for j in N if child(j) and set(p[j]["parents"]) & set(p[i]["parents"])}
        return out

    out = []
    for i in N:
        u, parents = p[i]["unit"], set(p[i]["parents"])
        if not files[u]:
            out.append(rule_3(i))
        elif p[i]["role"] != "DEPENDENT":
            out.append(unit(u) | ({p[i]["spouse"]} - {None}))
        elif not parents & filers(u) or child(i) and len(parents) == 2 and not parents <= filers(u):
            out.append(rule_3(i))
        else:
            out.append(unit(u))
    return out


def law(h, files):
    """For each person: (in the parent group by relationship and child, covered by Medicaid or CHIP). None where this rule leaves it open."""
    p, s, y = h["people"], h["state"], h["year"]; N = range(len(p))
    homes = households(p, files)
    level = [sum(p[j]["wages"] for j in homes[i]) / K.line(s, y, len(homes[i])) for i in N]
    medicaid, any_cover = {}, {}
    for i in N:
        if p[i]["age"] >= 19:
            continue
        top, chip = {"MT": (1.48, 2.66), "OH": (1.61, 2.11), "HI": (1.38, 3.13)}[s]
        if not p[i]["legal"]:
            medicaid[i] = any_cover[i] = False
        else:
            near = lambda x: abs(level[i] - x) < 0.02
            medicaid[i] = None if near(top) or s == "HI" and top < level[i] < chip + 0.02 else level[i] < top
            any_cover[i] = None if near(chip) else level[i] < chip
    out = []
    for i in N:
        if p[i]["age"] < 19:
            out.append((False, any_cover[i])); continue
        if p[i]["role"] == "DEPENDENT":
            out.append((None, None)); continue   # a grown dependent with a child of their own is left open
        mate = p[i]["spouse"]
        # A caretaker relative lives with the child and is its parent, that parent's spouse, or the relative who claims it.
        care = [j for j in medicaid if {i, mate} & set(p[j]["parents"]) or p[j]["unit"] == p[i]["unit"]]
        kept = [medicaid[j] for j in care] if s in ("MT", "HI") else [True for j in care]
        group = True if True in kept else None if None in kept else False
        poor = level[i] <= K.PARENT.get(s, 0.95)
        edge = abs(level[i] - K.PARENT.get(s, 0.95)) < 0.002 or abs(level[i] - 1.38) < 0.002
        has_adult_group = s != "MT" or y >= 2016
        gaps = [any_cover[j] for j in care]
        other = has_adult_group and level[i] < 1.38 and False not in gaps
        if edge or group is None and poor and not other or None in gaps and has_adult_group and level[i] < 1.38 and not (group and poor):
            covered = None
        else:
            covered = bool(group and poor or other)
        out.append((group, covered))
    return out
