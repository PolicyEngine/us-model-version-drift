"""mine.py, on a GitHub runner: hand-made homes and new draws on main, on the commit before and on the new one. Prints counts and at most 200 homes."""
import collections, json, os, pathlib, random, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); T0 = time.time()
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def tree(name, sha, patch=None, want=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(15)
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); ok = subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip() == word(want); print(name, "is the commit's tree:", ok); assert ok
    return d
D = {"main": tree("main", word("main.txt")), "prev": tree("prev", word("base"), F / "prev.patch", "prevtree.txt"), "now": tree("now", word("base"), F / "change.patch", "tree.txt")}
import yaml
import homes
from homes import *
from homes import may, pick, R
R.seed(4111227)
def run(H, tag):
    json.dump(H, open(T / f"{tag}.json", "w")); A = {}
    for n in D: subprocess.run([sys.executable, "-B", HERE / "worker2.py", D[n], CORE, T / f"{tag}.json", T / f"{tag}-{n}.json"], check=True, stdout=subprocess.DEVNULL); A[n] = json.load(open(T / f"{tag}-{n}.json"))
    print(f"[{time.time() - T0:.0f} s] {tag}: {len(H)} homes", flush=True); return A
def dist(x, law): v = min(abs(x - y) for y in law); return 0 if v < .01 else v
def line(H, A, I, v, base="main", law="law"):
    c = collections.Counter(); w = 0
    for i in I: a, x = dist(A[base][i], H[i][law]), dist(A[v][i], H[i][law]); c["both" if a == x == 0 else "this" if x == 0 else base if a == 0 else "neither"] += 1; c["closer"] += x < a - .001; c["further"] += x > a + .001; w = max(w, x - a)
    return f"{len(I):5d} homes | both {c['both']:5d} only {v} {c['this']:5d} only {base} {c[base]:4d} neither {c['neither']:5d} | closer {c['closer']:5d} further {c['further']:4d} largest a year {w * 12:.0f}"
def table(H, A, tag, title, show=14):
    I = range(len(H)); print(title); print("   all prev", line(H, A, I, "prev")); print("   all now ", line(H, A, I, "now"), "| main's amount in", sum(abs(A["now"][i] - A["main"][i]) < .001 for i in I))
    for g in sorted({h["group"] for h in H}): I = [i for i, h in enumerate(H) if h["group"] == g]; print("  ", g, "\n      prev", line(H, A, I, "prev"), "\n      now ", line(H, A, I, "now"))
    bad = sorted((i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["main"][i], H[i]["law"]) + .001), key=lambda i: dist(A["main"][i], H[i]["law"]) - dist(A["now"][i], H[i]["law"])); print("   further:", len(bad))
    for i in bad[:show]: print(f"   {tag} main", A["main"][i], "prev", A["prev"][i], "now", A["now"][i], "law", H[i]["law"], "|", short(H[i]), H[i].get("dep", ""), flush=True)
homes.draw(.4)   # the same draws before, so that S is the same set
# S. One adult beside a student parent whose child gets SSI. Every income, rent of 0, 50 and 800.
H = []
while len(H) < 2500:
    t = pick([16, 17, 18, 18]); mate = may(.5); a = max(19, t + R.randint(1, 15)); P = dict(adult=person(a, ssi=may(.25)), teen=person(t, student=may(.92)), kid0=person(R.randint(0, t - 14), ssi=True, parents=["teen", "adult"] if mate else ["teen"]))
    if may(.3): P["kid1"] = person(R.randint(0, t - 14), ssi=may(.3), parents=list(P["kid0"]["parents"]))
    s = pick([0, 30, 39, 41, 60, 61, 62, 63, 90, 122, 123, 124, 160, 200, 241, 260, 303, 400]); how = pick(["benefit", "kid", "teen", "adult"])
    if s and how == "benefit": P["kid0"]["benefits"] = s
    elif s: P[{"kid": "kid0"}.get(how, how)].update(support=s, support_for="kid0")
    if may(.2): P["teen"]["wages"] = pick(WAGE)
    if may(.2): P["adult"]["wages"] = pick(WAGE)
    if may(.08): P["adult"]["benefits"] = pick(MONEY)
    n = list(P); h = dict(people=P, rel={} if mate else {"adult": "relative"}, returns=[n] if may(.5) else [["adult"], [x for x in n if x != "adult"]], units=None, rent="adult" if may(.8) else None, entry=pick(["none", "marks:teen", "marks:teen", "ids", "ids1"]), mu=True); h["law"] = lawful(h)
    h["group"] = ("ids" if h["entry"] == "ids" else "no full ids", "13 or more years older" if a - t >= 13 else "young parent out of school" if not P["teen"]["student"] else "can be a sister", "parent" if mate else "sister"); H.append(h)
A = run(H, "S"); table(H, A, "S", "S, one adult beside a student parent, child on SSI", 200)
bad = [i for i in range(len(H)) if dist(A["now"][i], H[i]["law"]) > dist(A["main"][i], H[i]["law"]) + .001]; print("groups:", collections.Counter(H[i]["group"] for i in bad))
for i in bad:
    if H[i]["group"][1] == "can be a sister": print("   YOUNGER", A["main"][i], A["prev"][i], A["now"][i], H[i]["law"], H[i]["group"], short(H[i]))

print(f"SUMMARY: done after {time.time() - T0:.0f} s")
