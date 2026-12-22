"""Shared by the two drivers: extra checkouts of the same commit, and test runs in their own processes."""
import re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
HEAD = HERE.parents[1] / "repo"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
WORK = Path("/w/tmp/trees")
WORK.mkdir(parents=True, exist_ok=True)
T = "policyengine_us/tests/policy/baseline/gov/irs/income/taxable_income/deductions/qbid"
I = "policyengine_us/tests/policy/baseline/gov/irs/integration/qbid.yaml"
changed = [line[3:] for line in subprocess.run(["git", "-C", HEAD, "status", "--short", "-uall"], check=True, capture_output=True, text=True).stdout.splitlines()]
changed = [f for f in changed if f.startswith(("policyengine_us/", "changelog.d/"))]
print("changed files", changed, flush=True)


def tree(name, edits=(), files=()):
    path = WORK / name
    subprocess.run(["git", "-C", HEAD, "worktree", "add", "-q", "--detach", path, "HEAD"], check=True)
    for file in files:
        shutil.copy(HEAD / file, path / file)
    for file, old, new in edits:
        text = (path / file).read_text()
        assert text.count(old) == 1, (name, file, text.count(old), old)
        (path / file).write_text(text.replace(old, new))
    return path


def job(name, code, cwd):
    start = time.time()
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], cwd=cwd, capture_output=True, text=True)
    text = done.stdout + "\n" + done.stderr
    (HERE / f"log_{name}.txt").write_text(text)
    failed = sorted(set(re.findall(r"^(?:FAILED|ERROR) (.*)$", text, re.M)))
    summary = [line.strip("= ") for line in text.splitlines() if re.search(r"\d+ (passed|failed|error)", line)][-1:]
    return f"{name}: rc {done.returncode}, {time.time() - start:.0f} s | {summary} | " + " | ".join(f[-160:] for f in failed[:12])


def script(name, path, file):
    code = "import sys,runpy; sys.path[:0]=[%r,%r]; sys.argv=%r; runpy.run_path(sys.argv[0], run_name='__main__')" % (CORE, str(path), [str(HERE / file), str(path), str(HERE / f"answers_{name}.npz")])
    return f"model_{name}", code, HERE


def yaml(name, path, targets):
    code = ("import sys; sys.path[:0]=[%r,%r]; import policyengine_us; assert policyengine_us.__file__.startswith(%r), policyengine_us.__file__; "
            "from policyengine_core.tools.test_runner import run_tests; from policyengine_us import CountryTaxBenefitSystem; "
            "sys.exit(run_tests(CountryTaxBenefitSystem(), %r, {'verbose': False}))") % (CORE, str(path), str(path) + "/", [str(path / t) for t in targets])
    return name, code, path


def pytest(name, path, targets):
    code = ("import sys; sys.path[:0]=[%r,%r]; import policyengine_us, pytest; assert policyengine_us.__file__.startswith(%r); "
            "sys.exit(pytest.main(['-q','-rfE','-p','no:cacheprovider','--rootdir=%s',*%r]))") % (CORE, str(path), str(path) + "/", path, [str(path / t) for t in targets])
    return name, code, path
