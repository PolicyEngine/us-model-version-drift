"""On a GitHub runner: draw made-up Illinois households, work out one program on three states of the code, one calculation at a time, compare each with the statute, and run the formula check. Prints counts and at most 200 households."""
import collections, importlib.metadata, json, os, pathlib, random, subprocess, sys, tempfile, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
BASE, HEAD, MAIN = word("base"), word("head"), word("mainhash")
T = {"main": "/w/tree-main", "batch": "/w/tree-batch", "new": "/w/tree-new"}
def git(tree, *a):
    return subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", T["new"]], check=True)
for sha in (MAIN, BASE):
    for tried in range(3):
        if not subprocess.run(["git", "-C", T["new"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
git(T["new"], "checkout", "-q", BASE)
git(T["new"], "worktree", "add", "-q", "--detach", T["main"], MAIN)
git(T["new"], "worktree", "add", "-q", "--detach", T["batch"], BASE)
git(T["new"], "apply", "--index", str(F / "change.patch"))
tree = git(T["new"], "write-tree")
print("tree", tree, "is the commit's tree:", tree == word("tree.txt"), flush=True)
if tree != word("tree.txt"):
    sys.exit("another tree")
made = git(T["new"], "-c", "user.name=run", "-c", "user.email=run@example.com", "commit-tree", tree, "-p", MAIN, "-m", "state")
git(T["new"], "update-ref", "--no-deref", "HEAD", made)
print("main", MAIN, "| batch", BASE, "| new", HEAD, "| core", CORE.split("core-")[-1], flush=True)

# The statute's limits for grant years 2020 and later, in cents (320 ILCS 25/4(a-5)): income must be less.
LIMIT = {1: 3356200, 2: 4453300, 3: 5550000}
rng = random.Random(20261227)
def draw(number):
    kind = rng.choices(["resident", "spouse+resident", "spouse", "older or disabled resident", "resident couple"], [45, 20, 10, 15, 10])[0]
    if rng.random() < 0.6:
        claimant = dict(role="claimant", age=rng.randint(65, 90), disabled=rng.random() < 0.1)
    else:
        claimant = dict(role="claimant", age=rng.randint(18, 64), disabled=True)
    people = [claimant]
    if "spouse" in kind:
        people.append(dict(role="spouse", age=rng.randint(max(18, claimant["age"] - 12), min(90, claimant["age"] + 12)), disabled=rng.random() < 0.1))
    if kind in ("resident", "spouse+resident"):
        people.append(dict(role="resident", age=rng.randint(20, 64), disabled=False))
    if kind == "older or disabled resident":
        old = rng.random() < 0.6
        people.append(dict(role="resident", age=rng.randint(65, 95) if old else rng.randint(20, 64), disabled=not old))
    if kind == "resident couple":
        a = rng.randint(25, 60)
        people += [dict(role="resident", age=a, disabled=False), dict(role="resident", age=max(20, a - rng.randint(0, 5)), disabled=False)]
    if rng.random() < 0.15:
        people.append(dict(role="child", age=rng.randint(0, 11), disabled=False))
    size = min(len(people), 3)
    residents = [p for p in people if p["role"] == "resident"]
    for p in people:
        p["cents"] = 0
    for p in residents:
        p["cents"] = rng.choice([700000, rng.randint(0, 2000000), rng.randint(0, 2000000), rng.randint(0, 100) * 10000])
    aside = sum(p["cents"] for p in residents)
    near = rng.choices(["own", "all", ""], [22, 14, 64])[0]
    away = rng.choice([-1, 0, 1, -100, 100]) if rng.random() < 0.3 else rng.randint(-500, 500)
    counted = max(0, {"own": LIMIT[size] + away, "all": LIMIT[size] + away - aside}.get(near, rng.randint(500000, 7000000)))
    couple = [p for p in people if p["role"] in ("claimant", "spouse")]
    if len(couple) == 2:
        couple[1]["cents"] = rng.randint(0, counted) if rng.random() < 0.8 else 0
    couple[0]["cents"] = counted - sum(p["cents"] for p in couple[1:])
    for p in people:
        p["interest"] = rng.randint(0, p["cents"]) if p["cents"] and rng.random() < 0.2 else 0
        p["marked"] = p["role"] == "resident"
    claimed = len(residents) == 1 and rng.random() < 0.15   # some residents are on the claimant's return as dependents
    return dict(kind=kind, near=near, people=people, claimed=claimed)
def law(home):
    """Program and yearly fare benefit for each person, from the statute and the fares, without the model."""
    ps = home["people"]
    size = min(len(ps), 3)                       # claimant, spouse and additional residents (25/3.05)
    counted = sum(p["cents"] for p in ps if p["role"] in ("claimant", "spouse"))   # 25/3.06
    answer = []
    for p in ps:
        claims = p["role"] in ("claimant", "spouse") and (p["age"] >= 65 or (p["disabled"] and p["age"] >= 16))
        program = claims and counted < LIMIT[size]
        reduced = p["age"] >= 65 or p["disabled"] or 7 <= p["age"] <= 11
        answer.append((program, 900 if program or p["age"] < 7 else 480 if reduced else 0))
    return answer, counted - LIMIT[size]
homes = [draw(n) for n in range(2000)]
right = [law(h) for h in homes]
tmp = pathlib.Path(tempfile.mkdtemp())
(tmp / "drawn_ilbap.json").write_text(json.dumps(homes))
RUN = r'''
import json, os, sys
sys.path[:0] = [%r, %r]
os.chdir(%r)
from policyengine_us import Simulation
import policyengine_us
homes, entry, target = json.load(open(%r)), %r, %r
Y = "2026"
sit = {k: {} for k in ("people", "tax_units", "marital_units", "families", "spm_units", "households")}
order = []
for n, h in enumerate(homes):
    names = [f"p{n}_{i}" for i in range(len(h["people"]))]
    order += names
    by = lambda *roles: [m for m, p in zip(names, h["people"]) if p["role"] in roles]
    for m, p in zip(names, h["people"]):
        one = {"age": {Y: p["age"]}, "is_disabled": {Y: p["disabled"]}, "is_permanently_and_totally_disabled": {Y: p["disabled"]},
               "employment_income": {Y: (p["cents"] - p["interest"]) / 100}, "taxable_interest_income": {Y: p["interest"] / 100}}
        one["is_tax_unit_dependent"] = {Y: p["role"] == "child" or (h["claimed"] and p["role"] == "resident")}
        if entry and p["marked"]:
            one["is_il_bap_qualified_additional_resident"] = {Y: True}
        sit["people"][m] = one
    own = by("claimant", "spouse")
    kids, res = by("child"), by("resident")
    sit["tax_units"][f"t{n}"] = {"members": own + kids + (res if h["claimed"] else [])}
    if res and not h["claimed"]:
        sit["tax_units"][f"r{n}"] = {"members": res}
    sit["marital_units"][f"m{n}"] = {"members": own}
    if res:
        sit["marital_units"][f"n{n}"] = {"members": res}
    for k in kids:
        sit["marital_units"][f"k{n}{k}"] = {"members": [k]}
    for plural, x in (("families", "f"), ("spm_units", "s"), ("households", "h")):
        sit[plural][f"{x}{n}"] = {"members": names}
    sit["households"][f"h{n}"]["state_code"] = {Y: "IL"}
sim = Simulation(situation=sit)
assert os.path.dirname(os.path.dirname(policyengine_us.__file__)) == os.getcwd()
ids = [str(x) for x in sim.populations["person"].ids]
assert sorted(ids) == sorted(order)
pos = {m: i for i, m in enumerate(ids)}
bap = sim.calculate("il_bap_eligible", 2026)
cta = sum(sim.calculate("il_cta_benefit", f"2026-{m:02d}") for m in range(1, 13))
agi = sim.calculate("adjusted_gross_income_person", 2026)
json.dump([[bool(bap[pos[m]]), float(cta[pos[m]]), float(agi[pos[m]])] for m in order], open(target, "w"))
'''
def model(name, entry):
    target = str(tmp / f"{name}-{entry}.json")
    began = time.time()
    code = RUN % (CORE, T[name], T[name], str(tmp / "drawn_ilbap.json"), entry, target)
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code])
    if done.returncode:
        sys.exit(f"{name} failed")
    rows, out, i = json.load(open(target)), [], 0
    for h in homes:
        out.append([tuple(r) for r in rows[i:i + len(h["people"])]]); i += len(h["people"])
    odd = [(n, p["role"]) for n, h in enumerate(homes) for p, o in zip(h["people"], out[n])
           if abs(o[2] - (0 if h["claimed"] and p["role"] == "resident" else p["cents"] / 100)) > 0.011]
    print("people whose federal adjusted gross income isn't the drawn income:", len(odd), odd[:5])
    print(f"calculated {name}, {'with' if entry else 'without'} the entry: {i} people, {time.time() - began:.0f} s", flush=True)
    return out
got = {("main", False): model("main", False), ("batch", False): model("batch", False), ("new", False): model("new", False), ("new", True): model("new", True)}
plain = lambda rows: [(b, round(c, 2)) for b, c, _ in rows]
print("\n##### Draw")
print(len(homes), "households;", sum(1 for _, d in right if abs(d) <= 500), "with counted income within $5 of the limit;",
      sum(1 for h, (_, d) in zip(homes, right) if abs(d + sum(p['cents'] for p in h['people'] if p['role'] == 'resident')) <= 500), "with everybody's income within $5 of it;",
      sum(1 for h in homes if h["near"]), "drawn near a limit;", collections.Counter(h["kind"] for h in homes))
print("\n##### Without the entry, the new commit against the batch it stands on")
moved = [n for n in range(len(homes)) if got["batch", False][n] != got["new", False][n]]
print("households that move at all:", len(moved), moved[:10])
print("\n##### Without the entry, the new commit against main (what the batch itself changes)")
moved = [n for n in range(len(homes)) if plain(got["main", False][n]) != plain(got["new", False][n])]
print("households that move:", len(moved))
def table(before, after, label):
    print(f"\n##### With the entry on every supported resident: {label}")
    cell, by, losers, dollars = collections.Counter(), collections.defaultdict(collections.Counter), [], collections.Counter()
    for n, h in enumerate(homes):
        lawful, away = right[n]
        b, a = plain(before[n]) == lawful, plain(after[n]) == lawful
        c = "right in both" if a and b else "only now" if a else "only before" if b else "in neither"
        cell[c] += 1; by[h["kind"]][c] += 1
        for x, y in zip(plain(before[n]), plain(after[n])):
            if x[1] != y[1]:
                dollars[y[1] - x[1]] += 1
        far = lambda rows: sum(abs(x[1] - y[1]) for x, y in zip(plain(rows), lawful))
        if not a or far(after[n]) > far(before[n]):
            losers.append(dict(n=n, kind=h["kind"], cents_from_limit=away, further=far(after[n]) - far(before[n]), before=plain(before[n]), after=plain(after[n]), law=lawful,
                               people=[(p["role"], p["age"], p["cents"] / 100) for p in h["people"]]))
    print(dict(cell)); print({k: dict(v) for k, v in by.items()})
    print("yearly change in the fare benefit, dollars: people", dict(dollars))
    print("further from the law than before:", sum(1 for l in losers if l["further"] > 0), "| not as the law says now:", len(losers))
    print("of these, counted income exactly at the limit or a cent from it (stored cents):", sum(1 for l in losers if abs(l["cents_from_limit"]) <= 1))
    for l in losers[:100]:
        print(json.dumps(l))
table(got["batch", False], got["new", True], "the batch without an entry against the new commit")
table(got["main", False], got["new", True], "main against the new commit")
print("\n##### Formula check", flush=True)
start = f"import os, sys\nsys.path[:0] = [{CORE!r}]\nos.chdir({T['new']!r})\nimport importlib.metadata as m\n" \
        f"e = next(e for d in m.distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')\n"
subprocess.run([sys.executable, "-I", "-B", "-c", start + "sys.argv = ['policyengine-core', 'check-formulas', '--help']\ne.load()()"])
code = subprocess.run([sys.executable, "-I", "-B", "-c", start + f"sys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {MAIN!r}]\nsys.exit(e.load()())"]).returncode
print("formula check rc", code)
sys.exit(code)
