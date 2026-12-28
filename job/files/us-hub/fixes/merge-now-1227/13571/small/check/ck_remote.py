"""On a GitHub runner: today's main and the change joined with it, side by side on a second reader's homes; then the formula checks and named test folders."""
import collections, importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
MAIN, NEW = "/w/main-tree", "/w/new-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD")
git(MAIN, "worktree", "add", "-q", "--detach", NEW, word("base"))
git(NEW, "apply", "--index", str(F / "new.patch"))
have = git(NEW, "write-tree")
print("tree", have, "is main joined with the commit:", have == word("new.tree"), flush=True)
if have != word("new.tree"):
    sys.exit("another tree")
git(NEW, "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("head"), "joined with main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)

T = pathlib.Path("/w/check")
T.mkdir(exist_ok=True)
bad, began = [], time.time()
for wave in ([("main", "plain"), ("new", "plain")], [("main", "fill"), ("new", "fill"), ("new", "alone")]):
    running = {}
    for tree, mode in wave:
        log = open(T / f"{tree}-{mode}.log", "w")
        running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/ck_calc.py", CORE, {"main": MAIN, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
    for tree, mode in wave:
        print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-500:].strip(), flush=True)
sys.path.insert(0, HERE)
import ck_homes  # noqa: E402

homes = ck_homes.all_homes()
load = lambda n: json.loads((T / f"{n}.json").read_text()) if (T / f"{n}.json").exists() else {}
main, new = load("main-plain"), load("new-plain")
yes = lambda v: [bool(x) for x in v["is_medicaid_eligible"]] if isinstance(v, dict) else v
words = lambda h: json.dumps(h["people"]).replace('"', "").replace("taxable_private_pension_income", "pension").replace("social_security_retirement", "ss").replace("bank_account_assets", "saved")

print("##### by hand: main | now | by law | category now | SSI | supplement", flush=True)
for h in homes:
    if h["kind"] == "hand":
        a, b = main[str(h["id"])], new[str(h["id"])]
        right = not isinstance(b, str) and all(b["is_medicaid_eligible"][i] in h["law"][i] for i in (0, 1))
        print(h["note"], h["year"], yes(a), yes(b), h["law"], b["medicaid_category"] if isinstance(b, dict) else "", b["ssi"] if isinstance(b, dict) else "", b["pa_ssp"] if isinstance(b, dict) else "", "" if right else "<-- NOT THE LAW", sep=" | ")
print("##### years 2011 to 2027: main | now", flush=True)
for h in homes:
    if h["kind"] == "year":
        a, b = main[str(h["id"])], new[str(h["id"])]
        print(h["year"], h["note"], yes(a), yes(b), [a["ssi"], a["pa_ssp"]] == [b["ssi"], b["pa_ssp"]] if isinstance(a, dict) and isinstance(b, dict) else "", "STOPS ONLY NOW" if isinstance(b, str) and isinstance(a, dict) else "", sep=" | ")
print("##### random homes", flush=True)
c, rows, ordinary, money = collections.Counter(), [], collections.Counter(), 0
for h in homes:
    if h["kind"] != "random":
        continue
    a, b = main[str(h["id"])], new[str(h["id"])]
    if isinstance(a, str) or isinstance(b, str):
        c["stops on main only" if isinstance(b, dict) else "stops now only" if isinstance(a, dict) else "stops on both"] += 1
        continue
    if [a["ssi"], a["pa_ssp"]] != [b["ssi"], b["pa_ssp"]]:
        c["SSI or supplement moves"] += 1
    if len(h["people"]) > 2 and a["is_medicaid_eligible"][2] != b["is_medicaid_eligible"][2]:
        c["the child moves"] += 1
    for i in (0, 1):
        p, q, law = bool(a["is_medicaid_eligible"][i]), bool(b["is_medicaid_eligible"][i]), h["law"][i]
        c["persons"] += 1
        name = "same" if p == q else "to yes" if q else "to no"
        if not law:
            c[f"outside these rules: {name}"] += 1
            if p != q:
                rows.append(("OUTSIDE", h, i, p, q, law, b))
            continue
        kind = "open by the entries" if len(law) > 1 else "right" if q == law[0] else "wrong"
        c[f"{kind}: {name}"] += 1
        if not h["unusual"]:
            ordinary[f"{kind}: {name}"] += 1
        if p != q:
            money += abs(a["medicaid"][i] - b["medicaid"][i])
        if kind == "wrong" and not h["young"][i] or kind == "wrong" and p != q or kind == "open by the entries" and p != q and p and not q:
            rows.append((kind, h, i, p, q, law, b))
print(dict(sorted(c.items())))
print("ordinary (lived there before, pensions, no costs, no help, nobody under 65):", dict(sorted(ordinary.items())))
print("sum of the moves in dollars", round(money))
print("##### rows: kind | main | now | law | who | home", flush=True)
for kind, h, i, p, q, law, b in sorted(rows, key=lambda r: (r[3] == r[4], r[0], r[1]["note"]))[:160]:
    print(kind, "MOVES" if p != q else "same", p, q, law, "ab"[i], h["year"], h["note"], b["medicaid_category"][i], b["ssi"][i], b["pa_ssp"][i], words(h), sep=" | ")
print("##### every blank plain input filled with its default, and alone", flush=True)
for title, one, two in (("main, filled against blank", main, load("main-fill")), ("now, filled against blank", new, load("new-fill")), ("now, alone against together", new, load("new-alone"))):
    names = {str(h["id"]): h for h in homes}
    moved = [k for k in two if yes(one[k]) != yes(two[k])]
    print(title, len(two), "homes,", len(moved), "differ", [names[k]["note"] for k in moved[:8]], [str(two[k])[:200] for k in moved[:3]])
a, b = load("main-fill"), load("new-fill")
print("filled, main to now:", [(h["note"], yes(a[str(h["id"])]), yes(b[str(h["id"])]), h["law"]) for h in homes if str(h["id"]) in b and yes(b[str(h["id"])]) != yes(new[str(h["id"])])][:20])

run = lambda code, tree=NEW: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code]).returncode
print("##### formula and rules checks against main", flush=True)
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for line in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *line, "--base-ref", word("base")]
    rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
    print("#####", " ".join(argv), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(line))
for line in (F / "tests.txt").read_text().splitlines():
    folders = line.split()
    if any(not (pathlib.Path(NEW) / f).exists() for f in folders):
        bad.append(f"missing {folders}")
    print("##### YAML", *folders, flush=True)
    if folders and run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {folders!r}], {{'verbose': False}}))"""):
        bad.append(f"YAML {folders[0]}")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
