"""count.py, on a GitHub runner: my own homes on main, on the commit before and on the new one, one calculation at a time. Prints counts and at most 200 homes."""
import collections, json, os, pathlib, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T0 = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def tree(name, sha, patch=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(15)
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); ok = subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip() == word("tree.txt"); print("the tree is the commit's tree:", ok); assert ok
    return d
D = {"main": tree("main", word("main.txt")), "before": tree("before", word("base")), "now": tree("now", word("base"), F / "change.patch")}
from homes import draw, short, minor
import yaml
files = [str(F / "probe.yaml"), str(HERE / "extra.yaml")]; C = {}
for n in D: subprocess.run([sys.executable, "-B", HERE / "cases.py", D[n], CORE, T / f"c-{n}.json", *files], check=True, stdout=subprocess.DEVNULL); C[n] = json.load(open(T / f"c-{n}.json"))
for f in files:
    for c in yaml.safe_load(open(f)): print("HOME", c["name"], "| written", c["output"]["fl_tca"], "|", " | ".join(f"{n} {C[n][c['name']]}" for n in D))
H = draw(float(os.environ.get("SCALE", 1))); json.dump(H, open(T / "h.json", "w")); A = {}
for n in D: subprocess.run([sys.executable, "-B", HERE / "worker.py", D[n], CORE, T / "h.json", T / f"{n}.json"], check=True, stdout=subprocess.DEVNULL); A[n] = json.load(open(T / f"{n}.json")); print(f"[{time.time() - T0:.0f} s] {n}: {len(H)} homes", flush=True)
def dist(x, h, law): v = min(abs(x - y) for y in h[law]); return 0 if v < .01 else v
def line(I, v, law="law"):
    c = collections.Counter(); w = 0
    for i in I:
        a, x = dist(A["main"][i], H[i], law), dist(A[v][i], H[i], law); c["both" if a == x == 0 else "only new" if x == 0 else "only main" if a == 0 else "neither"] += 1; c["closer"] += x < a - .001; c["further"] += x > a + .001; w = max(w, x - a)
    return f"both {c['both']:6d} only this {c['only new']:5d} only main {c['only main']:4d} neither {c['neither']:5d} | closer {c['closer']:5d} further {c['further']:4d} largest a year {w * 12:.0f}"
def label(h):
    P = h["people"]; par = {x for q in P.values() for x in q["parents"]}; kid = [n for n in P if n.startswith("kid")]; grown = [n for n in P if not minor(P[n]) and not P[n]["parents"] or n == "mum"]; ssi = [n for n in P if P[n]["ssi"]]; t = P.get("teen"); real = {x for k in kid for x in P[k]["parents"]}; L = []
    mum = "mum" if "mum" in P else "teen" if t else None
    if mum and "gran" in P and P[mum]["support"] and not P[mum]["ssi"] and P[mum]["support_for"] == mum: L.append("2 own support")
    if any(P[n]["support"] and P[n]["support_for"] not in (n, None) and n in ("old", "uncle") and P[n]["ssi"] for n in P): L.append("3 support on a grown sibling")
    if any(P[n]["support"] and P[n]["support_for"] != n and not minor(P[P[n]["support_for"]]) for n in P): L.append("4 support for a grown child on the parent")
    if any(P[n]["benefits"] and P[n]["benefits_for"] not in (None, n) and not minor(P[P[n]["benefits_for"]]) for n in P): L.append("5 benefit for a grown child or a student of 19 on the parent")
    if not h["mu"] and sum(P[n]["student"] and P[n]["age"] == 18 for n in P) > 1: L.append("9 two students of 18, no marital unit entered")
    if t and "sis" in P and minor(t): L.append("6 only adult isn't a parent")
    if t and "gran" in P and minor(t): L.append("7 minor parent beside her own mother")
    st = [n for n in real if minor(P[n]) and P[n]["student"] and P[n]["wages"] and not P[n]["ssi"]]
    if st and ssi: L.append("8 wages of a student parent")
    two = [n for n in ("ann", "bob") if n in P and not minor(P[n])]
    if len(two) == 2 and "bob" not in real and abs(P["ann"]["age"] - P["bob"]["age"]) < 13 and h["entry"] == "none" and len(h["returns"]) == 1: L.append("1 two adults of similar age")
    return " + ".join(L) or "OTHER"
for law, say in (("law", "a teen parent in a relative's home by the standard without shelter"), ("law1", "the same with the full standard")):
    print(f"\n##### {say}"); print("all   before", line(range(len(H)), "before", law)); print("all   now   ", line(range(len(H)), "now", law))
    for k in dict.fromkeys(h["kind"] for h in H): I = [i for i, h in enumerate(H) if h["kind"] == k]; print(f"{k:9s} before", line(I, "before", law)); print(f"{k:9s} now   ", line(I, "now", law))
    bad = [i for i in range(len(H)) if dist(A["now"][i], H[i], law) > dist(A["main"][i], H[i], law) + .001]; G = collections.defaultdict(list); [G[label(H[i])].append(i) for i in bad]
    for g in sorted(G): print("  further:", g, len(G[g]), "right on main", sum(dist(A["main"][i], H[i], law) == 0 for i in G[g]), "largest a year", round(12 * max(dist(A["now"][i], H[i], law) - dist(A["main"][i], H[i], law) for i in G[g])))
    G = {"benefit on a parent beside a student of 19 without SSI": lambda h: "old" in h["people"] and h["people"]["old"]["student"] and h["people"]["old"]["age"] == 19 and not h["people"]["old"]["ssi"] and any(h["people"][n]["benefits"] and not h["people"][n]["ssi"] for n in ("ann", "bob") if n in h["people"]),
         "benefit on a grandmother whose grown daughter has the child, parent ids": lambda h: "gran" in h["people"] and h["people"]["gran"]["benefits"] and not h["people"]["gran"]["ssi"] and h["entry"].startswith("ids") and not minor(h["people"].get("mum") or h["people"].get("teen")),
         "two students of 18 on one return, no marital unit entered": lambda h: not h["mu"] and any(sum(h["people"][n]["student"] and h["people"][n]["age"] == 18 for n in r) > 1 for r in h["returns"])}
    def lone(h, what):
        P = h["people"]; t = P.get("teen"); big = [n for n in P if not minor(P[n])]
        if not t or not minor(t) or len(big) != 1 or not any(q["ssi"] for q in P.values()) or h["units"]: return False
        far = P[big[0]]["age"] - t["age"] >= 13; kid = any(P[n]["ssi"] for n in P if n.startswith("kid"))
        return dict(all=True, far=far and t["student"] and not t["ssi"] and kid, near=not far and t["student"] and not t["ssi"] and kid, ssi=t["ssi"], out=not t["student"] and not t["ssi"])[what]
    say = dict(all="only adult beside a parent under the limit, somebody on SSI", far="the adult 13 or more years older, student without SSI, child on SSI", near="the adult less than 13 years older, student without SSI, child on SSI", ssi="the student or young parent on SSI", out="the young parent not in school and not on SSI")
    for w, x in say.items():
        G[x] = lambda h, w=w: lone(h, w)
        for e in ("ids", "ids1", "ids:small", "marks", "mark one", "none"): G[x + ", " + e] = lambda h, w=w, e=e: lone(h, w) and h["entry"] == e
    for g, f in G.items():
        I = [i for i, h in enumerate(H) if f(h)]
        if I: print("  group:", len(I), g, line(I, "now", law))
    if law == "law":
        S = [i for i, h in enumerate(H) if "sis" in h["people"] or h["kind"] == "teen" and set(h["people"]) & {"mate"} and not set(h["people"]) & {"gran", "sis"}]; keep = [i for i in S if any(H[i]["people"][n]["ssi"] for n in H[i]["people"] if n.startswith("kid"))]
        for w in ("sis", "mate"): print("  child on SSI, only adult is the", {"sis": "sister", "mate": "other parent"}[w], line([i for i in keep if w in H[i]["people"]], "now", law))
        order = sorted(bad, key=lambda i: (label(H[i]) != "OTHER", label(H[i]))); shown = collections.Counter()
        for i in order:
            g = label(H[i]); shown[g] += 1
            if shown[g] <= (60 if g == "OTHER" else 9): print("   F", g, "| main", A["main"][i], "before", A["before"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
off = [i for i in range(len(H)) if abs(A["now"][i] - A["before"][i]) > .001]; print("\nmoved since the commit before:", len(off), "| now main's amount", sum(abs(A["now"][i] - A["main"][i]) < .001 for i in off))
for i in [i for i in off if abs(A["now"][i] - A["main"][i]) > .001][:15]: print("   M main", A["main"][i], "before", A["before"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]))
print(f"SUMMARY: done after {time.time() - T0:.0f} s")
