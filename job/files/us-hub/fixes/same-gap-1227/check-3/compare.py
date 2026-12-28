"""compare.py <folder>: counts for Louisiana's drawn homes on each tree, and every extra home by hand."""
import collections, json, pathlib, sys

F = pathlib.Path(sys.argv[1])
sys.path.insert(0, str(F))
import gen

load = lambda k: json.loads(pathlib.Path(f"/w/gap-{k}.json").read_text()) if pathlib.Path(f"/w/gap-{k}.json").exists() else {}
PROGS = ["LA", "CA", "IN", "FCC", "WIC", "NM"]
BEFORE = {}
for p in PROGS:
    BEFORE.update(load(f"before-{p}"))
OLD, NEW, A, R = load("old"), load("new"), load("A"), load("R")
homes = gen.homes(set(PROGS))
short = lambda f: " ".join(f"{k}={x}" for k, x in f.items())
near = lambda a, b: a == b if isinstance(a, str) or isinstance(b, str) else abs(a - b) <= 1.0
refs = {h["ref"]: h["id"] for h in homes if h["prog"] == "LA" and h["isref"] == 1}
key = lambda h: (h["year"], json.dumps(h["home"], sort_keys=True))
drawn = [h for h in homes if h["prog"] == "LA" and not h["isref"] and not h.get("extra")]
law = {h["id"]: OLD[refs[h["ref"]]]["la_ccap"] for h in drawn if refs[h["ref"]] in OLD}
print("clean homes whose amount differs between the two mains:", sum(not near(OLD[i]["la_ccap"], NEW[i]["la_ccap"]) for i in refs.values() if i in OLD and i in NEW), "of", len(refs))
twins, fams = collections.defaultdict(set), collections.defaultdict(set)
for h in drawn:
    if h["id"] in law:
        twins[key(h)].add(law[h["id"]])
        fams[key(h)].add(h["fam"])
count, by, left = collections.Counter(), collections.defaultdict(collections.Counter), []
for h in drawn:
    i = h["id"]
    if i not in OLD or i not in BEFORE or i not in NEW or i not in law:
        continue
    x, twin = law[i], len(twins[key(h)]) > 1
    ok = {k: near(d[i]["la_ccap"], x) for k, d in (("before", BEFORE), ("old", OLD), ("new", NEW), ("A", A), ("R", R)) if i in d}
    t = " (entries fit another family)" if twin else ""
    count["tried"] += 1
    if ok["before"] and not ok["old"]:
        count["right before, wrong on ef7a17f70f" + t] += 1
        by[h["fam"] + t]["ef7a"] += 1
    if ok["before"] and not ok["new"]:
        count["right before, wrong on c0e735812e" + t] += 1
        by[h["fam"] + t]["c0e7"] += 1
        for k in "AR":
            if ok.get(k):
                by[h["fam"] + t][f"fixed by {k}"] += 1
        if not twin and not ok.get("R"):
            left.append(("NOT FIXED BY R", h["fam"], h["inc"], h["age"], BEFORE[i]["la_ccap"], NEW[i]["la_ccap"], x, R[i]["la_ccap"], short(h["form"])))
    for k in "AR":
        if k in ok and ok["new"] and not ok[k]:
            count[f"right on c0e735812e, lost by {k}" + t] += 1
            by[h["fam"] + t][f"lost by {k}"] += 1
            if len(left) < 60:
                left.append((f"LOST BY {k}", h["fam"], h["inc"], h["age"], BEFORE[i]["la_ccap"], NEW[i]["la_ccap"], x, (A if k == "A" else R)[i]["la_ccap"], short(h["form"])))
        if k in ok and not ok["new"] and ok[k]:
            count[f"wrong on c0e735812e, fixed by {k}" + t] += 1
    if ok["old"] and not ok["new"]:
        count["right on ef7a17f70f, wrong on c0e735812e" + t] += 1
print("LOUISIANA, drawn homes")
for k, x in sorted(count.items()):
    print("  ", x, k)
for k, c in sorted(by.items()):
    print("   FAM", k, dict(c))
for x in left[:60]:
    print(*x, sep=" | ")
print("EXTRA HOMES: before | ef7a17f70f | c0e735812e | repair A | repair R | by law")
for h in homes:
    if not h.get("extra"):
        continue
    names = list(h["law"]) or [n for n in (OLD.get(h["id"]) or {}) if n in ("la_ccap", "ca_tanf", "snap", "in_eap_home", "nm_income_tax_home", "nm_net_capital_gains_deduction_home", "nm_ctc_home")]
    if h["prog"] == "WIC":
        names += [n for n in (OLD.get(h["id"]) or {}) if n.startswith("wic") and n not in names and n[-1] in "ab_"] + ["wic"]
    if h["prog"] == "CA" and "snap" not in names:
        names.append("snap")
    print("X", h["ref"], "||", "; ".join(f"{n.replace('_home', '')} " + " | ".join(str(d.get(h["id"], {}).get(n, "-")) for d in (BEFORE, OLD, NEW, A, R)) + f" | law {h['law'].get(n, '?')}" for n in names))
