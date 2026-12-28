"""On a GitHub runner: main, dc71ccaf49 and the new commit joined with main (trees proven), and main and the new commit with #11520 on top: three sets of made-up homes judged by the law with the 7% fee limit, then the program's test folder with both changes."""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); OUT = pathlib.Path("/w/tmp/count"); OUT.mkdir(parents=True, exist_ok=True); word = lambda n: (F / n).read_text().split()[0]; bad = []
def git(tree, *a): return subprocess.run(["git", "-C", tree, "-c", "user.name=t", "-c", "user.email=t@example.org", *a], check=True, capture_output=True, text=True).stdout.strip()
T = {n: f"/w/t-{n}" for n in ("main", "dc71", "new", "m20", "n20")}; subprocess.run(["git", "init", "-q", T["main"]], check=True)
for tried in range(4):
    if not subprocess.run(["git", "-C", T["main"], "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
    time.sleep(20)
git(T["main"], "checkout", "-q", "FETCH_HEAD"); assert git(T["main"], "rev-parse", "HEAD") == word("base"); names = {}
for n, patches in (("dc71", ["dc71"]), ("new", ["new"]), ("m20", ["m20"]), ("n20", ["new", "m20"])):
    git(T["main"], "worktree", "add", "-q", "--detach", T[n], "HEAD"); [git(T[n], "apply", "--index", str(F / f"{p}.patch")) for p in patches]; names[n] = set(git(T[n], "diff", "--cached", "--name-only").split()); have = git(T[n], "write-tree")
    print(n, "files changed", len(names[n]), "| is the expected tree:", have == word(f"{n}.tree") if (F / f"{n}.tree").exists() else "two patches", flush=True)
    if (F / f"{n}.tree").exists() and have != word(f"{n}.tree"): sys.exit("another tree")
    git(T[n], "add", "-A"); git(T[n], "commit", "-q", "-m", "change")
print("files in both changes:", sorted(names["new"] & names["m20"]), flush=True)
for script, label in (("worker3.py", "w3"), ("worker2.py", "w2"), ("worker.py", "w1")):
    for some in (("main", "dc71", "new"), ("m20", "n20")):
        jobs = {n: subprocess.Popen([sys.executable, "-I", "-B", str(F / script), T[n], CORE, n, str(OUT / f"{label}-{n}.json"), str(F)], stdout=open(OUT / f"{label}-{n}.log", "w"), stderr=subprocess.STDOUT) for n in some}
        for n, p in jobs.items():
            r = p.wait(); print(f"##### {label} {n} exit {r}\n" + (OUT / f"{label}-{n}.log").read_text()[-(6000 if r else 1500):], flush=True); bad += [f"{label} {n}"] * bool(r)
if not bad: r = subprocess.run([sys.executable, "-I", "-B", str(F / "compare4.py"), str(OUT), str(F)], capture_output=True, text=True); print(r.stdout, r.stderr[-3000:], flush=True); bad += ["compare4"] * bool(r.returncode)
code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {T['n20']!r}]\nos.chdir({T['n20']!r})\nimport policyengine_us\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join(os.getcwd(), 'policyengine_us/tests/policy/baseline/gov/states/ma/eec')], {{'verbose': False}}))"
r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True); t = (r.stdout + r.stderr).splitlines(); print(f"##### MA child care folder, new commit with #11520: exit {r.returncode}", *[x[:300] for x in t if "passed" in x or x.startswith(("FAILED", "E  "))][-20:], sep="\n", flush=True); bad += ["tests with #11520"] * bool(r.returncode)
print("SUMMARY of run 2:", "FAILED " + ", ".join(bad) if bad else "counts ran, tests passed"); sys.exit(1 if bad else 0)
