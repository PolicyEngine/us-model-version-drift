"""Run the two threshold test files against one-line breaks, without touching the checkout."""
import importlib.abc, importlib.util, os, subprocess, sys
R = "/w/us-hub/fixes/core-empty-band-1222/ws/repo"; N = "policyengine_core.parameters.parameter_scale"
M = [("empty.add(left)", "empty.add(right)"), ("and start <= str(instant)", "and True"), ("and (end is None or str(instant) < end)", "and True"),
     ("if file_path else ()", "if True else ()"), ('if value == "rate" or self.metadata.get("type") == "single_amount":', "if True:"),
     ("(left, right) == (i, j)", "True"), ("str(instant) < end)", "str(instant) <= end)"), ("for j in previous:", "for j in previous[:1]:"),
     ('if value == "average_rate" or any(', "if any("), ("previous.append(i)", "previous[:] = [i]"), ("if row.get(value) is None or not", "if not")]
if len(sys.argv) > 1:
    a, b = M[int(sys.argv[1])]; src = open(f"{R}/policyengine_core/parameters/parameter_scale.py").read(); assert src.count(a) == 1, a
    class L(importlib.abc.MetaPathFinder, importlib.abc.InspectLoader):
        def find_spec(self, name, path, target=None): return importlib.util.spec_from_loader(name, self) if name == N else None
        def get_source(self, name): return src.replace(a, b)
        def exec_module(self, module): exec(compile(src.replace(a, b), "mutant", "exec"), module.__dict__)
    sys.meta_path.insert(0, L()); import pytest
    sys.exit(pytest.main(["-q", "-x", "-p", "no:cacheprovider", "--no-header", "--tb=no", "tests/core/parameters/test_parameter_scale_empty_bands.py", "tests/core/parameters/test_parameter_scale_thresholds.py"]))
for i, (a, b) in enumerate(M):
    try: r = subprocess.run([sys.executable, __file__, str(i)], cwd=R, capture_output=True, text=True, timeout=60); print("BREAK", i, repr(a), "->", repr(b), "| caught" if r.returncode == 1 else f"| NOT caught rc {r.returncode}", (r.stdout + r.stderr).strip().splitlines()[-1][:160], flush=True)
    except subprocess.TimeoutExpired: print("BREAK", i, "timeout")
