"""On a GitHub runner: core's check-formulas and check-usage for the two changes of this folder, each on its own tree, against the base commit."""
import os, pathlib, subprocess, sys
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
base = (F / "base").read_text().split()[0]
git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base)
bad = 0
for name in ("la", "fl"):
    git("checkout", "-q", "-f", base); git("clean", "-fdq")
    git("apply", "--index", str(F / f"{name}.patch"))
    have = git("write-tree"); want = (F / f"{name}.tree.txt").read_text().split()[0]
    print(name, "tree", have, "is the commit's tree:", have == want, flush=True)
    git("-c", "user.name=x", "-c", "user.email=x@example.com", "commit", "-q", "-m", name)
    for check in ("check-formulas", "check-usage"):
        code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = ['policyengine-core', {check!r}, '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
        r = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True, cwd=TREE)
        print("#####", name, check, "rc", r.returncode, "\n", (r.stdout + r.stderr)[-2500:], flush=True); bad |= r.returncode
print("SUMMARY: formula checks", "FAILED" if bad else "passed"); sys.exit(1 if bad else 0)
