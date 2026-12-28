"""On a GitHub runner: main as it is and the change side by side on made-up homes, then the formula check, on the exact tree of the commit."""
import importlib.metadata, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
HERE = str(pathlib.Path(__file__).resolve().parent)
NEW, OLD, COND = "/w/change-tree", "/w/start-tree", "/w/condition-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a, at=NEW: subprocess.run(["git", "-C", at, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", NEW], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", NEW, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
MAIN = git("rev-parse", "HEAD")
git("worktree", "add", "-q", "--detach", OLD, MAIN)
git("worktree", "add", "-q", "--detach", COND, MAIN)
for at, name in ((NEW, "change"), (COND, "condition")):
    git("apply", "--index", str(F / f"{name}.patch"), at=at)
    have = git("write-tree", at=at)
    print("tree", have, f"is the {name} commit's tree:", have == word(f"{name}.tree"), flush=True)
    if have != word(f"{name}.tree"):
        sys.exit("another tree")
git("commit", "-q", "--no-verify", "-m", "change")
print("ran at", word("head"), "against main", word("base"), "core", next(d.version for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core"), flush=True)
T = pathlib.Path("/w/count")
T.mkdir(exist_ok=True)
jobs = {"before": (OLD, "plain"), "now": (NEW, "plain"), "condition": (COND, "plain"), "defaults": (NEW, "defaults"), "alone": (NEW, "alone")}
bad = []


def together(names):
    running = {}
    for n in names:
        tree, mode = jobs[n]
        running[n] = subprocess.Popen([sys.executable, "-I", "-B", f"{HERE}/ca_calc.py", CORE, tree, str(T / f"{n}.json"), mode, HERE], stdout=open(T / f"{n}.log", "w"), stderr=subprocess.STDOUT, cwd="/w")
    for n, p in running.items():
        if p.wait():
            bad.append(f"count {n}")


together(("before", "now"))
together(("condition", "defaults"))
together(("alone",))
for n in jobs:
    print("log", n, (T / f"{n}.log").read_text()[-1500:].strip(), flush=True)
sys.path.insert(0, HERE)
import ca_compare  # noqa: E402
import ca_homes as H  # noqa: E402

if not bad:
    bad += ca_compare.show(H.all_homes(), {n: json.loads((T / f"{n}.json").read_text()) for n in jobs})
sys.stdout.flush()
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {NEW!r}]\nos.chdir({NEW!r})\n" + code]).returncode
entry = next(e for d in importlib.metadata.distributions(path=[CORE]) if d.metadata["Name"] == "policyengine-core" for e in d.entry_points if e.name == "policyengine-core")
module, name = entry.value.split(":")
for words in (["check-formulas"], ["rules", "guard"]):
    argv = ["policyengine-core", *words, "--base-ref", MAIN]
    rc = run(f"sys.argv = {argv!r}\nfrom {module} import {name} as command\nsys.exit(command())")
    print("#####", " ".join(words), "against main", word("base"), "exit", rc, flush=True)
    if rc:
        bad.append(" ".join(words))
yaml = (F / "tests.txt").read_text().split()
if run(f"""from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({NEW!r}, p) for p in {yaml!r}], {{'verbose': False}}))"""):
    bad.append("YAML")
print("SUMMARY: run complete |", "FAILED: " + ", ".join(bad) if bad else "all passed", flush=True)
sys.exit(1 if bad else 0)
