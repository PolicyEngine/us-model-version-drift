"""On a GitHub runner: work out the drawn and the hand families on main and the new commit, print counts and losers, then run the program's two test files with single edits undone."""
import collections, json, os, pathlib, re, shutil, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["COUNTDIR"]); SEED = int(os.environ["COUNTSEED"]); HERE = str(pathlib.Path(__file__).resolve().parent)
word = lambda name: (F / name).read_text().split()[0]
MAIN, EACH = word("main.txt"), 260


def tree(path, patched):
    git = lambda *a: subprocess.run(["git", "-C", path, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", path], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", MAIN]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patched:
        git("apply", "--index", str(F / "count.patch")); have = git("write-tree")
        print("tree", have, "is the commit's tree:", have == word("counttree.txt"), flush=True); assert have == word("counttree.txt")
    return path


CALC = """
import json, sys
sys.path[:0] = [CORE, TREE, HERE]
import draw_ck
from policyengine_us import Simulation
homes = draw_ck.draw(SEED, EACH); out = []
for start in range(0, len(homes), 1300):
    out += [float(x) for x in Simulation(situation=draw_ck.situation(homes[start:start + 1300])).calculate("nh_child_care_subsidies", 2026)]
assert len(out) == len(homes)
hand = draw_ck.hand(); sim = Simulation(situation=draw_ck.situation(hand))
year = sim.calculate("nh_child_care_subsidies", 2026); months = {m: sim.calculate("nh_ccap", f"2026-{m:02d}") for m in (6, 7)}
json.dump([out, [float((months[h["month"]] if h["month"] else year)[i]) for i, h in enumerate(hand)]], open(OUT, "w"))
"""
got, trees = {}, {}
for name in ("main", "head"):
    t = trees[name] = tree(f"/w/t-{name}", name == "head"); out = f"/w/tmp/{name}-ck.json"
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"CORE, TREE, HERE, SEED, OUT, EACH = {CORE!r}, {t!r}, {HERE!r}, {SEED}, {out!r}, {EACH}\n" + CALC], capture_output=True, text=True)
    print(name, r.stderr[-2500:] if r.returncode else "done", flush=True); assert not r.returncode
    got[name] = json.load(open(out))
sys.path.insert(0, HERE)
import draw_ck  # noqa: E402
bad = 0
print(f"main {MAIN} new {word('counthead.txt')} core {CORE.split('core-')[-1].split('/')[0]} seed {SEED}")
print("HAND household | main: hand, run | now: hand, run | by law")
for h, a, b in zip(draw_ck.hand(), got["main"][1], got["head"][1]):
    ok = abs(a - h["main"]) < 0.02 and abs(b - h["now"]) < 0.02; bad |= not ok
    print("  ", "ok " if ok else "BAD", h["name"], f"| {h['main']:.2f}, {a:.2f} | {h['now']:.2f}, {b:.2f} | {h['law']:.2f}")
homes = draw_ck.draw(SEED, EACH); c = collections.defaultdict(collections.Counter); worst = collections.defaultdict(float); lose = collections.defaultdict(list)
moved = collections.Counter(); cents = 0
for h, m, n in zip(homes, got["main"][0], got["head"][0]):
    k, l = h["kind"], h["law"]; a, b = abs(m - l) <= 0.03, abs(n - l) <= 0.03
    c[k]["both" if a and b else "only now" if b else "only main" if a else "neither"] += 1
    f = abs(n - l) - abs(m - l); moved[k] += abs(n - m) > 0.03
    if f > 0.03: c[k]["further"] += 1; worst[k] = max(worst[k], f); lose[k].append((f, m, n, l, h))
    if f < -0.03: c[k]["closer"] += 1
print("families", len(homes)); print("kind | n | both | only now | only main | neither | further | closer | moved | most further")
for k in sorted(c):
    print(k, "|", sum(c[k][x] for x in ("both", "only now", "only main", "neither")), *[f"| {c[k][x]}" for x in ("both", "only now", "only main", "neither", "further", "closer")], f"| {moved[k]} | {worst[k]:.2f}")
for k in sorted(lose):
    for f, m, n, l, h in sorted(lose[k], key=lambda x: -x[0])[:4]:
        print("loser", k[:2], f"| {f:.2f} | main {m:.2f} | now {n:.2f} | law {l:.2f} | {h['filers']} | {h['others']} | {h['kids']}")

V = "policyengine_us/variables/gov/states/nh/dhhs/ccap/nh_ccap_filers_are_parents.py"; T = "policyengine_us/tests/policy/baseline/gov/states/nh/dhhs/ccap/"
LAST = "& (has_income | is_no_child | is_near_in_age)"
EDITS = {
    "nothing undone": [],
    "the new line back to income only": [(LAST, "& has_income")],
    "without the entries": [(LAST, "& (has_income | is_near_in_age)")],
    "without the ages": [(LAST, "& (has_income | is_no_child)")],
    "without the income": [(LAST, "& (is_no_child | is_near_in_age)")],
    "no question about income at all": [(LAST, "")],
    "13 years younger counts as near": [("is_near_in_age = (age > oldest_filer - MIN_YEARS_APART)", "is_near_in_age = (age >= oldest_filer - MIN_YEARS_APART)")],
    "12 years younger doesn't count as near": [("is_near_in_age = (age > oldest_filer - MIN_YEARS_APART)", "is_near_in_age = (age > oldest_filer - MIN_YEARS_APART + 1)")],
    "13 years older counts as near": [("has_partner_age = (age < oldest_filer + MIN_YEARS_APART)", "has_partner_age = (age <= oldest_filer + MIN_YEARS_APART)"), ("        age < oldest_filer + MIN_YEARS_APART\n    )\n    is_no_child", "        age <= oldest_filer + MIN_YEARS_APART\n    )\n    is_no_child")],
    "12 years older doesn't count as near": [("        age < oldest_filer + MIN_YEARS_APART\n    )\n    is_no_child", "        age < oldest_filer + MIN_YEARS_APART - 1\n    )\n    is_no_child")],
}
t = trees["head"]; file = pathlib.Path(t) / V; whole = file.read_text()
for name, edits in EDITS.items():
    text = whole
    for old, new in edits:
        assert text.count(old) == 1, (name, text.count(old)); text = text.replace(old, new)
    file.write_text(text)
    r = subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{CORE!r}, {t!r}]
os.chdir({t!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({t!r}, {T!r}, n) for n in ("nh_ccap.yaml", "nh_ccap_filers_are_parents.yaml")], {{'verbose': False}}))"""], capture_output=True, text=True)
    lines = r.stdout.splitlines()
    print("EDIT", name, "| rc", r.returncode, "|", next((x.strip("= ") for x in reversed(lines) if " passed" in x or " failed" in x), "no count"), flush=True)
    for x in lines:
        if re.search(r"^_{3,}.*_{3,}$|^E .*(differs|AssertionError)", x): print("     ", x.strip("_ ")[:230])
file.write_text(whole)
print("SUMMARY: check count", "HAND DIFFERS" if bad else "done")
