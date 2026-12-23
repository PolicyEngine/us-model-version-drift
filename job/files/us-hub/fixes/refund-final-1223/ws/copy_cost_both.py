"""The time and memory of one reform after more dates are read, on core as released and with the change."""
import os, subprocess, sys
CORE = "/w/us-hub/fixes/core-disk-text-1222/repair/ws/repo"
here = os.path.dirname(os.path.abspath(__file__))
for label, first in (("released core", ""), ("changed core", CORE)):
    env = dict(os.environ)
    if first:
        env["PYTHONPATH"] = first + os.pathsep + env.get("PYTHONPATH", "")
    print("==", label, flush=True)
    where = subprocess.run([sys.executable, "-c", "import policyengine_core.reforms.reform as r; print(r.__file__, 'deepcopy_without_reads' in open(r.__file__).read())"], env=env, capture_output=True, text=True)
    print(where.stdout.strip() or where.stderr[-400:], flush=True)
    subprocess.run([sys.executable, os.path.join(here, "copy_cost.py")], env=env, check=False)
