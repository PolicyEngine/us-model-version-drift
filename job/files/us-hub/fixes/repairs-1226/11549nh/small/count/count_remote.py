"""On a GitHub runner: draw families, work out main and the new commit one after the other, and print counts and at most 200 losers."""
import collections, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"])
SEED, MODE = int(os.environ.get("COUNTSEED", "0")), os.environ.get("COUNTMODE", "count")
HERE = str(pathlib.Path(__file__).resolve().parent)
word = lambda name: (F / name).read_text().split()[0]
MAIN = word("main.txt")


def tree(path, patched):
    git = lambda *a: subprocess.run(["git", "-C", path, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", path], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patched:
        git("apply", "--index", str(F / "count.patch"))
        have = git("write-tree")
        assert have == word("counttree.txt"), have
        git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "state")
    return path


if MODE == "formulas":
    t = tree("/w/t-head", True)
    env = {**os.environ, "PYTHONPATH": f"{CORE}:{t}", "PYTHONDONTWRITEBYTECODE": "1"}
    print("core", CORE.split("core-")[-1].split("/")[0], "base", MAIN, "new commit", word("counthead.txt"), flush=True)
    r = subprocess.run([sys.executable, f"{CORE}/bin/policyengine-core", "check-formulas", "--base-ref", MAIN], cwd=t, env=env, capture_output=True, text=True)
    print(r.stdout[-6000:], r.stderr[-3000:]); print("SUMMARY: formula check rc", r.returncode); sys.exit(r.returncode)

CALC = """
import json, sys
sys.path[:0] = [CORE, TREE, HERE]
import nh_homes
from policyengine_us import Simulation
import policyengine_us
homes = nh_homes.draw(SEED)
out = [None] * len(homes)
for entered in (False, True):
    rows = [i for i, h in enumerate(homes) if (h["entered"] is not None) == entered]
    for start in range(0, len(rows), 1500):
        part = rows[start:start + 1500]
        got = Simulation(situation=nh_homes.situation([homes[i] for i in part])).calculate("nh_child_care_subsidies", 2026)
        assert len(got) == len(part)
        for i, value in zip(part, got):
            out[i] = float(value)
        print(policyengine_us.__file__, entered, start, len(part), flush=True)
json.dump(out, open(OUT, "w"))
"""
got = {}
for name in ("main", "head"):
    t = tree(f"/w/t-{name}", name == "head")
    out = f"/w/tmp/{name}-amounts.json"
    head = f"CORE, TREE, HERE, SEED, OUT = {CORE!r}, {t!r}, {HERE!r}, {SEED}, {out!r}\n"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", head + CALC], capture_output=True, text=True)
    print(r.stdout[-1500:], r.stderr[-2500:] if r.returncode else "", flush=True)
    assert not r.returncode
    got[name] = json.load(open(out))

sys.path.insert(0, HERE)
import nh_homes  # noqa: E402

homes = nh_homes.draw(SEED)
print(f"main {MAIN} new commit {word('counthead.txt')} core {CORE.split('core-')[-1].split('/')[0]} seed {SEED} families {len(homes)}")
NEAR = 0.03
count, big, losers, cents = collections.defaultdict(collections.Counter), collections.defaultdict(lambda: [0, 0, 0, 0]), [], 0
for i, h in enumerate(homes):
    m, n, l = got["main"][i], got["head"][i], h["law"]
    right_main, right_now = abs(m - l) <= NEAR, abs(n - l) <= NEAR
    cents += right_now and round(n, 2) != round(l, 2)
    kind = h["kind"]
    if h["entered"] is not None:
        kind += ", 9-15 or 24-30" if 9 <= h["entered"] <= 15 or 24 <= h["entered"] <= 30 else ", others"
    c, b = count[kind], big[kind]
    c["both" if right_main and right_now else "only now" if right_now else "only main" if right_main else "neither"] += 1
    further = abs(n - l) - abs(m - l)
    if further > NEAR:
        c["further"] += 1; b[0] = max(b[0], further); losers.append((kind, i, m, n, l, h))
    if further < -NEAR:
        c["closer"] += 1
    if n > m + NEAR: c["up"] += 1; b[1] = max(b[1], n - m)
    if n < m - NEAR: c["down"] += 1; b[2] = max(b[2], m - n)
    if not right_now: b[3] = max(b[3], abs(n - l)); c["above law"] += n > l; c["below law"] += n < l
print("kind | n | right in both | only now | only on main | in neither | further from law | closer | up | down | wrong above | wrong below | max further | max up | max down | max wrong now")
total = collections.Counter()
for kind in sorted(count, key=lambda k: (int("".join(ch for ch in k.split()[0] if ch.isdigit())), k)):
    c, b = count[kind], big[kind]
    if int("".join(ch for ch in kind.split()[0] if ch.isdigit())) <= 7: total += c
    print(kind, "|", c["both"] + c["only now"] + c["only main"] + c["neither"], *[f"| {c[k]}" for k in ("both", "only now", "only main", "neither", "further", "closer", "up", "down", "above law", "below law")], *[f"| {x:.2f}" for x in b])
print("kinds 1 to 7", dict(total))
print("right now, but the stored amount rounds to another cent:", cents)
print("losers", len(losers), "(at most 200 shown): kind | family | main | now | law | adults | children | entered hours")
for kind, i, m, n, l, h in sorted(losers, key=lambda x: (x[0], -(abs(x[3] - x[4]) - abs(x[2] - x[4]))))[:200]:
    adults = "; ".join(f"{p['role'][0]}{p['age']} w{p.get('wages', 0):.2f} s{p.get('ss', 0):.2f} h{p.get('hours', 0)}" for p in h["people"])
    print(kind.split()[0], "|", i, f"| {m:.2f} | {n:.2f} | {l:.2f} |", adults, "|", h["kids"], "|", h["entered"])
print("SUMMARY: count done")
