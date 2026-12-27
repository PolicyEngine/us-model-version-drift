"""feats: the kinds of the second group count, unchanged from the round before."""
import mirror
band = lambda x: "0" if x == 0 else "1-61" if x <= 61 else "62-100" if x <= 100 else "101-200" if x <= 200 else "201-250" if x <= 250 else "250+"
def feats(F, dep, mu, why):
    P = F["people"]; C = mirror.WHY["ctx"]; ya, minor, ssi, par, link, pay, s19, stay = (C[k] for k in ("yage", "minor", "ssi", "parent", "link", "payee", "s19", "in_unit")); N = list(P)
    adults = [n for n in N if not minor[n]]; one = "1 return" if len(F["returns"]) == 1 else "2+ returns"; style = "ids" if F["entry"].startswith("ids") else F["entry"].split(":")[0]
    out = {}
    if "benefit" in why:
        x = [n for n in N if ssi[n] and not minor[n] and P[n]["benefits"]]; o = [n for n in adults if n not in x]
        out["F1 benefit on an adult on SSI beside another adult"] = [("others", len(o), "marked" if any(par[n] for n in x) else "not marked"), (one, style), (band(P[x[0]]["benefits"]),)]
    if "held" in why:
        x = [n for n in N if stay[n] and not minor[n] and P[n]["benefits"] and any(ssi[c] and minor[c] and ya[n] - ya[c] >= 13 for c in N)]
        n = x[0]; only = len([a for a in adults]) == 1; mine = any(n in link[c] for c in N if ssi[c] and minor[c])
        out["F8 benefit on an adult without SSI, child on SSI"] = [("named as the parent of the child on SSI" if mine else "marked" if par[n] else "not marked", "only adult" if only else "not the only adult"), (one, style), (band(P[n]["benefits"]),), ("another minor child stays" if any(minor[c] and not ssi[c] for c in N) else "no other child",)]
    if "own" in why:
        i = next(i for i in N if P[i]["support"] and par[i] and (minor[i] or s19[i] or ssi[i])); kids_ssi = any(ssi[c] for c in N if minor[c] and c != i)
        out["F2 support on a young mother"] = [("she gets SSI" if ssi[i] else "she has no SSI", "a child on SSI" if kids_ssi else "no child on SSI"), (one, style), (band(P[i]["support"]),), ("minor" if minor[i] else "19 student" if s19[i] else "grown",)]
    for k, t in (("grown own ssi", "F7 support on a grown sibling on SSI"), ("grown own", "F7 support on a grown sibling without SSI")):
        if k in why:
            i = next(i for i in N if P[i]["support"] and not stay[i] and not minor[i] and bool(ssi[i]) == (k == "grown own ssi") and not s19[i])
            out[t] = [(one, style), (band(P[i]["support"]),), ("support on somebody else too" if any(P[x]["support"] for x in N if x != i) else "only this support",)]
    if "close" in why:
        a = [n for n in adults if (ssi[n] or stay[n])]; inc = ["benefit on the other adult" if any(P[n]["benefits"] and not ssi[n] for n in a) else "", "wages of the other adult" if any(P[n]["wages"] and not ssi[n] for n in a) else "", "income of a person on SSI" if any((P[n]["wages"] or P[n]["benefits"]) and ssi[n] for n in N) else "", "support" if any(P[n]["support"] for n in N) else ""]
        out["F6 two unmarked adults, one return"] = [("+".join(x for x in inc if x),), ("adult on SSI" if any(ssi[n] for n in a) else "child on SSI",), (band(sum(P[n]["benefits"] for n in a if not ssi[n])),), ("student of 19" if any(s19[n] for n in a) else "no student",)]
    if "grown child" in why and "grown own ssi" not in why:
        out["support on a parent, grown child on SSI"] = [(one, style), (band(sum(P[n]["support"] for n in N)),)]
    if "teen" in why:
        t = [n for n in N if minor[n] and stay[n] and P[n]["wages"] and not pay[n]]
        if t:
            t = t[0]; old = any(ya[x] - ya[t] >= 13 and not any(x in link[c] and t in link[c] for c in N) for x in N) or bool(link[t]); can = any(ya[t] - ya[c] >= 13 for c in N if minor[c] and c != t)
            out["student under the limit with wages"] = [("marked as a parent" if par[t] else "not marked", "somebody can be the own parent" if old else "nobody can be the own parent"), ("can be a parent" if can else "can't be a parent",), (band(max(P[t]["wages"] - 90, 0)),), (one, style)]
    return out
