"""names.py: the named kind of family that a home further from the law belongs to, from what is true and what is entered."""
from families import is_minor
def name_of(F):
    P = F["people"]; N = list(P); kids = {n: [c for c in N if n in P[c]["parents"]] for n in N}; minor = {n: is_minor(P[n]) for n in N}; ids = F["entry"].startswith("ids"); marks = F["entry"] == "marks" or ids
    for n in N:
        q = P[n]
        if q["support"] and q["ssi"] and not minor[n] and ids and not kids[n] and q["support_for"] != [n]: return "3 support on a grown brother or sister on SSI"
        if q["support"] and kids[n] and any(P[c]["ssi"] and not minor[c] and c != n for c in (q["support_for"] or [])): return "4 support on a parent for a grown child on SSI"
        if q["support"] and kids[n] and n in (q["support_for"] or [n]) and not q["ssi"] and any(P[c]["ssi"] for c in kids[n]): return "2 own support of a mother beside her child on SSI"
        if q["support"] and kids[n] and n in (q["support_for"] or [n]) and q["ssi"]: return "2b own support of a mother who gets SSI"
        if q["benefits"] and q["benefits_for"] and not minor[q["benefits_for"]]: return "5 benefit for a student of 19 on the parent"
    if any(minor[n] and kids[n] and P[n]["parents"] for n in N): return "7 minor parent beside her own mother"
    adults = [n for n in N if not minor[n]]; young = [n for n in N if P[n]["student"] and kids[n] and P[n]["age"] <= 18]
    if young and adults and not any(kids[a] for a in adults if a not in young): return "6 only adult beside a student parent isn't a parent"
    if any(P[n]["student"] and kids[n] and P[n]["wages"] and not P[n]["ssi"] for n in N) and (marks or F["entry"].startswith("mark") or any(P[n]["spouse"] for n in N)): return "8 wages of a student parent count"
    if len(adults) == 2 and F["entry"] == "none" and sum(bool(kids[a]) for a in adults) == 1 and abs(P[adults[0]]["age"] - P[adults[1]]["age"]) < 13 and any(all(a in r for a in adults) for r in F["returns"]): return "1 two adults of similar age, one isn't a parent"
    if any(P[n]["student"] and P[n]["ssi"] and P[n]["wages"] for n in N): return "SSI student with wages"
    return "other"
