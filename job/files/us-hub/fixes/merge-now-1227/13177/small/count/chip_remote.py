"""On a GitHub runner: main, the earlier commit and the new commit side by side on made-up homes; then the formula checks against main."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time, traceback

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
MAIN, OLD, NEW = "/w/main-tree", "/w/old-tree", "/w/new-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda t, *a: subprocess.run(["git", "-C", t, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", MAIN], check=True)
for commit in ("base", "old"):
    for tried in range(3):
        if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word(commit)]).returncode:
            break
        time.sleep(20)
    if commit == "base":
        git(MAIN, "checkout", "-q", "FETCH_HEAD")
git(MAIN, "worktree", "add", "-q", "--detach", OLD, word("old"))
git(MAIN, "worktree", "add", "-q", "--detach", NEW, word("base"))
git(NEW, "apply", "--index", str(F / "change.patch"))
have = git(NEW, "write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git(NEW, "commit", "-q", "--no-verify", "-m", "the change")
print("ran at", word("head"), "and", git(OLD, "rev-parse", "HEAD"), "against main", git(MAIN, "rev-parse", "HEAD"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
WAVES = [[("main", "plain"), ("old", "plain")], [("new", "plain"), ("main", "pairs")], [("old", "pairs"), ("new", "pairs")], [("new", "single"), ("new", "defaults")]]
bad, began = [], time.time()
for wave in WAVES:
    running = {}
    for tree, mode in wave:
        log = open(T / f"{tree}-{mode}.log", "w")
        running[f"{tree} {mode}"] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/chip_calc.py", CORE, {"main": MAIN, "old": OLD, "new": NEW}[tree], str(T / f"{tree}-{mode}.json"), mode, HERE], stdout=log, stderr=subprocess.STDOUT, cwd="/w")
    bad += [f"count {n}" for n, p in running.items() if p.wait()]
    print("wave done after", round(time.time() - began), "s", flush=True)
for wave in WAVES:
    for tree, mode in wave:
        print("log", tree, mode, (T / f"{tree}-{mode}.log").read_text()[-1500:].strip(), flush=True)
print("##### formula and rules checks against main", flush=True)
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {NEW!r}]\nos.chdir({NEW!r})\n" + code]).returncode
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", word("base")]
    rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
    print("#####", " ".join(argv), "exit", rc, flush=True)
    bad += [" ".join(words)] * bool(rc)
EVIDENCE = False  # run 52339572694 did it at this commit: 22 of 66 cases fail with the old amounts, none with the new
if EVIDENCE: print("##### evidence: main's version of the eleven test files (the old amounts) on the new code; these cases must fail, and only in chip and the two net incomes", flush=True)
A = "policyengine_us/tests/policy/baseline/partners/analytics_coverage/"
FILES = [A + f for f in ("edge_cases/federal/composition/cash_health/federal.yaml", "edge_cases/federal/healthcare/aca_ptc/federal.yaml", "edge_cases/federal/healthcare/aca_ptc/ma.yaml", "edge_cases/federal/healthcare/chip/co.yaml",
                         "edge_cases/federal/healthcare/chip/federal.yaml", "edge_cases/federal/healthcare/chip/ks.yaml", "edge_cases/federal/healthcare/chip/ma.yaml", "edge_cases/federal/healthcare/chip/wa.yaml",
                         "edge_cases/federal/healthcare/medicaid/federal.yaml", "signatures/tx.yaml")] + ["policyengine_us/tests/policy/baseline/gov/hhs/medicaid/eligibility/categories/transitional/part_year_family_coverage.yaml"]
for label, commit in (("old amounts", word("base")), ("new amounts", "HEAD")) if EVIDENCE else ():
    git(NEW, "checkout", "-q", commit, "--", *FILES)
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {NEW!r}]
os.chdir({NEW!r})
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, f) for f in {FILES!r}], {{'verbose': False}}))"""
    out = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    lines = (out.stdout + out.stderr).replace(NEW + "/", "").split("\n")
    print("#####", label, "exit", out.returncode, "|", next((x for x in reversed(lines) if " passed" in x or " failed" in x), "no last line"), flush=True)
    if label == "old amounts":
        print("\n".join(x[:260] for x in lines if x.startswith("FAILED") or "differs" in x or "is not equal" in x)[:16000], flush=True)
    else:
        bad += ["the eleven files"] * bool(out.returncode)
        if out.returncode:
            print("\n".join(lines)[-6000:], flush=True)
if not any(b.startswith("count") for b in bad):
    sys.path.insert(0, HERE)
    import chip_compare, chip_homes  # noqa: E402, E401

    runs = {f"{t} {m}": json.loads((T / f"{t}-{m}.json").read_text()) for wave in WAVES for t, m in wave}
    try:
        bad += chip_compare.show(chip_homes.all_homes(), runs)
    except Exception:
        traceback.print_exc()
        bad.append("comparison")
        print("chip by home (id main old new):", " ; ".join(" ".join(str(runs[f"{t} plain"][i].get("chip")) for t in ("main", "old", "new")) for i in runs["new plain"]), flush=True)
print("SUMMARY: count complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
