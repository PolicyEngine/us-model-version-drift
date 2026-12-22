"""One process: the new tests, then each one-line break of a caching or skipping rule with the tests that should catch it.

A break is compiled in memory and swapped into the loaded functions, so no file changes. Finished breaks
are saved, and a later run continues with the rest.
"""
import contextlib, gc, io, json, os, re, signal, sys, time, types
sys.path.insert(0, "/w/us-hub/fixes/deeming-speed-1221/ws/out/scripts")
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
import pytest
import policyengine_us
import stamp
from breaks import BREAKS
WHICH = os.environ.get("ONLY_BREAK")  # "none" runs the unbroken tests alone; a name runs that break alone.
if WHICH in (None, "none"):
    stamp.check("breaks.json")
print("loaded", policyengine_us.__file__, flush=True)
TEST = f"{W}/repo/policyengine_us/tests/core/test_ssi_deeming_calculation_counts.py"
V = f"{W}/repo/policyengine_us/variables/"
DONE = f"{W}/out/breaks.json"


def tests(*extra):
    out = io.StringIO()
    start = time.time()
    with contextlib.redirect_stdout(out):
        code = pytest.main(["-q", "-p", "no:cacheprovider", f"--rootdir={W}/repo", "--durations=0", TEST, *extra])
    text = out.getvalue()
    failed = re.findall(r"^FAILED \S+?::(\S+)", text, re.M)
    return int(code), failed, text, time.time() - start


def calibrate():
    import cProfile, collections, importlib.util, pstats
    spec = importlib.util.spec_from_file_location("counts", TEST)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    simulation = module.Simulation(situation=module.situation(("TX", module.family()), ("TX", module.student_couple())))
    profile = cProfile.Profile()
    profile.runcall(simulation.calculate, "household_benefits", module.YEAR)
    calls = collections.Counter()
    for (_, _, name), (_, count, *_) in pstats.Stats(profile).stats.items():
        calls[name] += count
    print("CALIBRATION", {n: calls[n] for n in ("_ssi_established_spouse_indices", "_ssi_established_marriage", "_parent_indices", "ssi_student_earnings", "ineligible_spouse_income_after_support", "ssi_parental_child_allocation_total", "value_nth_person")}, flush=True)


def functions(code):
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            yield const.co_qualname, const
            if "<" not in const.co_name and not const.co_flags & 0x02:
                yield from functions(const)


@contextlib.contextmanager
def broken(path, old, new):
    path = os.path.normpath(path)
    source = open(path).read()
    assert source.count(old) == 1, (path, source.count(old))
    before = dict(functions(compile(source, path, "exec")))
    after = dict(functions(compile(source.replace(old, new), path, "exec")))
    changed = {q for q in after if before.get(q) is None or before[q].co_code != after[q].co_code or repr(before[q].co_consts) != repr(after[q].co_consts)}
    found = [f for f in gc.get_objects() if isinstance(f, types.FunctionType) and f.__code__.co_filename == path and f.__qualname__ in changed]
    assert found, (path, changed)
    originals = [(f, f.__code__) for f in found]
    try:
        for f in found:
            f.__code__ = after[f.__qualname__]
        yield len(found)
    finally:
        for f, code in originals:
            f.__code__ = code


done = json.load(open(DONE)) if os.path.exists(DONE) else {}
if WHICH in (None, "none") and ("unbroken" not in done or os.environ.get("AGAIN")):
    calibrate()
    code, failed, text, seconds = tests()
    print(text[-6000:], flush=True)
    print("UNBROKEN", code, failed, f"{seconds:.0f}s", flush=True)
    if code:
        sys.exit(1)
    done["unbroken"] = re.findall(r"^\d+ passed.*", text, re.M)[-1:]
    json.dump(done, open(DONE, "w"), indent=1)
for name, (path, old, new, only) in BREAKS.items():
    if name in done or WHICH not in (None, name):
        continue
    with broken(V + path, old, new) as count:
        signal.alarm(60)  # A broken version that runs longer ends the whole process.
        code, failed, text, seconds = tests("-k", only)
        signal.alarm(0)
    reasons = re.findall(r"^E   .*", text, re.M)
    # Only a failed assertion shows the test noticed the extra work; any other error is a faulty break.
    asserted = bool(failed) and all(re.search("Error|assert", line) and "NameError" not in line and "TypeError" not in line for line in reasons[:1]) and "AssertionError" in text and "NameError" not in text
    print("CAUGHT" if asserted else "FAULTY BREAK" if failed else "NOT CAUGHT", "|", name, "|", failed, "|", f"{count} functions swapped, {seconds:.0f}s", flush=True)
    print("       ", " / ".join(line[4:].strip()[:160] for line in reasons[:4]), flush=True)
    if not asserted:
        print(text[-2500:])
    done[name] = dict(result="caught" if asserted else "not shown", failed=failed, reasons=reasons[:4])
    json.dump(done, open(DONE, "w"), indent=1)
print("BREAKS DONE", len(done) - ("unbroken" in done), "of", len(BREAKS), flush=True)
