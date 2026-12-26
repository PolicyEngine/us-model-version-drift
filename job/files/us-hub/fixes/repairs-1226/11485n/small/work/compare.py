"""compare.py, on a GitHub runner: draws the homes, works out the grant on main, at the earlier commit and at the new commit, and prints counts and at most 200 homes that are further from the lawful amount than on main."""
import collections, gzip, json, os, pathlib, subprocess, sys
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); T = pathlib.Path("/w/three"); T.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def tree(name, sha, patch=None):
    d = T / name; subprocess.run(["git", "init", "-q", d], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", d, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
    subprocess.run(["git", "-C", d, "checkout", "-q", "FETCH_HEAD"], check=True)
    if patch:
        subprocess.run(["git", "-C", d, "apply", "--index", patch], check=True); have = subprocess.run(["git", "-C", d, "write-tree"], check=True, capture_output=True, text=True).stdout.strip(); print("tree is the commit's tree:", have == word("tree.txt")); assert have == word("tree.txt")
    return d
D = {"main": tree("main", word("main.txt")), "old": tree("old", word("base")), "new": tree("new", word("base"), F / "change.patch")}
import draw
from list54 import short
import mirror
H = draw.draw(*map(int, os.environ.get("DRAW", "4000 3000 1500 2500").split())); path = T / "homes.json.gz"; json.dump(H, gzip.open(path, "wt")); print(len(H), "homes", dict(collections.Counter(h["set"] for h in H)), flush=True)
def go(names):
    P = [subprocess.Popen([sys.executable, "-B", HERE / "worker.py", D[n], CORE, path, T / f"{n}.json"]) for n in names]; assert not any(p.wait() for p in P)
go(["main", "new"]); go(["old"])
A = {n: json.load(open(T / f"{n}.json")) for n in D}
def tags(h):
    if h["F"].get("units") or h["F"].get("extra"): return []
    mirror.model(h["F"], "twins", h["dep"], h["mu"]); return sorted(mirror.WHY["last"])
dist = lambda x, h: min(abs(x - y) for y in h["hand"])
total = collections.Counter(); lost = []; K = collections.defaultdict(collections.Counter); moved = collections.defaultdict(list)
for name in dict.fromkeys(h["set"] for h in H):
    I = [i for i, h in enumerate(H) if h["set"] == name]; print(f"\n== {name}: {len(I)}")
    for v in ("old", "new"):
        c = collections.Counter(); worst = 0
        for i in I:
            h = H[i]; a, x = dist(A["main"][i], h), dist(A[v][i], h); a = 0 if a < .01 else a; x = 0 if x < .01 else x
            c["right on both" if a == x == 0 else "right only on main" if a == 0 else "right only now" if x == 0 else "right on neither"] += 1; c["nearer"] += x < a; c["further"] += x > a; worst = max(worst, x - a)
            if v == "new" and x > a: lost.append((name, i, round((x - a) * 12)))
        print(f"   {v:4s}", {k: c[k] for k in ("right on both", "right only now", "right only on main", "right on neither", "nearer", "further")}, "largest further a year", round(worst * 12))
    m = collections.Counter()
    for i in I:
        o, n = A["old"][i], A["new"][i]
        if abs(o - n) > .01: do, dn = dist(o, H[i]), dist(n, H[i]); m["up" if n > o else "down"] += 1; m["old right"] += do < .01; m["new right"] += dn < .01; m["nearer than old"] += dn < do; m["further than old"] += dn > do; m["now main's amount"] += abs(n - A["main"][i]) < .01; moved[name].append(i)
    print("   old -> new moves", dict(m))
for name, i, y in lost: K[name]["+".join(t for t in tags(H[i])) or "no kind"] += 1
print("\nfurther from the law than on main, by set and kind:"); [print("  ", n, dict(c)) for n, c in K.items()]
row = lambda i: (A["main"][i], A["old"][i], A["new"][i], H[i]["hand"], short(H[i]["F"]), H[i]["F"]["returns"], H[i]["F"]["entry"], "units", H[i]["F"].get("units"), "rent", H[i]["F"].get("rent", "-"), "dep" if H[i]["dep"] else "", "mu" if H[i]["mu"] else "", tags(H[i]))
print("\n(main, old, new, by law)"); seen = collections.Counter()
for name, i, y in sorted(lost, key=lambda r: -r[2]):
    if seen[name] < 22 and sum(seen.values()) < 130: seen[name] += 1; print("  further", y, name, row(i))
seen = collections.Counter()
for name, I in moved.items():
    for i in I:
        if dist(A["old"][i], H[i]) < .01 < dist(A["new"][i], H[i]) and seen[name] < 8: seen[name] += 1; print("  right before", name, row(i))
