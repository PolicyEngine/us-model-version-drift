"""Invented Florida families: what is true, what is entered, and the grant by hand rules. No model code here."""
import json, random, sys

STD = {1: 180, 2: 241, 3: 303, 4: 364, 5: 426, 6: 487, 7: 549, 8: 610}


def person(age, **k):
    d = dict(age=age, student=False, ssi=False, wages=0, benefits=0, benefits_for=None, support=0, support_for=None,
             parents=[], spouse=None, march=None, day=None, disabled=False)
    d.update(k)
    return d


def fam(kind, people, returns, entry="none", mu=True, dep=None, note=""):
    return dict(kind=kind, people=people, returns=returns, entry=entry, mu=mu, dep=dep, note=note)


STD3 = {1: 95, 2: 158, 3: 198, 4: 254, 5: 289}  # Tier III, Appendix A-5
CNS = {1: 1330, 2: 1804, 3: 2277, 4: 2750, 5: 3224, 6: 3697}


# ---------- by hand rules ----------
def teen_heads(t, F, kids_of, child):
    """A teen parent in school who heads her own group beside a parent who doesn't take part (DCF 1420.0601, 2620.0206.01, 2620.0209.01)."""
    P = F["people"]
    group = {n for n in [t, *kids_of[t]] if not P[n]["ssi"]}
    if not group:
        return 0
    left = STD3[len(group)]
    old = [q for q in P[t]["parents"] if not P[q]["ssi"]]
    if old:
        others = [c for c in child if set(P[c]["parents"]) & set(old) and c != t and not P[c]["ssi"]]
        left -= max(0, sum(max(P[q]["wages"] - 90, 0) + (P[q]["benefits"] if not P[q]["benefits_for"] else 0) for q in old) - CNS[len(old) + len(others)])
    for n, p in P.items():
        if p["benefits"] and (p["benefits_for"] or n) in group:
            left -= p["benefits"]
        if p["support"]:
            for_ = p["support_for"] or [n]
            left -= p["support"] * sum(c in group for c in for_) / len(for_)
        if n in group and p["wages"]:
            left -= max(p["wages"] - 90, 0)  # upper bound of what counts; see below
    left = int(left + 1e-9) if left > 0 else 0
    return left if left >= 10 else 0


def is_minor(p):
    limit = 19 if p["student"] else 18
    if p["spouse"]:
        return False
    age = p["age"]
    if p["march"] is not None:  # has a birthday in April
        return p["march"] < limit and (age < limit or p["day"] != 1)
    return age < limit


SSI_TEEN = [True]  # whether the standard without shelter also holds if the teen parent gets SSI and only the child is paid for


def grant(group, F, as_child, table=None):
    """group: names whose needs count. as_child: students whose wages don't count."""
    if not group:
        return 0
    P = F["people"]
    std = (table or STD)[len(group)]
    unearned = 0
    for n, p in P.items():
        if p["benefits"] and (p["benefits_for"] or n) in group:
            unearned += p["benefits"]
        if p["support"]:
            for_ = p["support_for"] or [n]
            unearned += p["support"] * sum(c in group for c in for_) / len(for_)
    after = [max(P[n]["wages"] - 90, 0) for n in group if not (n in as_child and P[n]["student"])]
    if sum(after) + unearned < std:
        after = [max(a - 110, 0) / 2 for a in after]
    left = int(std - sum(after) - unearned + 1e-9) if std > sum(after) + unearned else 0
    return left if left >= 10 else 0


def by_hand(F):
    """The amounts that the rules allow, best reading first."""
    P = F["people"]
    kids_of = {n: [c for c in P if n in P[c]["parents"]] for n in P}
    minor = {n: is_minor(P[n]) for n in P}
    # A minor who is a parent is a child only while living with their own parent (65A-4.208(6)).
    child = {n for n in P if minor[n] and not (kids_of[n] and not P[n]["parents"])}
    # Groups: each child with its parents at home, joined by common parents or children.
    parts, seen = [], set()
    for c in sorted(child):
        if c in seen:
            continue
        part, todo = set(), [c]
        while todo:
            n = todo.pop()
            if n in part:
                continue
            part.add(n)
            if n in child:
                todo += [q for q in P[n]["parents"]]
            todo += [k for k in kids_of[n] if k in child]
        seen |= part
        parts.append(part)
    orphans = [p for p in parts if len(p) == 1 and not P[next(iter(p))]["parents"]]
    rest = [p for p in parts if p not in orphans]
    if orphans:
        rest.append(set().union(*orphans))
    options = [0]
    for part in rest:
        ins = {n for n in part if not P[n]["ssi"]}
        alts = [ins]
        if not any(P[c]["parents"] for c in part if c in child):  # no parent at home: a relative may join
            adults = [n for n in P if n not in child and not P[n]["ssi"]]
            carer = max(adults, key=lambda n: P[n]["age"], default=None)
            if carer and (any(P[c]["ssi"] is False for c in part) or True):
                alts = [ins | {carer}, ins]
        teen_ssi = [n for n in part if n in child and P[n]["ssi"] and kids_of[n]]
        if teen_ssi:  # the baby's own parent is at home, so the grandparent may not be the baby's caretaker
            alts.append({n for n in ins if n in child})
        # A teen parent who heads the group in a relative's home gets Tier III (65A-4.220(2)(a), DCF 1420.0601, 2420.0340).
        # In these homes the only adult who isn't a parent beside such a teen parent is her sister.
        heads = {n for n in part if n not in child}
        teen = heads and all(minor[n] for n in heads) and any(n not in part and not minor[n] for n in P) and (SSI_TEEN[0] or heads & ins)
        vals = [grant(a, F, {n for n in a if n in child}, STD3 if teen else None) if len(P) > 1 else 0 for a in alts]
        for t in sorted(n for n in part if n in child and kids_of[n] and P[n]["student"] and P[n]["parents"] and not P[n]["ssi"]):
            hers = {t, *kids_of[t]}
            rest_ = ins - hers
            own_group = teen_heads(t, F, kids_of, child) + (grant(rest_, F, {n for n in rest_ if n in child}) if any(n in child for n in part - hers) else 0)
            if own_group and not any(vals):  # she isn't an eligible child in a unit that gets nothing (DCF 2220.0404.04)
                vals = []
            vals.append(own_group)
            without = ins - set(kids_of[t])  # her child is an optional member of her parent's unit (DCF 2220.0404.04)
            alone = grant(without, F, {n for n in without if n in child})
            if alone or not vals:
                vals.append(alone)
        options = [o + v for v in vals for o in options]
    return list(dict.fromkeys(options))


# ---------- entries ----------
def yml(v):
    return str(v)


def entries(F, k, dep_all):
    P, out, names = F["people"], [], {}
    ids = {n: i + 1 for i, n in enumerate(P)}
    for n in P:
        names[n] = f"f{k}_{n}"
    heads = {}
    first_adult = max(P, key=lambda n: P[n]["age"])
    for n, p in P.items():
        e = [f"age: {{2026: {p['age'] if p['march'] is None else p['march']}}}"]
        if n == first_adult:
            e.append("pre_subsidy_rent: {2026: 9_600}")
        if p["student"]:
            e += ["is_in_secondary_school: {2026: true}", "is_full_time_student: {2026: true}"]
        if p["ssi"]:
            e.append("ssi: 400")
        if p["wages"]:
            e.append(f"employment_income_before_lsr: {{2026: {p['wages'] * 12:g}}}")
        if p["benefits"]:
            e.append(f"survivor_benefits: {{2026: {p['benefits'] * 12:g}}}")
        if p["support"]:
            e.append(f"child_support_received: {{2026: {round(p['support'] * 12, 2):g}}}")
        if p["march"] is not None:
            e += [f"monthly_age: {{2026-03: {p['march']}, 2026-04: {p['age']}}}", f"social_security_birth_day: {{2026: {p['day']}}}"]
        if p["disabled"]:
            e.append("is_permanently_and_totally_disabled: {2026: true}")
        own = sum(n in q["parents"] for q in P.values())
        style = F["entry"]
        if own and (style == "marks" or style == "mark:" + n):
            e.append(f"own_children_in_household: {{2026: {own}}}")
        if style.startswith("ids"):
            only = style[4:].split("+") if ":" in style else None  # "ids:a+b" enters only these people's parent ids
            e.append(f"person_id: {{2026: {ids[n]}}}")
            links = p["parents"][:1] if style == "ids1" else p["parents"]
            if only is None or n in only:
                for s, q in enumerate(links[:2]):
                    e.append(f"parent_{s + 1}_id: {{2026: {ids[q]}}}")
        if dep_all:
            unit = next(r for r in F["returns"] if n in r)
            dep = F["dep"] if F["dep"] is not None else [m for m in unit[1:] if m != P[unit[0]]["spouse"]]
            e.append(f"is_tax_unit_dependent: {{2026: {'true' if n in dep else 'false'}}}")
        out.append(f"      {names[n]}: {{{', '.join(e)}}}")
    return out, names


def case(title, fams, expected, start, mu, dep_all):
    people, m, t, s, h = [], [], [], [], []
    for k, F in enumerate(fams, start):
        e, names = entries(F, k, dep_all)
        people += e
        P, done = F["people"], set()
        for n in P:
            if n in done:
                continue
            pair = [n] + ([P[n]["spouse"]] if P[n]["spouse"] else [])
            done |= set(pair)
            m.append(f"      m{k}_{n}: {{members: [{', '.join(names[x] for x in pair)}]}}")
        for j, r in enumerate(F["returns"]):
            t.append(f"      t{k}_{j}: {{members: [{', '.join(names[x] for x in r)}]}}")
        every = ", ".join(names.values())
        s.append(f"      s{k}: {{members: [{every}]}}")
        h.append(f"      h{k}: {{members: [{every}], state_code: {{2026: FL}}}}")
    lines = [f"- name: {title}", "  period: 2026-04", "  input:", "    people:", *people]
    if mu:
        lines += ["    marital_units:", *m]
    lines += ["    tax_units:", *t, "    spm_units:", *s, "    households:", *h, "  output:", f"    fl_tca: [{', '.join(map(str, expected))}]", ""]
    return "\n".join(lines)
