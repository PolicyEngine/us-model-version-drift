"""On a GitHub runner: draw the made-up New Mexico households again from their generators, run them on main, on the public commit and on the new commit,
compare all three with the lawful amounts, and print counts and at most 200 losers. One version after the other. Nothing else comes back."""
import collections, hashlib, json, os, pathlib, re, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
C = pathlib.Path(os.environ["COUNTDIR"]); T = pathlib.Path("/w/tmp/count"); T.mkdir(parents=True, exist_ok=True)
word = lambda n: (C / n).read_text().split()[0]
# 1. the households
for n in ("gen2.py", "gen3.py", "gen4.py", "gen5.py", "gen.py", "gen_extra.py", "gen_old.py"):
    (T / n).write_text((C / n).read_text())
for n in ("gen2.py", "gen3.py", "gen4.py", "gen5.py", "gen.py", "gen_extra.py", "gen_old.py"):
    print(n, subprocess.run([sys.executable, "-I", n], cwd=T, check=True, capture_output=True, text=True).stdout.strip(), flush=True)
for line in (C / "hashes.txt").read_text().splitlines():
    h, n = line.split(); assert hashlib.sha256((T / n).read_bytes()).hexdigest() == h, n + " differs from the earlier draw"
print("the households are the same as in the earlier count", flush=True)
PROBE = "\n".join((T / n).read_text() for n in ("own2.yaml", "more.yaml", "kinds.yaml", "sib.yaml", "mine.yaml", "extra.yaml", "old.yaml")) + "\n" + (C / "hand.yaml").read_text()
CASES = len(re.findall(r"^- name:", PROBE, re.M))
# 2. the three versions
def tree(name, sha, patch=None, want=None):
    t = f"/w/tmp/{name}"; git = lambda *a: subprocess.run(["git", "-C", t, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", t], check=True)
    for _ in range(3):
        if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if patch:
        git("apply", "--index", str(patch)); have = git("write-tree"); assert have == word(want), "another tree"; print(name, "tree:", have, flush=True)
    (pathlib.Path(t) / "policyengine_us/tests/policy/probe.yaml").write_text(PROBE); return t
trees = {"main": tree("main", word("c_main.txt")), "public": tree("public", word("c_public.txt")), "new": tree("new", word("c_public.txt"), C / "new.patch", "new_tree.txt")}
def start(name):
    t = trees[name]; f = open(T / f"{name}.log", "w")
    return subprocess.Popen([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{CORE!r}, {t!r}]
os.chdir({t!r})
import policyengine_us, policyengine_core
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), ['{t}/policyengine_us/tests/policy/probe.yaml'], {{'verbose': False}}))"""], stdout=f, stderr=subprocess.STDOUT)
for name in ("main", "public", "new"):
    began = time.time(); start(name).wait(); print(name, "ran", round(time.time() - began), "s", flush=True)
# 3. the amounts
def read(name):
    t = (T / f"{name}.log").read_text(errors="replace"); arr, oth = {}, {}
    for x in re.finditer(r"Test '([^\n]*)':\n(.*?)(?=\n____|\n====|\n/w/)", t, re.S):
        g = re.search(r"@\d+: \[(.*?)\] differs from", x.group(2), re.S)
        if g and re.match(r"(OWN|MORE|KIND|SIB|MINE|XTRA|OLDR|HAND)", x.group(1)): arr[x.group(1)] = [float(v) for v in g.group(1).split()]
        else: oth[x.group(1)] = " ".join(x.group(2).split())[:300]
    n = {k: int(v) for v, k in re.findall(r"(\d+) (failed|passed|error)", t.strip().splitlines()[-1] + " " + next((l for l in reversed(t.splitlines()) if " passed" in l), ""))}
    print(f"{name}: {n} of {CASES} cases; other failures: {oth}", flush=True)
    assert n.get("failed", 0) + n.get("passed", 0) == CASES and not n.get("error"), (T / f"{name}.log").read_text()[-3000:]
    assert n.get("failed", 0) == len(arr) + len(oth), (len(arr), len(oth)); return arr
R = {n: read(n) for n in trees}
for h in ("HANDDISD", "HANDDISF", "HANDDISC", "HANDLOWD", "HANDLOWF", "HANDLOWC", "HANDSEPD", "HANDSEPF"): print(h, {n: r.get(h) for n, r in R.items()})
# 4. the count
B4 = ((True, True), (False, True), (True, False), (False, False)); losers = []; total = collections.defaultdict(collections.Counter)
SETS = (("The 5,848 households", ("own_key2.json", "more_key.json", "kinds_key.json", "sib_key.json")), ("The 1,008 households of the check", ("mine_key.json",)), ("Neighbours of the new edits", ("extra_key.json",)), ("A younger filer supports an older person", ("old_key.json",)))
for title, keys in SETS:
    tab = collections.defaultdict(collections.Counter)
    for f in keys:
        K = json.load(open(T / f)); own = f in ("mine_key.json", "extra_key.json", "old_key.json")
        for n, k in K.items():
            q = n[-1]
            if q not in ("DFCM" if own else "DTF"): continue
            w = k["want"]; v = {m: R[m].get(n, w) for m in R}; assert len({len(x) for x in v.values()} | {len(w)}) == 1, n; L = n[:-1] + "L"; i = 0
            lic = {m: R[m].get(L, K[L]["want"]) if q == "F" else [0] * len(w) for m in R}
            for num, x in enumerate(k["idx"]):
                kind = x[0]; s = len(x[1]) if own else x[1]; r = range(i, i + s); i += s
                if own: law = [w[j] - (0 if q != "F" or k["cl"][j] else lic["main"][j]) for j in r]; err = {m: [v[m][j] - l for j, l in zip(r, law)] for m in R}
                else: err = {m: [v[m][j] - w[j] + lic[m][j] for j in r] for m in R}
                ok = {m: max(map(abs, e)) < .06 for m, e in err.items()}; far = max(abs(a) - abs(b) for a, b in zip(err["new"], err["main"])); farp = max(abs(a) - abs(b) for a, b in zip(err["public"], err["main"]))
                step = max(abs(v["new"][j] - v["public"][j]) for j in r) > .06
                for g in (kind, "All"):
                    c = tab[g]; c[q, ok["main"], ok["new"]] += 1; c[q, "far"] += far > .06; c[q, "public far"] += farp > .06; c[q, "moved"] += max(abs(v["new"][j] - v["main"][j]) for j in r) > .06; c[q, "step"] += step; c[q, "was right"] += ok["public"] and not ok["new"]; c[q, "only now before"] += ok["public"] and not ok["main"] and not ok["new"] and not max(abs(v["new"][j] - v["main"][j]) for j in r) > .06; c[q, "largest"] = max(c[q, "largest"], round(max(map(abs, err["new"])), 2) if step else 0); c[q, "same as main"] += not max(abs(v["new"][j] - v["main"][j]) for j in r) > .06
                if far > .06 or ok["main"] and not ok["new"]: losers.append((round(far, 2), n, k["year"], kind, num + 1, "main error", [round(e, 2) for e in err["main"]], "new error", [round(e, 2) for e in err["new"]], str(x[1:])[:700]))
    print("\n## " + title + "\nfor each amount: both, only now, only main, neither; further than main; commit before further than main; moved from main; moved from the commit before; right at the commit before only; of those, back at main's amount; largest distance from the law among those moved since the commit before")
    for g, c in sorted(tab.items(), key=lambda z: z[0] == "All"):
        print(g + " | " + " | ".join(q + " " + " ".join(str(c[(q, *b)]) for b in B4) + f"; {c[q, 'far']}; {c[q, 'public far']}; {c[q, 'moved']}; {c[q, 'step']}; {c[q, 'was right']}; {c[q, 'only now before']}; {c[q, 'largest']}" for q in "DTFCM" if any(z[0] == q for z in c)))
losers.sort(key=lambda z: -z[0]); print(f"\nLOSERS (further from the law than main, or right only on main): {len(losers)}")
for x in losers[:200]: print(x)
# 5. the four changed test files of the new commit, run on main's code: which of the new cases fail there
import yaml
B = "policyengine_us/tests/policy/baseline/gov/states/nm/tax/income/"
names = lambda t, f: [c["name"] for c in yaml.safe_load((pathlib.Path(trees[t]) / B / f).read_text())]
for f in ("credits/nm_ctc_qualifying_children.yaml", "deductions/certain_dependents/nm_deduction_for_certain_dependents.yaml", "deductions/nm_medical_care_expense_deduction.yaml", "deductions/nm_net_capital_gains_deduction.yaml"):
    old, cases = names("main", f), names("new", f); t = trees["main"]; path = pathlib.Path(trees["new"]) / B / f
    done = subprocess.run([sys.executable, "-I", "-B", "-c", f"""import os, sys
sys.path[:0] = [{CORE!r}, {t!r}]
os.chdir({t!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{str(path)!r}], {{'verbose': False}}))"""], capture_output=True, text=True); text = done.stdout + done.stderr
    bad = [n for n in cases if f"Test '{n}'" in text]; last = next((l.strip(" =") for l in reversed(text.splitlines()) if " passed" in l or " failed" in l), text[-800:])
    print(f"\nNEW FILE ON MAIN {f}: {last} | cases {len(cases)}, on main {len(old)}, new {len(set(cases) - set(old))} | gone {sorted(set(old) - set(cases))} | older ones that fail {[n for n in bad if n in old]} | new ones that fail {sum(n not in old for n in bad)}")
    for n in bad: print("   fails on main:", n)
print("COUNT DONE")
