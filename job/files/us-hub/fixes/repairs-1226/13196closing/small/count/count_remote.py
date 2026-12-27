"""On a GitHub runner: main against the new commit on the made-up homes of homes.py, with the lawful grant worked out apart from the model."""
import collections
import json
import os
import pathlib
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import homes as H  # noqa: E402

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = pathlib.Path(H.__file__).resolve().parent
OLD, NEW = "/w/tree-main", "/w/tree-new"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", OLD], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", OLD, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(OLD, "checkout", "-q", "FETCH_HEAD")
git(OLD, "worktree", "add", "-q", "--detach", NEW)
git(NEW, "apply", "--index", str(F / "change.patch"))
assert git(NEW, "write-tree") == word("tree.txt"), "another tree"
print("main", word("base"), "| new", word("head"), flush=True)
for label, tree in (("main", OLD), ("new", NEW)):  # the count goes on if one of these fails
    subprocess.run([sys.executable, "-I", "-B", str(HERE / "extra.py"), CORE, tree, label], cwd=tree)
runs = [subprocess.Popen([sys.executable, "-I", "-B", str(HERE / "run_model.py"), CORE, tree, label, f"/w/out-{label}.json", str(HERE)]) for label, tree in (("main", OLD), ("new", NEW))]
assert [r.wait() for r in runs] == [0, 0], "a run failed"
main, new = (json.load(open(f"/w/out-{k}.json")) for k in ("main", "new"))


def outcome(options, a, b):
    law = [x or 0 for x in options]
    far = lambda v: min(abs(v - x) for x in law)
    ra, rb = far(a) < 0.5, far(b) < 0.5
    if ra or rb:
        return "right on both" if ra and rb else "only on main" if ra else "only now"
    return "neither, nearer now" if far(b) < far(a) - 0.5 else "neither, further now" if far(b) > far(a) + 0.5 else "neither, same"


def seen(home):
    """What the entries show."""
    ps = {p["key"]: p for p in home["people"]}
    q = ps.get("q") or ps.get("f")
    e = home["entries"]
    if not q:
        second = "-"
    elif q["spouse"]:
        second = "spouse"
    elif not home["marital"] and not q["own_return"]:
        second = "same return, no marital units"
    elif any(q["key"] in c["parents"] for c in ps.values()) and e in ("ids", "counts"):
        second = "entered parent"
    else:
        second = "open"
    out = [p for p in ps.values() if p["ssi"] or p["kind"] == "child" and not H.is_child(p)]
    who = "+".join(sorted({("ssi" if p["ssi"] else "18" if p["age"] == 18 else "19up") + (" income" if p["wages"] or p["unearned"] else "") for p in out})) or "-"
    adults = [p for p in ps.values() if p["age"] >= 18]
    gaps = [a["age"] - c["age"] for a in adults for c in ps.values() if c["age"] < 18]
    young = "gap 12-14" if any(12 <= g < 15 for g in gaps) else "-"
    baby = "18+ beside small child" if any(a["age"] < 31 and 15 <= a["age"] - c["age"] and a["key"] in ("h", "j", "m") for a in adults for c in ps.values() if c["age"] < 18) else "-"
    sept = "-"
    if home["sept"]:
        w = [p for p in ps.values() if p["month"] and p["month"] <= 4]
        sept = "low" if any(p["entered9"] and 0 < p["wages9"] <= 90 for p in w) else "zero" if any(not p["entered9"] or not p["wages9"] for p in w) else "as October"
    ssi_kid = any(p["ssi"] and p["charge"] for p in ps.values())
    care = "-" if home["care"] == "none" else home["care"] + (" ssi child" if ssi_kid else "")
    second_income = "" if not q else "income" if q["wages"] or q["unearned"] else "no income"
    return second, second_income, who, young, baby, sept, care, "entries " + e


print("hand households right:", H.check_by_hand())
def kinds_of(home, smaller):
    """The kinds in which one set of entries fits two families. Uses the entries, and whether somebody is left out now."""
    ps = {p["key"]: p for p in home["people"]}
    q, e, out = ps.get("q"), home["entries"], []
    grown = [p for p in ps.values() if p["age"] >= 18 and p["key"] in ("h", "j", "m")]
    kids = [p for p in ps.values() if p["age"] < 18]
    if smaller and e not in ("ids", "counts", "unit") and any(12 <= a["age"] - c["age"] < 15 for a in grown for c in kids):
        out.append("A 18 or older, 12 to 14 years older than a child, no entry")
    if smaller and q and q["spouse"] and (q["wages"] or q["unearned"]):
        out.append("B spouse with income beside somebody who is out")
    if not home["marital"] and q and not q["own_return"] and not q["spouse"]:
        out.append("C two adults on one return, no marital units")
    if smaller and home["sept"] and any(p["month"] and p["month"] <= 4 and p["wages"] and (not p["wages9"] or not p["entered9"]) for p in ps.values()):
        out.append("D September wages read as zero beside somebody who is out")
    if smaller and home["care"] == "total" and any(p["paid"] for p in ps.values()):
        out.append("E care cost without an entry for each child beside somebody who is out")
    if q and q["kind"] == "parent" and not q["spouse"] and any(p["ssi"] for p in kids) and not any(q["key"] in c["parents"] and not c["ssi"] for c in kids):
        out.append("F second parent of somebody on SSI only")
    if all(p["ssi"] or p["age"] >= 18 for p in ps.values()) and any(p["ssi"] for p in kids):
        out.append("G no child without SSI")
    return out or ["none of these"]


homes = H.all_draws()
laws = [H.lawful(h) for h in homes]
by_kind = collections.defaultdict(collections.Counter)
kinds = ("right on both", "only on main", "only now", "neither, nearer now", "neither, same", "neither, further now")
table, by_second, signs, losers = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter), []
moved = 0
for i, (h, law) in enumerate(zip(homes, laws)):
    a, b = main["grant"][i], new["grant"][i]
    moved += abs(a - b) >= 0.5 and not h["batch"]
    if law is False:
        if not h["batch"]:
            table[h["set"]]["the manual leaves it open"] += 1
            table["all 18,000"]["the manual leaves it open"] += 1
        table["with three more draws"]["the manual leaves it open"] += 1
        continue
    o = outcome(law, a, b)
    q = next((p["kind"] + (" wed" if p["spouse"] else "") for p in h["people"] if p["key"] in ("q", "f")), "-")
    if not h["batch"]:
        table[h["set"]][o] += 1
        table["all 18,000"][o] += 1
    table["with three more draws"][o] += 1
    by_second[q][o] += 1
    signs[seen(h)][(q, o)] += 1
    for k in kinds_of(h, new["size"][i] < main["size"][i]):
        by_kind[k][o] += 1
        by_kind[k + " / " + q][o] += 1
    if o in ("only on main", "neither, further now"):
        losers.append((i, h, a, b, law, o))
print("\n##### Grant for October 2026:", len(homes), "homes in all; of the first 18,000,", moved, "move")
for k in (1, 2, 3, 4, "all 18,000", "with three more draws"):
    print("set", k, "| " + " | ".join(f"{n}: {table[k][n]}" for n in kinds), "| open:", table[k]["the manual leaves it open"])
print("\n##### By the second adult's true place")
for k, c in sorted(by_second.items()):
    print(k, "| " + " | ".join(f"{n}: {c[n]}" for n in kinds))
print("\n##### By kind")
for k, c in sorted(by_kind.items()):
    print(k, "| " + " | ".join(f"{n}: {c[n]}" for n in kinds))
print("\n##### Beside a family with entries of its own: homes with another amount:", sum(abs(x - y) >= 0.005 for x, y in zip(new["grant"], new["beside"])))
print("\n##### Entries that hold a loser, and what else has the same entries")
for s, c in sorted(signs.items()):
    if any(o in ("only on main", "neither, further now") for _, o in c):
        print(s, {f"{q}: {o}": n for (q, o), n in sorted(c.items())})
print("\n##### Further from the law than main:", len(losers))
for i, h, a, b, law, o in losers[:200]:
    print(f"{i} main {a:g} now {b:g} law {sorted((x or 0) for x in law)} size {main['size'][i]}>{new['size'][i]} | {H.show(h)}")
hs = H.all_head_start()
table, bad = collections.Counter(), []
for i, h in enumerate(hs):
    dec = H.lawful(h)
    app = H.lawful(dict(h, enrolled=False))
    want = {x is not None for x in dec} if app == {None} else {True} if None not in app else {True, False}
    a, b = main["head_start"][i], new["head_start"][i]
    o = "right on both" if a in want and b in want else "only on main" if a in want else "only now" if b in want else "neither"
    table[o + (" (first 3,000)" if not h["batch"] else " (6,000 more)")] += 1
    if o == "only on main":
        bad.append((i, h, a, b, want))
print("\n##### Head Start:", len(hs), dict(table))
for i, h, a, b, want in bad[:200]:
    print(f"HS {i} main {a} now {b} law {want} december {main['december'][i]:g}>{new['december'][i]:g} | {H.show(h)}")
print("COUNT DONE")
