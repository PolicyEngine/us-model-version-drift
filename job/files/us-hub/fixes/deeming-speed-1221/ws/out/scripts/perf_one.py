"""One case on one checkout in a fresh process: wall time, CPU time and peak memory, with nothing counted or wrapped."""
import ctypes, gc, json, os, struct, sys, time
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
case, label, out = os.environ["PERF_CASE"], os.environ["LABEL"], os.environ["PERF_OUT"]
import policyengine_us, policyengine_core
import lib
from perf_cases import PERF
assert ("deeming-speed-1221-base" in policyengine_us.__file__) == (label == "base"), policyengine_us.__file__


def footprint():
    """Bytes this process holds now and at its peak, and the instructions it has run (0 where unknown)."""
    if sys.platform == "linux":
        lines = dict(line.split(":", 1) for line in open("/proc/self/status"))
        return int(lines["VmRSS"].split()[0]) * 1024, int(lines["VmHWM"].split()[0]) * 1024, 0
    # rusage_info_v4: the footprint counts compressed pages too.
    buffer = ctypes.create_string_buffer(512)
    assert ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(os.getpid(), 4, buffer) == 0
    fields = struct.unpack_from("<35Q", buffer.raw, 16)
    return fields[7], fields[28], fields[29]


system = lib.system()
sit = PERF[case]()
people = len(sit["people"])
sim = policyengine_us.Simulation(tax_benefit_system=system, situation=sit)
del sit
gc.collect()
before, peak_before, instructions = footprint()
wall, cpu = time.perf_counter(), time.process_time()
values = sim.calculate("household_benefits", lib.YEAR)
wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
after, peak, instructions_after = footprint()
result = dict(case=case, label=label, people=people, wall=round(wall, 1), cpu=round(cpu, 1),
              giga_instructions=round((instructions_after - instructions) / 1e9),
              before_mb=round(before / 1e6), setup_peak_mb=round(peak_before / 1e6), after_mb=round(after / 1e6), peak_mb=round(peak / 1e6),
              load=round(os.getloadavg()[0]), machine=sys.platform, core=policyengine_core.__file__.split("/")[-3], total=float(values.sum()))
json.dump(result, open(out, "w"))
