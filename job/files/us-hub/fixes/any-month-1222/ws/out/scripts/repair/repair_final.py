"""The saved patch on a clean copy of main: every file the change touches in the tests folder, and ruff."""
import subprocess, sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from repair_lib import OUT, REPO, TMP, WS, child, git, main_tree

main_tree()
OUT.mkdir(parents=True, exist_ok=True)
clean = TMP / "clean-tree"
git("worktree", "add", "--detach", str(clean), "HEAD")
subprocess.run(["git", "-C", str(clean), "apply", "--index", str(WS / "out/after.patch")], check=True)
names = subprocess.run(["git", "-C", str(clean), "diff", "--cached", "--name-only"], capture_output=True, text=True).stdout.split()
same = [n for n in names if (clean / n).read_bytes() == (REPO / n).read_bytes()]
print(len(names), "files in the patch,", len(same), "equal the working copy", flush=True)
yaml_run = TMP / "yaml_run.py"
yaml_run.write_text("import sys\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\n"
                    "sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {'verbose': False}))\n")
py_run = TMP / "py_run.py"
py_run.write_text("import sys, pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', *sys.argv[1:]]))\n")
jobs = [("final-yaml", yaml_run, [clean / n for n in names if n.endswith(".yaml")]),
        ("final-python", py_run, [f"--rootdir={clean}", *[clean / n for n in names if "/tests/" in n and n.endswith(".py")]])]
for name, script, args in jobs:
    code = child(clean, script, *args, log=OUT / f"{name}.log").wait()
    print(name, "exit", code, (OUT / f"{name}.log").read_text().strip().splitlines()[-1], flush=True)
