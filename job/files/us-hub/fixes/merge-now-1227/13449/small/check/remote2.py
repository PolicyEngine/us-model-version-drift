"""On a GitHub runner: main, the pull request at 1322a0f12a and at the new commit, both joined with the newest main (trees proven); D.C.'s tests at the join; and a second set of made-up homes against a hand rule."""
import os, pathlib, re, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); OUT = pathlib.Path("/w/tmp/second"); OUT.mkdir(parents=True, exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
TREES = {n: f"/w/s-{n}" for n in ("main", "before", "now")}; MAIN = TREES["main"]; subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(4):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(MAIN, "checkout", "-q", "FETCH_HEAD"); assert git(MAIN, "rev-parse", "HEAD") == word("base")
for name in ("before", "now"):
    git(MAIN, "worktree", "add", "-q", "--detach", TREES[name], "HEAD"); git(TREES[name], "apply", "--index", str(F / f"{name}.patch")); have = git(TREES[name], "write-tree")
    print(name, word(f"{name}.head"), "joined with main", word("base"), ": is the expected tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"): sys.exit("another tree")
NOW = TREES["now"]; test = f"import os, sys\nsys.path[:0] = [{CORE!r}, {NOW!r}]\nos.chdir({NOW!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NOW!r}, 'policyengine_us/tests/policy/baseline/gov/states/dc/dhs')], {{'verbose': False}}))"
jobs = {f"homes at {n}": [sys.executable, "-I", "-B", str(F / "worker2.py"), t, CORE, n, str(OUT / f"{n}.json"), str(F)] for n, t in TREES.items()}; jobs["D.C.'s tests at the join"] = [sys.executable, "-I", "-B", "-c", test]; bad = []; running = {}
for i, (n, a) in enumerate(jobs.items()): log = OUT / f"log{i}"; running[n] = (subprocess.Popen(a, stdout=open(log, "w"), stderr=subprocess.STDOUT), log)
for n, (p, log) in running.items():
    p.wait(); text = log.read_text(errors="replace"); print(f"##### {n}: exit {p.returncode}\n", "\n".join(text.splitlines()[-12:])[:3000] if not p.returncode else text[-5000:], flush=True); bad += [n] * bool(p.returncode)
if not [n for n in bad if n.startswith("homes")]: r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare2.py"), str(OUT), str(F)], capture_output=True, text=True); print(r.stdout, r.stderr[-3000:], flush=True); bad += ["comparison"] * bool(r.returncode)
print("SUMMARY of the job:", "FAILED " + ", ".join(bad) if bad else "all steps ran and passed"); sys.exit(1 if bad else 0)
