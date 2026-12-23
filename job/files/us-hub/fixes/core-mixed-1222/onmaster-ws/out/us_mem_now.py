"""Memory after each test of one policyengine-us file, on Core with the change or without it (WHICH)."""
import os
import resource
import subprocess
import sys
import tempfile
import time

CORE = "/w/us-hub/fixes/core-mixed-1222/onmaster-ws/repo"
US = "/w/us-hub/fixes/core-mixed-1222/us-now/ws/repo"
which, name = os.environ["WHICH"], os.environ["FILE"]
core = CORE
if which == "without":
    core = tempfile.mkdtemp()
    subprocess.run(f"git -C {CORE} archive HEAD policyengine_core | tar -x -C {core}", shell=True, check=True)
code = """
import sys, time, pytest, policyengine_core
print(policyengine_core.__file__, flush=True)
began = time.time()
def rss():
    kb = {l.split(':')[0]: l.split()[1] for l in open('/proc/self/status') if l.startswith(('VmRSS', 'VmHWM'))}
    return ' '.join(f'{k} {int(v) / 1e6:.2f}' for k, v in sorted(kb.items()))
class Memory:
    def pytest_runtest_logreport(self, report):
        if report.when == 'call': print(f'{report.outcome} {report.duration:.0f}s at {time.time() - began:.0f}s | {rss()} GB | {report.nodeid.split("::")[-1][:90]}', flush=True)
sys.exit(pytest.main(['-q', '--no-header', '--tb=short', '-p', 'no:cacheprovider', '-W', 'ignore', '--rootdir=' + sys.argv[2], sys.argv[1]], plugins=[Memory()]))
"""
began = time.time()
done = subprocess.run([sys.executable, "-B", "-u", "-c", code, f"{US}/policyengine_us/tests/core/{name}", US], env=dict(os.environ, PYTHONPATH=f"{core}{os.pathsep}{US}"), cwd=US)
print("RESULT", "good" if done.returncode == 0 else done.returncode, which, f"{resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1e6:.2f} GB peak, {time.time() - began:.0f} s", flush=True)
sys.exit(done.returncode != 0)
