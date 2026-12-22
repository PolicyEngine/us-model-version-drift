"""Run the Python invariant tests that read state income tax, one file per process."""
import pathlib, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[3]
PATHS = sys.path[:3]
CODE = f"import sys; sys.path[:0]={PATHS!r}\nimport pytest\nsys.exit(pytest.main(['-q','-p','no:cacheprovider',sys.argv[1]]))"
worst = 0
for name in ("core/test_state_income_tax_accounting_invariants.py", "core/test_state_tax_head_spouse_swap_invariance.py", "core/test_dependent_elsewhere_head_spouse_swap_invariance.py", "core/test_override_branches.py", "core/test_marginal_rate_branches.py", "test_formulas_do_not_write_into_cached_arrays.py"):
    done = subprocess.run([sys.executable, "-I", "-B", "-c", CODE, str(WS / "repo/policyengine_us/tests" / name)], capture_output=True, text=True, cwd=WS)
    text = done.stdout + done.stderr
    worst = max(worst, done.returncode)
    print(f"== {name}: rc {done.returncode}", *[l[:260] for l in text.splitlines() if l.startswith(("FAILED", "ERROR"))][:10], *[l[:260] for l in text.splitlines()[-2:]], sep="\n", flush=True)
sys.exit(worst)
