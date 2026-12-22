"""Run the test file with the coverage list as it is on main. For a throwaway checkout only."""
import pathlib, subprocess, sys
W = pathlib.Path("/w/us-hub/fixes/basic-health-1222/ws"); A = "gov/hhs/medicaid/eligibility/categories/adult"
p = W / f"repo/policyengine_us/parameters/{A}/child_coverage/qualifying_coverage.yaml"; s = p.read_text(); line = "    - basic_health_program_enrolled\n"
assert sys.platform == "linux" and s.count(line) == 1; p.write_text(s.replace(line, ""))
r = subprocess.run([sys.executable, str(W / "run_yaml.py"), str(W / "repo"), f"policyengine_us/tests/policy/baseline/{A}/meets_medicaid_adult_group_child_coverage_requirement.yaml"], cwd=W, capture_output=True, text=True)
print("\n".join(l for l in (r.stdout + r.stderr).splitlines() if "Case" in l or "passed" in l or "failed" in l or "Error" in l)[-5000:]); print("rc", r.returncode)
