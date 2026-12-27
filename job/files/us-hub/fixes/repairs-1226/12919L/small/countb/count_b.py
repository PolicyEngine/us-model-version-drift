"""On a GitHub runner: draw 2,464 made-up New Mexico returns again, run them on main, on the public commit and on the new commit, one version after the other,
compare all three with the lawful amounts and print counts and at most 200 losers. Then run the new cases on each version and without each condition, and check the formulas."""
import collections, json, os, pathlib, subprocess, sys, time

C = pathlib.Path(os.environ["COUNTDIR"]); sys.path.insert(0, str(C))
from homes import WORKER, draw, named

CORE = next(p for p in sys.path if "/runtime/core-" in p)
W = pathlib.Path("/w/tmp/countb"); W.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]
FILERS = "policyengine_us/variables/gov/states/nm/tax/income/_filers.py"
CASES = "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income/deductions/nm_net_capital_gains_deduction.yaml"
say = lambda *a: print(*a, flush=True)


def tree(name, sha, patch=None):
    t = W / name; git = lambda *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", str(t)], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(patch)); have = git("write-tree"); assert have == word("new_tree.txt"), "another tree"; say(name, "tree:", have)
    return t


def python(t, code, *args):
    start = f"import os, sys\nsys.path[:0] = [{CORE!r}, {str(t)!r}]\nos.chdir({str(t)!r})\n"
    return subprocess.run([sys.executable, "-I", "-B", "-c", start + code, *map(str, args)], capture_output=True, text=True)


trees = {"main": tree("main", word("c_main.txt")), "public": tree("public", word("c_public.txt")), "new": tree("new", word("c_public.txt"), C / "new.patch")}
# 1. The households: the named ones, each by itself, then the count (returns with the same entries share a calculation), then 42 of them alone.
calls, drawn, groups = named(), draw(), {}
assert len(drawn) == 2464
for n, x in enumerate(drawn):
    groups.setdefault((x["year"], x["status"] is None, x["agi"] is None, "head_of_household_eligible" in x["more"]), []).append(n)
jobs = [*calls.values(), *([drawn[n] for n in g] for g in groups.values()), *([x] for x in drawn[:42])]
(W / "jobs.json").write_text(json.dumps(jobs)); got = {}
for name, t in trees.items():
    began = time.time(); done = python(t, WORKER, W / "jobs.json", W / f"{name}.json")
    assert done.returncode == 0, (name, done.stderr[-2000:])
    got[name] = json.loads((W / f"{name}.json").read_text()); say(name, "ran", round(time.time() - began), "s")
say("\nNAMED: deduction / state tax after credits, for each return: main, public, new")
for n, label in enumerate(calls):
    say(f"{label}: " + "  ;  ".join(" | ".join(f"{d:,.2f} / {t:,.2f}" for d, t in zip(*got[name][n])) for name in trees))
values = {name: {} for name in trees}
for name in trees:
    for g, (deduction, owed) in zip(groups.values(), got[name][len(calls):]):
        at = 0
        for n in g:
            size = len(drawn[n]["units"]); values[name][n] = (deduction[at : at + size], owed[at : at + size]); at += size
    alone = got[name][len(calls) + len(groups):]
    say(f"ALONE AGAINST TOGETHER on {name}: 42 households, different:", sum(any(abs(a - b) > 0.02 for x, y in zip(alone[n], values[name][n]) for a, b in zip(x, y)) for n in range(42)))
tab, losers = collections.defaultdict(collections.Counter), []
for n, x in enumerate(drawn):
    for part, word_ in ((0, "D"), (1, "F")):
        law = [v[part] for v in x["law"]]
        if None in law: continue
        far = {name: max(abs(a - b) for a, b in zip(values[name][n][part], law)) for name in trees}; ok = {name: far[name] < 0.02 for name in trees}
        apart = lambda a, b: max(abs(i - j) for i, j in zip(values[a][n][part], values[b][n][part])) > 0.02
        for kind in (x["kind"], "All"):
            c = tab[kind]; c[word_, "n"] += 1; c[word_, ok["main"], ok["new"]] += 1; c[word_, "before", ok["main"], ok["public"]] += 1
            c[word_, "further"] += far["new"] > far["main"] + 0.02; c[word_, "before further"] += far["public"] > far["main"] + 0.02
            c[word_, "moved"] += apart("new", "main"); c[word_, "step"] += apart("new", "public")
            back = ok["public"] and not ok["main"] and not ok["new"]; c[word_, "back"] += back; c[word_, "back at main"] += back and not apart("new", "main")
            if back: c[word_, "largest"] = max(c[word_, "largest"], round(far["new"], 2))
        if far["new"] > far["main"] + 0.02 or ok["main"] and not ok["new"]: losers.append((round(far["new"] - far["main"], 2), x["kind"], word_, x["year"], json.dumps(x["people"]), x["agi"], law, values["main"][n], values["new"][n]))
say("\nCOUNT: deduction (D) and state tax after credits (F), each: n; right in both, only now, only on main, in neither; further than main | the commit before: the same four; further | moved from main; moved since the commit before; right only at the commit before, of those back at main's amount; largest distance among these")
four = lambda c, q, *z: " ".join(str(c[(q, *z, a, b)]) for a, b in ((True, True), (False, True), (True, False), (False, False)))
for kind, c in tab.items():
    if kind != "All": say(f"{kind} || " + " || ".join(f"{q} {c[q, 'n']}; {four(c, q)}; {c[q, 'further']} | {four(c, q, 'before')}; {c[q, 'before further']} | {c[q, 'moved']}; {c[q, 'step']}; {c[q, 'back']}, {c[q, 'back at main']}; {c[q, 'largest']}" for q in "DF"))
c = tab["All"]; say("All || " + " || ".join(f"{q} {c[q, 'n']}; {four(c, q)}; {c[q, 'further']} | {four(c, q, 'before')}; {c[q, 'before further']} | {c[q, 'moved']}; {c[q, 'step']}; {c[q, 'back']}, {c[q, 'back at main']}; {c[q, 'largest']}" for q in "DF"))
losers.sort(key=lambda z: -z[0]); say(f"\nLOSERS (further from the law than main, or right only on main): {len(losers)}")
for x in losers[:200]: say(x)
# 2. The cases that this commit adds or changes, on each version, and on the new one without each condition.
import yaml
load = lambda t: {c["name"]: c for c in yaml.safe_load((t / CASES).read_text())}
before, now, first = load(trees["public"]), load(trees["new"]), load(trees["main"])
assert not set(before) - set(now) and all(now[n] == c for n, c in first.items()), "a case is gone or changed"
chosen = [c for n, c in now.items() if before.get(n) != c]; path = W / "chosen.yaml"; path.write_text(yaml.safe_dump(chosen, sort_keys=False))
say("\nCASES in the file: main", len(first), "public", len(before), "new", len(now), "| added", len(set(now) - set(before)), "| changed since the public commit:", [n for n in before if now[n] != before[n]])
RULE = "two_filers = any_couple & joint & (head_entered | ~others_can_file)"
WITHOUT = {
    "without the joint status": (RULE, "two_filers = any_couple & (head_entered | ~others_can_file)"),
    "without the only couple": ("others_can_file = ~only_couple | tax_unit.any(~couple & ~much_younger)", "others_can_file = tax_unit.any(~couple & ~much_younger)"),
    "without the twelve years": ("others_can_file = ~only_couple | tax_unit.any(~couple & ~much_younger)", "others_can_file = ~only_couple"),
    "eleven years": ("YEARS_YOUNGER_THAN_SPOUSE = 12", "YEARS_YOUNGER_THAN_SPOUSE = 11"),
    "without the entered role": (RULE, "two_filers = any_couple & joint & ~others_can_file"),
}
source = (trees["new"] / FILERS).read_text()


def cases(t):
    done = python(t, f"""
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(path)!r}], {{'verbose': False}}))""")
    text = done.stdout + done.stderr
    names = [n["name"] for n in chosen if f"Test '{n['name']}'" in text]
    amounts = [" ".join(l.split())[:170] for l in text.splitlines() if "differs from" in l]
    last = next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-1500:])
    return last, names, amounts


for name, t in trees.items():
    last, names, amounts = cases(t); say(f"\nCASES on {name}: {last}"); [say("   failed:", n) for n in names]; [say("   ", a) for a in dict.fromkeys(amounts)]
for name, (old, new) in WITHOUT.items():
    assert source.count(old) == 1, name
    (trees["new"] / FILERS).write_text(source.replace(old, new)); last, names, amounts = cases(trees["new"]); say(f"\nCASES {name}: {last}"); [say("   failed:", n) for n in names]
(trees["new"] / FILERS).write_text(source)
# 3. The formula check of the locked core, new against main (the merge base).
core = W / "core"; lock = (trees["new"] / "uv.lock").read_text().split('name = "policyengine-core"\nversion = "')[1].split('"')[0]
subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", str(core), f"policyengine-core=={lock}"], check=True)
subprocess.run(["git", "-C", str(trees["new"]), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("c_main.txt")], check=True)
done = subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{str(core)!r}, {str(trees['new'])!r}]
os.chdir({str(trees['new'])!r})
from importlib.metadata import distribution
sys.argv = ["policyengine-core", "check-formulas", "--base-ref", {word("c_main.txt")!r}]
sys.exit(next(e for e in distribution("policyengine-core").entry_points if e.name == "policyengine-core").load()())"""], capture_output=True, text=True)
say(f"\nFORMULAS core {lock} check-formulas --base-ref {word('c_main.txt')}: rc {done.returncode}\n" + (done.stdout + done.stderr)[-3500:])
say("COUNT DONE")
