"""The repository's test of monthly ages and its code-health tests, on this change."""
import os, subprocess, sys

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
CODE = "import sys, pytest; sys.path[:0] = [%r, %r]; sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--rootdir', %r, sys.argv[1]]))" % (sys.argv[1], REPO, REPO)
worst = 0
for path in ("policyengine_us/tests/core/test_age_in_month.py", "policyengine_us/tests/code_health"):
    done = subprocess.run([sys.executable, "-I", "-c", CODE, os.path.join(REPO, path)], cwd=REPO, capture_output=True, text=True)
    print("==", path, "rc", done.returncode)
    print("\n".join(done.stdout.splitlines()[-25:]))
    print(done.stderr[-1500:], flush=True)
    worst = max(worst, done.returncode)
sys.exit(worst)
