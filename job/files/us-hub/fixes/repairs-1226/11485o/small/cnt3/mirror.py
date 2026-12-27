"""The Florida formulas in plain Python, for a first look at all families before a run. main, listed and new follow the code of the three versions."""
import json, pathlib, sys
STD = {1: 180, 2: 241, 3: 303, 4: 364, 5: 426, 6: 487, 7: 549}
YOUNGEST = 13
NEW = ("new", "now", "twins", "claim", "mark", "marks", "literal", "support")


RULES = {"support", "role", "families"}  # switched on in "twins"
WHY = {}
FORCE = [None]  # True or False: what the helper says, instead of the rules here


def model(F, version, dep_entered, mu, month=4, rules=None):
    P, names = F["people"], list(F["people"])
    dep_flag = {}
    unit = {n: next(tuple(r) for r in F["returns"] if n in r) for n in names}
    yage = {n: P[n]["age"] if P[n]["march"] is None else P[n]["march"] for n in names}
    mage = {n: P[n]["age"] for n in names}
    last = {n: P[n]["age"] if P[n]["march"] is None else P[n]["march"] for n in names}
    entered = {n: P[n]["march"] is not None for n in names}
    st = {n: P[n]["student"] for n in names}
    ssi = {n: P[n]["ssi"] for n in names}
    # roles
    head, spouse = {}, {}
    pair = {n: P[n]["spouse"] if mu else None for n in names}
    for r in F["returns"]:
        d = [] if not dep_entered else (F["dep"] if F["dep"] is not None else [m for m in r[1:] if m != P[r[0]]["spouse"]])
        adults = [n for n in r if yage[n] >= 18]
        cand = [n for n in adults if n not in d] or adults
        two = [n for n in cand if pair[n] in cand]
        pool = two or cand
        h = max(pool, key=lambda n: (yage[n], -r.index(n))) if pool else None
        rest = [n for n in cand if n != h]
        if h and pair[h] in rest:
            s = pair[h]
        else:
            rest = [n for n in rest if not ((yage[n] < (24 if st[n] else 19) and yage[n] < yage[h]) or P[n]["disabled"])]
            s = max(rest, key=lambda n: yage[n]) if rest else None
        for n in r:
            head[n], spouse[n] = n == h, n == s
            dep_flag[n] = (n in d) if dep_entered else n not in (h, s)
        if not mu and h and s:
            pair[h], pair[s] = s, h
    married = {n: pair[n] is not None for n in names}
    style = F["entry"]
    only = style[4:].split("+") if style.startswith("ids:") else None
    link = {n: ([q for q in (P[n]["parents"][:1] if style == "ids1" else P[n]["parents"])] if style.startswith("ids") and (only is None or n in only) else []) for n in names}
    own = {n: sum(n in P[c]["parents"] for c in names) for n in names}
    parent = {n: any(n in link[c] for c in names) or (own[n] > 0 and (style == "marks" or style == "mark:" + n)) for n in names}
    limit = {n: 19 if st[n] else 18 for n in names}
    under = {n: mage[n] < limit[n] for n in names}
    if version == "main":
        minor = under
    else:
        minor = {n: (under[n] or (last[n] < limit[n] and P[n]["day"] != 1 and not married[n])) and not (married[n] and st[n]) for n in names}
    m = dict(minor)
    if version != "main":
        for n in names:
            files = version in NEW and head[n] and any(minor[x] for x in unit[n] if x != n)
            if (parent[n] or files) and mage[n] >= limit[n]:
                m[n] = False
    other_payee = any(not m[n] for n in names)
    oldest = max(names, key=lambda n: yage[n])
    payee = {}
    for n in names:
        in_tax = any(m[x] for x in unit[n] if x != n)
        lives = any(m[x] for x in names if x != n)
        ok = parent[n] or (n == oldest and not other_payee and len(names) > 1) or (head[n] and yage[n] >= 18 and in_tax)
        if version != "main":
            ok = ok or (not m[n] and lives and sum(not m[x] for x in names) == 1) or (married[n] and st[n] and (in_tax or not lives))
        payee[n] = ok and not (m[n] and other_payee)
    def lives_with_parent(n, years):
        filer = max((yage[x] for x in unit[n] if head[x]), default=0)
        return bool(link[n]) or (dep_flag[n] and any(minor[x] for x in unit[n]) and filer - yage[n] >= years)
    def akin(x, c):  # a parent id shows that x is a relative of c, not the parent
        return x not in link[c] and any(m != x and (x in link[m] or m in link[x] or set(link[x]) & set(link[m])) for m in link[c])
    if version == "twins":
        ids_show = lambda n, kids: bool(link[n]) and bool(kids) and all(akin(n, c) for c in kids if c != n)
    else:
        ids_show = lambda n, kids: bool(link[n]) and all(link[c] for c in kids if c != n)
    in_unit = {n: True for n in names}
    if version != "main":
        for n in names:
            out = mage[n] < 20 and st[n] and not payee[n] and not minor[n] and any(minor.values()) and not married[n]
            if version == "listed":
                out = out and lives_with_parent(n, 0)
            else:
                kids = [c for c in names if minor[c]]
                can = any(yage[n] - yage[c] >= YOUNGEST for c in kids) and not ids_show(n, kids)
                out = out and lives_with_parent(n, 18) and not can
            in_unit[n] = not ssi[n] and not out
    if version in NEW[1:]:
        kids = [c for c in names if minor[c]]
        linked = {n: sum(n in link[c] for c in kids) for n in names}
        entered_own = {n: own[n] if style == "marks" or style == "mark:" + n else 0 for n in names}
        count = {n: max(entered_own[n], linked[n]) for n in names}
        def kin(x, c):
            return x not in link[c] and any(m != x and (x in link[m] or m in link[x] or set(link[x]) & set(link[m])) for m in link[c])
        def grown_parent(m):
            can = any(yage[m] - yage[c] >= YOUNGEST for c in kids) and not ids_show(m, kids)
            told = linked[m] >= len(kids) if version == "claim" else count[m] >= len(kids)
            if version == "literal": told = all(yage[m] - yage[c] >= YOUNGEST for c in kids)
            if version == "support": told = told or (P[m]["support"] > 0 and all(yage[m] - yage[c] >= YOUNGEST for c in kids))
            return bool(kids) and not minor[m] and told and can and lives_with_parent(m, 18)
        for x in names:
            if minor[x] or not kids or linked[x]: continue
            by_ids = all(kin(x, c) for c in kids)
            grown = [m for m in unit[x] if m != x and grown_parent(m)]
            by_return = (head[x] or spouse[x]) and grown and yage[x] - max(yage[m] for m in grown) >= 18 and (entered_own[x] <= len(grown) if version != "mark" else entered_own[x] == 0)
            if version in ("now", "twins"): by_return = False
            if by_ids or by_return: in_unit[x] = False
    if version == "twins" and not all(in_unit.values()):
        on = RULES if rules is None else rules
        kids = [c for c in names if minor[c]]
        gone = [n for n in names if not in_unit[n]]
        s19 = {n: st[n] and mage[n] < 20 and not minor[n] for n in names}
        counted = {n: P[n]["benefits"] + P[n]["support"] + (0 if mage[n] < 20 and st[n] and not payee[n] else P[n]["wages"]) for n in names}
        linked = {n: sum(n in link[c] for c in kids) for n in names}
        wed = {n: married[n] and st[n] for n in names}
        why = set()
        child = {n: (minor[n] or s19[n]) and not payee[n] for n in names}
        stay = {n: child[n] and in_unit[n] for n in names}
        out = {n: child[n] and (not in_unit[n] or not minor[n]) for n in names}
        can = {n: any(yage[n] - yage[c] >= YOUNGEST for c in kids) and not ids_show(n, kids) for n in names}
        adults = [n for n in names if not minor[n] and (in_unit[n] or ssi[n])]
        oldest_age = max(yage.values())
        for i in names:  # support that can be for somebody who stays and for somebody who leaves
            if not P[i]["support"]: continue
            if not parent[i] and (minor[i] and not can[i] or not minor[i] and ids_show(i, kids)): continue
            grown = not minor[i] and not s19[i] and ssi[i] and oldest_age - yage[i] >= YOUNGEST and not parent[i]
            unnamed = max((yage[q] for q in names if not linked[q]), default=-1)
            beside = lambda x: not minor[x] and parent[x] and (link[x] or unnamed - yage[x] >= YOUNGEST)
            other_stays = any(x != i and not ssi[x] and in_unit[x] and beside(x) for x in names)
            a0 = sum(stay[x] for x in names if x != i) or (stay[i] and not parent[i])
            a = a0 or other_stays
            b0 = sum(out[x] for x in names if x != i) or (out[i] and not parent[i]) or grown
            gone_child = any(i in link[x] and not in_unit[x] and not minor[x] and not s19[x] and not ssi[x] for x in names)
            b = b0 or gone_child
            grown_parent = [x for x in names if ssi[x] and beside(x)]
            if a and (b or grown_parent):
                why.add("support")
                if not (a0 and b0): why.add("g:F" if a0 and gone_child and not grown_parent else "g:d" if not a0 else "g:c own" if i in grown_parent else "g:c")
        able = [n for n in adults if (can[n] or linked[n]) and not wed[n]]
        lost = any(counted[x] for x in gone) or any(P[x]["support"] for x in names)
        apart = able and max(yage[n] for n in able) - min(yage[n] for n in able) >= YOUNGEST
        told = {n: own[n] if style == "marks" or style == "mark:" + n else 0 for n in names}
        eldest = {n: not any(yage[n] - yage[x] >= YOUNGEST for x in adults) for n in names}
        for i in gone:
            near = [n for n in names if not minor[n] and max(yage[x] for x in names if not minor[x]) - yage[n] < YOUNGEST]
            if ssi[i] and near == [i] and P[i]["benefits"] and any(minor[c] and in_unit[c] for c in names): why.add("role"); why.add("g:a")
        one_return = any(all(n in r for n in able) for r in F["returns"])
        for j in adults:
            if not in_unit[j] or linked[j] or wed[j] or len(adults) == 1 or parent[j] and eldest[j]: continue
            if j in able and (len(able) == 1 or not any(parent[x] for x in adults) and max(abs(yage[j] - yage[x]) for x in able) < YOUNGEST):
                if len(able) == 1 or one_return:
                    if len(able) > 1 and (counted[j] or lost): why.add("close")
                    continue
                if counted[j] or lost: why.add("g:b")
            if counted[j] or lost: why.add("role")
        roots = [c for c in kids if not any(minor[q] for q in link[c])]
        most = max(sum(n in link[c] for c in roots) for n in names)
        shared = most == len(roots) or any(told[n] >= len(roots) and eldest[n] for n in adults)
        named = sum(any(q in names for q in link[c]) for c in roots)
        if len(roots) > 1 and not shared and (apart or named > most): why.add("families")
        # kinds that stay as they are
        teen = [n for n in kids if in_unit[n] and P[n]["wages"] and not payee[n] and (parent[n] or can[n])]
        if teen and lost: why.add("teen")
        if any(P[i]["support"] and parent[i] and (minor[i] or s19[i] or ssi[i] and oldest_age - yage[i] >= YOUNGEST) and any(in_unit[c] != in_unit[i] for c in kids if c != i) for i in names): why.add("own")
        grown_ssi = [n for n in names if ssi[n] and not minor[n] and not s19[n] and not parent[n] and oldest_age - yage[n] >= YOUNGEST]
        if any(P[i]["support"] and any(x != i for x in grown_ssi) and not (minor[i] and not can[i]) and any(stay[x] for x in names if x != i) for i in names) and not (parent and False): why.add("grown child")
        if any(P[i]["support"] and not in_unit[i] and not ssi[i] and not s19[i] and not minor[i] and ids_show(i, kids) for i in names): why.add("grown own")
        if any(P[i]["support"] and not in_unit[i] and ssi[i] and not s19[i] and not minor[i] and ids_show(i, kids) for i in names): why.add("grown own ssi")
        grown_mother = [n for n in names if ssi[n] and not minor[n] and (parent[n] or s19[n]) and oldest_age - yage[n] >= YOUNGEST]
        if any(P[i]["support"] and any(x != i for x in grown_mother) and not (minor[i] and not can[i]) and any(stay[x] for x in names if x != i) for i in names): why.add("grown child who is a mother or student")
        if any(P[i]["support"] and parent[i] and minor[i] and not ssi[i] and any(not in_unit[c] for c in kids if c != i) for i in names): why.add("own, she without SSI")
        if any(P[i]["support"] and parent[i] and (minor[i] or s19[i]) and ssi[i] and any(in_unit[c] for c in kids if c != i) for i in names): why.add("own, young and on SSI")
        if any(P[i]["support"] and parent[i] and not (minor[i] or s19[i]) and ssi[i] and oldest_age - yage[i] >= YOUNGEST and any(in_unit[c] for c in kids if c != i) for i in names): why.add("own, grown and on SSI")
        for i in gone:
            if ssi[i] and not minor[i] and P[i]["benefits"] and can[i]: why.add("benefit")
        for i in names:
            if in_unit[i] and not minor[i] and P[i]["benefits"] and any(not in_unit[c] and yage[i] - yage[c] >= YOUNGEST for c in kids): why.add("held")
        if any(c not in roots for c in kids) and any(not ssi[n] and not s19[n] and not in_unit[n] for n in names): why.add("teen+relative")
        if any(c not in roots for c in kids): why.add("teen parent")
        WHY["ctx"] = dict(minor=minor, s19=s19, ssi=ssi, in_unit=dict(in_unit), counted=counted, yage=yage, parent=parent, payee=payee, link=link, own=told, married=married, st=st, support={n: P[n]["support"] for n in names})
        WHY["last"] = why = why if any(in_unit.values()) else {x for x in why - RULES if not x.startswith("g:")}
        if (why & on if FORCE[0] is None else FORCE[0]) and any(in_unit.values()):
            in_unit = {n: True for n in names}
    elif version == "twins": WHY["last"] = set()
    # income
    un = {n: P[n]["benefits"] + P[n]["support"] for n in names}
    if version != "main":
        ch_in = {n: in_unit[n] and minor[n] and not payee[n] for n in names}
        ch_out = {n: not in_unit[n] and (minor[n] or (mage[n] < 20 and st[n])) and not payee[n] for n in names}
        on_ssi = any(ch_out[n] and ssi[n] for n in names)
        for n in names:
            s, inc = P[n]["support"], un[n]
            if version == "listed":
                grown = not in_unit[n] and not payee[n] and lives_with_parent(n, 18)
                mine = (ch_in[n] or ch_out[n] or grown) and not parent[n]
            else:
                grown = not in_unit[n] and not payee[n] and ids_show(n, [c for c in names if ch_in[c]])
                mine = (ch_in[n] or (not in_unit[n] and minor[n] and not payee[n]) or grown) and not parent[n]
            a, b = sum(ch_in[x] for x in names if x != n), sum(ch_out[x] for x in names if x != n)
            part = round(s * a / max(a + b, 1), 2)
            if in_unit[n]:
                un[n] = inc if mine or not on_ssi else inc - s + part
            elif mine:
                un[n] = 0
            else:
                un[n] = part if version == "listed" or ssi[n] or on_ssi else s
    earn = {n: 0 if (mage[n] < 20 and st[n] and not payee[n]) or not in_unit[n] else P[n]["wages"] for n in names}
    size = sum(in_unit.values())
    if version == "main":
        if not any(minor.values()):
            return 0
    elif not (len(names) > 1 and any(minor.values()) and size):
        return 0
    std = STD[size]
    after = [max(earn[n] - 90, 0) for n in names]
    if round(sum(after) + sum(un.values()) - std, 2) < 0:
        after = [max(a - 110, 0) / 2 for a in after]
    left = std - sum(after) - sum(un.values())
    left = int(left + 1e-6) if left > 0 else 0
    return left if left >= 10 else 0
