"""On a GitHub runner: elapsed time and peak memory of the two changed Python test files, on main and with the change, one after another."""
import resource, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
FILES = ["test_nm_ctc_children_medical_exemption_invariants.py", "test_medical_expense_premium_conservation.py"]
for name, sha in (("main", "80e6164a162e9a8f0d72f28d5ae764e688e62395"), ("change", "c75e8b269c8b2d86dee93ca2ceda95038927115c")):
    tree = f"/w/tree-{name}"
    subprocess.run(["git", "init", "-q", tree], check=True)
    subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha], check=True)
    subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
    for warm in (True, False):
        for file in FILES:
            path = f"{tree}/policyengine_us/tests/core/{file}"
            code = (f"import resource, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nimport pytest\nrc = pytest.main(['-q', '-p', 'no:cacheprovider', '--rootdir={tree}', {path!r}])\n"
                    "print('peak MB', resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024)\nsys.exit(rc)")
            start = time.time()
            done = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True, cwd=tree)
            if not warm:
                tail = [l for l in done.stdout.splitlines() if "passed" in l or "failed" in l or "peak" in l]
                print("TIMING", name, file, f"{time.time() - start:.1f} s", *tail, "rc", done.returncode, flush=True)
