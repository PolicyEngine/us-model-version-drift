"""On a GitHub runner: core's checks of formulas and of core's use, a local commit against its base on GitHub. US + core hub, 30 December 2026."""
import os, pathlib, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/check-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base"))
git("checkout", "-q", "-b", "check", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
print("the commit's tree:", git("write-tree") == word("tree.txt"), flush=True)
git("-c", "user.name=check", "-c", "user.email=check@example.com", "commit", "-q", "-m", "change")
bad = 0
for what in (["check-formulas", "--base-ref", word("base")], ["check-usage", "--base-ref", word("base")]):
    code = f"import sys, os; sys.path[:0] = [{CORE!r}]; os.chdir({TREE!r}); sys.argv = ['policyengine-core', *{what!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("CHECK", what[0], "code", done.returncode, "\n", (done.stdout + done.stderr)[-5000:], flush=True); bad |= done.returncode != 0
subprocess.run([sys.executable, "-m", "pip", "--version"]); subprocess.run(["uv", "tool", "run", "ruff", "format", "--check", *git("diff", "--name-only", word("base"), "HEAD", "--", "*.py").split()], cwd=TREE)
subprocess.run(["uv", "tool", "run", "ruff", "check", *git("diff", "--name-only", word("base"), "HEAD", "--", "*.py").split()], cwd=TREE)
sys.exit(bad)
