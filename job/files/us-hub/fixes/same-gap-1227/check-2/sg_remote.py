"""On a GitHub runner: for each change, calculate the same true families, entered in every way, before the change and on main."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(__file__).resolve().parent
MAIN = "ef7a17f70f204b50a2faabc86fedf88c5f4ed8dd"
BEFORE = {"SNAP": "62ff75695e54a926bac00d128b5e7dba8bc3a084", "NJ": "dcee96de5c67bae12d63a5778285944d425d07ea",
          "NC": "a4fc4e718447702915951098a33ce630341a5471", "AZ": "62e134339e115e689b3e89ae304ccc8736f76578",
          "HEAP": "e5f43891108ddefe07fde9817f33979efeea7ca3", "UI": "13d4d55ddfb791393eae80fc9b2bfe282a133534"}
ONLY = os.environ.get("ONLY", "UI,HEAP,SNAP").split(",")
LIMIT, REPAIR = os.environ.get("LIMIT", "0"), os.environ.get("REPAIR", "")
WORK = pathlib.Path("/w/sg-work"); WORK.mkdir(exist_ok=True)
tree = "/w/sg-tree"
subprocess.run(["git", "init", "-q", tree], check=True)


def checkout(sha):
    for tried in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "-f", "FETCH_HEAD"], check=True)
    got = subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert got == sha, (got, sha)


def go(stage, program):
    code = (f"import os, sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}, {str(F)!r}]\nos.chdir({tree!r})\n"
            f"sys.argv = [{str(F / 'sg.py')!r}, {stage!r}, {program!r}, {tree!r}, {str(WORK)!r}, {LIMIT!r}]\nrunpy.run_path(sys.argv[0], run_name='__main__')")
    t = time.time()
    if stage == "compare":
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
        rc, n = done.returncode, 0
        for x in done.stdout.splitlines():
            if x.startswith(("TOTAL", "####", "PP")) or ("lost by the repair" in x and " law [" in x):
                n += 1
                if n < 170:
                    print(x[:700])
        print(done.stderr[-1500:], flush=True)
    else:
        rc = subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
    print(f"STAGE {program} {stage} rc {rc} {time.time() - t:.0f} s", flush=True)
    return rc


bad = 0
print("core", CORE.rsplit("-", 1)[-1], "main", MAIN, "programs", ONLY, "limit", LIMIT, "repair", REPAIR or "none", flush=True)
for program in ONLY:
    checkout(BEFORE[program])
    bad |= go("before", program)
checkout(MAIN)
for program in ONLY:
    bad |= go("main", program)
if REPAIR:
    done = subprocess.run([sys.executable, "-I", str(F / REPAIR), tree])
    print("REPAIR applied rc", done.returncode, flush=True)
    for program in ONLY:
        bad |= go("repair", program)
for program in ONLY:
    bad |= go("compare", program)
sys.exit(0)
