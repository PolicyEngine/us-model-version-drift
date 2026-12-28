"""On a GitHub runner: four versions of the model on the same made-up Ohio homes, entered in several ways, against the lawful payment; then the formula check."""
import collections, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).parent
sys.path.insert(0, str(F))
import homes as H

word = lambda n: (F / n).read_text().split()[0]
run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout.strip()
R = "/w/repo-main"
VERSIONS = {"2.276.19": word("old.txt"), "main": word("base.txt"), "44ea1e0740": word("before.txt"), "now": word("base.txt")}
run("git", "init", "-q", R)
for sha in dict.fromkeys(VERSIONS.values()):
    for tried in range(3):
        if not subprocess.run(["git", "-C", R, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
os.makedirs("/w/count", exist_ok=True)
out = {}
for n, sha in VERSIONS.items():
    tree = f"/w/tree-{n}"
    run("git", "-C", R, "worktree", "add", "-q", "--detach", tree, sha)
    if n == "now":
        run("git", "-C", tree, "apply", "--index", str(F / "change.patch"))
        print("now is the commit's tree:", run("git", "-C", tree, "write-tree") == word("tree.txt"), flush=True)
        run("git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "change")
    log = open(f"/w/count/{n}.log", "w")
    rc = subprocess.run([sys.executable, "-I", "-B", str(F / "worker.py"), tree, CORE, f"/w/count/{n}.json", str(F)], stdout=log, stderr=subprocess.STDOUT).returncode
    version = next(l for l in open(tree + "/pyproject.toml") if l.startswith("version"))
    print("#####", n, sha[:10], version.strip(), "rc", rc, "\n" + open(f"/w/count/{n}.log").read()[-3500:], flush=True)
    if not rc:
        out[n] = json.load(open(f"/w/count/{n}.json"))

homes = H.homes()
law = [H.law(h) for h in homes]
kind = [h["people"][0]["kind"] for h in homes]
free = [not any(p["age"] >= 60 or p["age"] <= 5 for p in h["people"]) for h in homes]
print("\nhomes", len(homes), "seed", H.SEED, "year", H.YEAR, "kinds", collections.Counter(kind), "| homes whose payment depends on the disability:", collections.Counter(k for k, f in zip(kind, free) if f))
income = [H.income(h) for h in homes]
for n in out:
    for key, got in out[n].items():
        if key != "named" and got:
            print(n, key, "| countable income differs from the hand sum in", sum(abs(a - b) > 0.05 for a, b in zip(got["income"], income)), "homes")
W = {"general": "is_disabled only", "false": "special entry true, or false on purpose", "documented": "special entry true, or the new no (older versions: false)"}
print("\n## homes by result: right, too high, too low, sum of the gaps in dollars a year")
for said in H.SAID:
    for stored in ("own entries only", "every blank stored"):
        key = f"{said}|{stored}"
        cols = {n: out[n][key]["paid"] for n in out if out[n].get(key)}
        for v in ("either entry, and a no", "only with a benefit", "only with a benefit, SSI unknown"):
            cols["by hand: " + v] = [H.by_hand(h, said, v) for h in homes]
        print("\n" + W[said], "|", stored)
        for n, paid in cols.items():
            gap = [p - l for p, l in zip(paid, law)]
            print(f"  {n:34} right {sum(g == 0 for g in gap):5} too high {sum(g > 0 for g in gap):4} too low {sum(g < 0 for g in gap):4} gaps ${sum(map(abs, gap)):,.0f} off by $1: {sum(abs(g) == 1 for g in gap)}")
        if "now" in cols:
            for n in list(cols)[:list(cols).index("now")]:
                if n != "now":
                    a, z = cols[n], cols["now"]
                    near = [abs(p - l) - abs(q - l) for p, q, l in zip(a, z, law)]
                    print(f"  {n} -> now: moved {sum(p != q for p, q in zip(a, z))}, nearer {sum(x > 0 for x in near)} (${sum(x for x in near if x > 0):,.0f}, most ${max(near):,.0f}), further {sum(x < 0 for x in near)} (${-sum(x for x in near if x < 0):,.0f}, most ${-min(near):,.0f})",
                          "| nearer:", dict(collections.Counter(k for k, x in zip(kind, near) if x > 0)), "| further:", dict(collections.Counter(k for k, x in zip(kind, near) if x < 0)))
print("\nhomes with a disability that decides the payment:", sum(f and k != "no disability" for k, f in zip(kind, free)))
print("\n## named homes: 2.276.19, main, 44ea1e0740, now, by law")
for i, (name, h) in enumerate(H.NAMED):
    for said in H.SAID:
        for stored in ("own entries only", "every blank stored"):
            print(name, "|", W[said], "|", stored, "|", *(out[n]["named"].get(f"{i}|{said}|{stored}", "-") if n in out else "-" for n in VERSIONS), "| law", H.law(h))
tree, base = "/w/tree-now", word("base.txt")
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
sys.stdout.flush()
rc = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
folders = ["policyengine_us/tests/policy/baseline/gov/states/oh/odjfs/liheap", "policyengine_us/tests/policy/baseline/gov/hhs/liheap"]
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {tree!r}]
os.chdir({tree!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {folders!r}], {{'verbose': False}}))"""
sys.stdout.flush()
tests = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
print("SUMMARY: check-formulas rc", rc, "| energy aid tests rc", tests, "| versions counted", len(out), "| commit", word("head.txt"))
sys.exit(rc or tests or len(out) < 4)
