"""On a GitHub runner: count made-up families on main and on the new commit, one calculation at a time. Prints counts, totals and at most 200 families."""
import collections, json, os, pathlib, re, shutil, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); C = F / "count"; TREE = "/w/change-tree"
STEPS = os.environ.get("STEPS", "count,old,cases,formulas").split(",")
sys.path.insert(0, str(C)); OUT = pathlib.Path("/w/count-out"); OUT.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD"); git("apply", "--index", str(F / "change.patch")); have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), "| commit", word("head"), "| main", word("base"), "| core", CORE.split("core-")[-1], flush=True)
if have != word("tree.txt"): sys.exit("another tree")
git("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
CCS = "policyengine_us/variables/gov/states/ok/dhs/ccs/eligibility"
def use(variant):   # main and the older commits differ from this commit's variables in these three files only
    for name in ("ok_ccs_income_eligible.py", "ok_ccs_enrolled.py", "ok_ccs_certified_assets.py"): shutil.copy(C / "variants" / variant / name, f"{TREE}/{CCS}/{name}")
def run(code, **kw): return subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code], **kw)
def yaml(files):
    return run(f"from policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), {[str(f) for f in files]!r}, {{'verbose': False}}))", capture_output=True, text=True)
bad = 0; same = lambda a, b: all(abs(x - y) < .006 for x, y in zip(a, b))
if "count" in STEPS:
    import fam
    if not fam.check(): sys.exit('the hand check failed')
    FAM = fam.families(); json.dump([fam.situation(g) for g in fam.groups(FAM)], open(OUT / "situations.json", "w"))
    pay = {}
    for v in ("main", "before", "trial", "head"):
        use(v); start = time.time()
        done = run(f"""import json
from policyengine_us import Simulation
out = {{}}
for s in json.load(open({str(OUT / 'situations.json')!r})):
    sim = Simulation(situation=s); months = [f'{{2026 + m // 12}}-{{m % 12 + 1:02d}}' for m in range(36)]
    table = [sim.calculate('ok_ccs', m) for m in months]
    for i, name in enumerate(s['spm_units']): out[name] = [round(float(t[i]), 4) for t in table]
json.dump(out, open({str(OUT / (v + '.json'))!r}, 'w'))""")
        if done.returncode: sys.exit(f"{v} failed")
        pay[v] = json.load(open(OUT / f"{v}.json")); print(f"{v}: {len(pay[v])} families, {time.time() - start:.0f} s", flush=True)
    use("head")
    for f in FAM: f.update({v: pay[v][f"f{f['id']}"] for v in pay})
    far = lambda f, v: any(abs(a - l) > abs(b - l) + .006 for a, b, l in zip(f[v], f["main"], f["law"]))
    near = lambda f, v: any(abs(a - l) < abs(b - l) - .006 for a, b, l in zip(f[v], f["main"], f["law"]))
    def show(name, G, v="head"):
        t = collections.Counter()
        for f in G: a, b = same(f["law"], f["main"]), same(f["law"], f[v]); t["both" if a and b else "now" if b else "main" if a else "neither"] += 1
        print(f"{name:42}", len(G), "| right in both", t["both"], "only now", t["now"], "only main", t["main"], "neither", t["neither"], "| moved", sum(not same(f[v], f["main"]) for f in G), "closer somewhere", sum(near(f, v) for f in G),
              "further somewhere", sum(far(f, v) for f in G), "of the named kind", sum(far(f, v) and f["named"] for f in G), "| neither and the same as main", sum(not same(f["law"], f[v]) and same(f[v], f["main"]) and not same(f["law"], f["main"]) for f in G), flush=True)
    for v, title in (("head", "THIS COMMIT"), ("before", "THE COMMIT BEFORE, for comparison"), ("trial", "THE REPAIR AS TRIED FIRST, for comparison")):
        print("#####", title)
        for k in fam.KINDS: show(k, [f for f in FAM if f["group"] == k], v)
        show("All", FAM, v); show("Exemption ends at a renewal", [f for f in FAM if any(x is not None for x in f["lapse"])], v); show("Enters ok_ccs_enrolled each time", [f for f in FAM if f["speaks"]], v)
    year = lambda f, a, b: [round(sum(f[a][12 * y:12 * y + 12]) - sum(f[b][12 * y:12 * y + 12]), 2) for y in range(3)]
    facts = lambda f: {k: f[k] for k in ("id", "size", "days", "style", "gap", "t", "recorded", "enrolled", "log", "lapse")} | {"kids": [(k["kind"], k["age"], k["care"], k.get("asks")) for k in f["kids"]], "income": [(m, x) for m, x in enumerate(f["income"]) if m == 0 or x != f["income"][m - 1]]}
    less = [f for f in FAM if any(a < b - .006 for a, b in zip(f["head"], f["main"]))]; early = [f for f in FAM if not same(f["head"][:13], f["main"][:13])]
    print("gets less than on main in a month:", len(less), "| moves before February 2027:", len(early))
    gain = max(((max(year(f, "head", "main")), f["id"]) for f in FAM)); print("largest gain in a year", gain, facts(FAM[gain[1]]))
    W = [f for f in FAM if far(f, "head")]; odd = [f for f in W if not f["named"]]
    top = max(((max(y for y in year(f, "head", "law")), f["id"]) for f in W), default=None); print("largest overpayment in a year among families further from the law", top, facts(FAM[top[1]]) if top else "")
    print("FURTHER, not the named kind:", len(odd)); bad |= bool(odd)
    for f in (odd + [f for f in W if f["named"]])[:120]: print("  FURTHER", "named" if f["named"] else "NOT NAMED", facts(f), "now-law", year(f, "head", "law"), "main-law", year(f, "main", "law"))
    # why the others are not right: one reason for each month
    why, big, fams = collections.Counter(), {}, collections.defaultdict(set)
    for f in FAM:
        sums = collections.defaultdict(float)
        for m in range(36):
            d = f["head"][m] - f["law"][m]
            if abs(d) < .006: continue
            K = f["kids"]; y = m // 12; ex = [f["exempt"][i][m] for i in range(len(K))]; idle = any(k["kind"] == "sibling" and not k["care"][y] and k["age"] + y < 13 for k in K)
            early = any(k["care"][y] and not k["care"][0] and m < f["since"][i] for i, k in enumerate(K))
            added = any(k["care"][y] and not k["care"][0] and k["asks"] == "in January" and m >= f["since"][i] for i, k in enumerate(K) if k["kind"] == "sibling")
            window = any(l is not None and l <= m <= l + 1 for l in f["lapse"])
            if early and d > 0: w = "days of a later child count from January, before its care was approved"
            elif any(ex) and d > 0: w = "the waiver also covers another child"
            elif any(ex): w = "copayment while a child is exempt, another child has no care" if idle else "copayment while a child is exempt, larger than the cost of the other children"
            elif added and d < 0: w = "care of a later child approved in January, before the renewal"
            elif window and d < 0: w = "renewal month and the next, exemption entered as ended"
            elif f["style"] == "sixth year" and d < 0: w = "exemption entered only to the child's fifth year"
            elif f["named"] and d > 0: w = "left and applied again in month 12"
            else: w = "other, too much" if d > 0 else "other, too little"
            fams[w].add(f["id"]); sums[w, y] += d
        for (w, y), v in sums.items():
            if abs(v) > abs(big.get(w, (0, 0))[0]): big[w] = (round(v, 2), f["id"])
    for w in sorted(fams, key=lambda w: -len(fams[w])):
        S = [FAM[i] for i in fams[w]]; print("REASON", w, "| families", len(S), "| of them the same as on main in every month", sum(same(f["head"], f["main"]) for f in S), "| of them further from the law than main", sum(far(f, "head") for f in S), "| largest in a year", big[w], facts(FAM[big[w][1]]))
    for f in [f for i, f in enumerate(FAM) if any(i in fams[w] for w in fams if w.startswith("other"))][:25]:
        print("  OTHER", facts(f), "now-law", year(f, "head", "law"), "main-law", year(f, "main", "law"), [(m, f["law"][m], f["main"][m], f["head"][m]) for m in range(36) if abs(f["law"][m] - f["head"][m]) > .006][:4])
if "old" in STEPS:
    use("head")
    for name in ("gen.py", "adopt.py"):
        done = subprocess.run([sys.executable, "-I", "-B", str(C / name)], capture_output=True, text=True); print("#####", name, done.returncode, (done.stdout + done.stderr[-600:])[:2500])
    done = yaml([OUT / "count_new.yaml", OUT / "adopt_new.yaml"]); print("3,520 and 300 families of the count before, amounts as saved, on this commit:", done.stdout.strip().splitlines()[-1:], "rc", done.returncode, flush=True); bad |= done.returncode
    if done.returncode: print(done.stdout[-3000:], done.stderr[-1500:])
if "cases" in STEPS:   # the test files of this commit on older code
    T = f"{TREE}/policyengine_us/tests/policy/baseline/gov/states/ok/dhs/ccs/"
    for v in ("head", "main", "older", "before", "trial"):
        use(v); done = yaml([T + "integration.yaml", T + "ok_ccs_income_eligible.yaml"] + ([F / "probe.yaml"] if (F / "probe.yaml").exists() else []))
        print("##### cases of this commit on:", v, "|", done.stdout.strip().splitlines()[-1:]); print("\n".join(l.strip()[:230] for l in done.stdout.splitlines() if l.strip().startswith("Test '") or " differs from " in l), flush=True)
        if v == "head": bad |= done.returncode
    use("head")
if "today" in STEPS:   # this change on top of today's main, with the core that main locks: the program's cases and the formula check
    NOW, now = "/w/today", word("today"); subprocess.run(["git", "init", "-q", NOW], check=True); g = lambda *a: subprocess.run(["git", "-C", NOW, *a], check=True, capture_output=True, text=True).stdout.strip()
    g("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", now); g("checkout", "-q", "FETCH_HEAD"); g("apply", "--index", str(F / "change.patch"))
    g("-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "-m", "change")
    lock = re.search(r'name = "policyengine-core"\nversion = "([^"]+)"', open(NOW + "/uv.lock").read()).group(1)
    new = f"/w/core-{lock}"; done = subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", new, f"policyengine-core=={lock}"], capture_output=True, text=True); print("##### today's main", now, "| core", lock, "| install rc", done.returncode, done.stderr[-300:], flush=True)
    CORE, TREE = new, NOW
    T = f"{TREE}/policyengine_us/tests/policy/baseline/gov/states/ok/dhs/"; done = yaml([T + "ccs", T + "liheap"]); print("cases on today's main with the change:", done.stdout.strip().splitlines()[-1:], done.stderr[-600:] if done.returncode else ""); bad |= done.returncode
    for command in (["check-formulas", "--base-ref", "HEAD^1"], ["rules", "guard", "--base-ref", "HEAD^1"]):
        done = run(f"import sys\nsys.argv = {['policyengine-core', *command]!r}\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())", capture_output=True, text=True)
        print(" ".join(command), "rc", done.returncode); print((done.stdout + done.stderr)[-2500:])
sys.exit(1 if bad else 0)
