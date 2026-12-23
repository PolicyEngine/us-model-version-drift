"""Time and memory of the reform tests, with and without freeing each system."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import policyengine_us

ROOT = Path(policyengine_us.__file__).parent.parent
TEST = "policyengine_us/tests/test_refundable_credits_denied_in_reforms.py"
PLUGIN = '''
import gc, os, time
import pytest

def rss():
    with open("/proc/self/status") as f:
        values = dict(line.split(":", 1) for line in f)
    return int(values["VmRSS"].split()[0]) // 1024, int(values["VmHWM"].split()[0]) // 1024

@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item, nextitem):
    start = time.perf_counter()
    result = yield
    took = time.perf_counter() - start
    if os.environ["FREE"] == "yes":
        gc.collect()
    now, peak = rss()
    print(f"\\nMEM {item.name[:70]:70s} {took:6.1f} s now {now:6d} MB peak {peak:6d} MB", flush=True)
    return result
'''

with tempfile.TemporaryDirectory() as folder:
    Path(folder, "memplugin.py").write_text(PLUGIN)
    for free in ("no", "yes"):
        print("FREE", free, flush=True)
        run = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-s", "-p", "memplugin", TEST],
            cwd=ROOT,
            env={**os.environ, "FREE": free, "PYTHONPATH": f"{folder}:{ROOT}"},
            capture_output=True,
            text=True,
        )
        lines = run.stdout.splitlines()
        print("\n".join(x for x in lines if x.startswith("MEM") or "passed" in x or "failed" in x), flush=True)
        if run.returncode:
            print(run.stdout[-3000:], run.stderr[-3000:])
