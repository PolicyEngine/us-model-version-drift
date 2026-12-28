"""On a GitHub runner: made-up homes at main, at 7e149d8fa7 and at the new commit (both joined with main) against a hand rule, core's formula check, and the first test files."""
import os, pathlib, re, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
TREES = {"main": "/w/t-main", "before": "/w/t-before", "now": "/w/t-now"}; MAIN = TREES["main"]
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(4):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD"); assert git(MAIN, "rev-parse", "HEAD") == word("base")
for name in ("before", "now"):
    git(MAIN, "worktree", "add", "-q", "--detach", TREES[name], "HEAD"); git(TREES[name], "apply", "--index", str(F / f"{name}.patch"))
    have = git(TREES[name], "write-tree"); print(name, word(f"{name}.head"), "joined with main", word("base"), ": is the expected tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"): sys.exit("another tree")
    git(TREES[name], "commit", "-q", "-m", "change")
bad = []; code_head = lambda tree: f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n"
def run(name, code, tree=TREES["now"], may_fail=False):
    t = time.time(); r = subprocess.run([sys.executable, "-I", "-B", "-c", code_head(tree) + code], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    last = next((x for x in reversed(r.stdout.splitlines()) if re.search(r"\b\d+ (passed|failed|error)", x)), "")
    print(f"##### {name}: exit {r.returncode}, {last}, {time.time() - t:.0f} s", flush=True)
    if r.returncode: print(r.stdout[-3500:], flush=True)
    elif not last: print(r.stdout[-1500:], flush=True)
    if r.returncode and not may_fail: bad.append(name)
for words in (["check-formulas"], ["rules", "guard"]):
    run("policyengine-core " + " ".join(words) + " --base-ref " + word("base"), f"from policyengine_core.scripts.policyengine_command import main\nsys.argv = ['policyengine-core', *{words!r}, '--base-ref', {word('base')!r}]\nsys.exit(main())")
YAML = "import policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(os.getcwd(), p) for p in {!r}], {{'verbose': False}}))"
T = "policyengine_us/tests/policy/baseline/gov/"
run("the change's test file", YAML.format([T + "aca/eligibility/aca_magi_fraction.yaml"]))
NM = [T + "states/nm/hca/premium_assistance"]
run("New Mexico premium assistance at the new commit", YAML.format(NM))
run("New Mexico premium assistance at 7e149d8fa7 (one failure expected)", YAML.format(NM), TREES["before"], True)
running = []
def finish():
    q, label, log = running.pop(0); q.wait(); text = pathlib.Path(log).read_text(errors="replace"); print(f"##### homes at {label}: rc {q.returncode}\n" + text[-500 if not q.returncode else -4000:], flush=True)
    if q.returncode: bad.append(f"homes at {label}")
for label, tree in TREES.items():
    if len(running) == 2: finish()
    log = OUT / f"{label}.log"; running.append((subprocess.Popen([sys.executable, "-I", "-B", str(F / "worker.py"), tree, CORE, label, str(OUT / f"{label}.json"), str(F)], stdout=open(log, "w"), stderr=subprocess.STDOUT), label, log))
while running: finish()
r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare.py"), str(OUT), str(F)], capture_output=True, text=True); print(r.stdout, r.stderr[-3000:], flush=True)
print("SUMMARY of the job:", "FAILED " + ", ".join(bad) if bad else "all steps ran", "| comparison rc", r.returncode)
sys.exit(1 if bad or r.returncode else 0)
