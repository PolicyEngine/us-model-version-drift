"""Run repair_steps.py one step per process, one after another, each under its own
memory and time cap. A broken version gets 4 GB and 60 seconds. A step whose
"done" line is already in its log is skipped."""
import pathlib
import shutil
import subprocess
import sys

W = "/w/us-hub/fixes/aotc-support-1221/ws"
CORE = "/w/us-hub/runtime/core-"
STEPS = f"{W}/out/scripts/repair_steps.py"
OLD, NEW = "3.49.37", "3.49.38"
B = [f"done: B{n} " for n in range(16)]
STEP_LIST = [  # arguments, core, GB, seconds, log, its "done" line
    (["effects"], OLD, 4, 300, "other_effects.txt", "done: effects"),
    (["tests"], OLD, 6, 500, "tests.txt", "done: states/ca/tax/income/alternative_minimum_tax"),
    (["breaks", "0"], OLD, 4, 60, "breaks.txt", "done: none (the change as written)\n"),
    (["breaks", "0", "table"], OLD, 4, 60, "breaks.txt", "done: none (the change as written) (table)"),
    (["breaks", "1", "table"], OLD, 4, 60, "breaks.txt", "done: B0 the original amt_kiddie_tax_applies (table)"),
    (["breaks", "1"], OLD, 4, 60, "breaks.txt", "done: B0 the original amt_kiddie_tax_applies\n"),
    *[(["breaks", str(n + 1)], OLD, 4, 60, "breaks.txt", B[n]) for n in range(1, 16)],
    (["final"], NEW, 6, 300, "final_core.txt", f"done: core-{NEW}"),
    (["python"], NEW, 6, 600, "final_core.txt", "done: python"),
]
limit = 40  # GB of free disk to start; 38 to go on
for args, core, gb, seconds, log, done in STEP_LIST:
    path = pathlib.Path(W, "out", log)
    if path.exists() and done in path.read_text():
        continue
    free = shutil.disk_usage("/").free / 2**30
    if free < limit:
        sys.exit(f"stopped before {args}: {free:.1f} GB free")
    limit = 38
    code = (f"import sys,runpy; sys.path[:0]=['{CORE}{core}','{W}/repo']; "
            f"sys.argv={[STEPS, *args]!r}; runpy.run_path('{STEPS}', run_name='__main__')")
    rc = subprocess.run([
        "/usr/bin/python3", "-I", "/w/uk-hub/tools/run_capped.py",
        "--rss-gb", str(gb), "--timeout", str(seconds), "--peak-file", f"{W}/out/peak_{args[0]}.txt",
        "--", sys.executable, "-I", "-B", "-c", code,
    ]).returncode
    print(*args, "core", core, "rc", rc, flush=True)
