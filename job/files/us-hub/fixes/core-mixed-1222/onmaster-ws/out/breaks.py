"""Plant each break in the Core change, and list the mixed-period tests that fail."""
import pathlib, re, subprocess, sys
R = pathlib.Path("/w/us-hub/fixes/core-mixed-1222/onmaster-ws/repo")
S = R / "policyengine_core"
BREAKS = [
    ("copies' stores stay in the history", "simulations/_builder_mixed_inputs.py", "        holder.simulation.forget_store(name, when, before)\n", ""),
    ("earlier stores are forgotten too", "data_storage/store_history.py", "if stored.get(period, since) > since:", "if period in stored:"),
    ("any axis index is a record", "simulations/_builder_axes.py", "return index if 0 <= index < count else None", "return index"),
    ("index equal to the count is a record", "simulations/_builder_axes.py", "0 <= index < count", "0 <= index <= count"),
    ("negative index is a record", "simulations/_builder_axes.py", "0 <= index < count", "index < count"),
]
def tests():
    out = subprocess.run([sys.executable, "-m", "pytest", "tests/core/test_simulation_builder_mixed_periods.py", "-q", "--tb=no", "-p", "no:cacheprovider"], cwd=R, capture_output=True, text=True, timeout=300).stdout
    return out.splitlines()[-1], re.findall(r"^FAILED \S+::(\S+)", out, re.M)
print("no break:", *tests(), flush=True)
for name, path, old, new in BREAKS:
    file = S / path; kept = file.read_text(); assert kept.count(old) == 1, name
    try:
        file.write_text(kept.replace(old, new)); last, failed = tests()
    finally:
        file.write_text(kept)
    print("CAUGHT" if failed else "MISSED", "|", name, "|", last, "|", failed, flush=True)
