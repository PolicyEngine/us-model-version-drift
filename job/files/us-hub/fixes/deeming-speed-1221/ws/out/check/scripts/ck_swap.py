"""One-line breaks put into the loaded functions. CK_SWAP names one ("none" for no break); without it, run them all."""
import contextlib, gc, io, json, os, re, shutil, subprocess, sys, tempfile, time, types
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
S = f"{W}/out/check/scripts"
CORE = next(p for p in sys.path if "/runtime/core-" in p)
sys.path.insert(0, S)
TREE = f"{W}/repo"
TEST = f"{TREE}/policyengine_us/tests/core/test_ssi_deeming_calculation_counts.py"
source = open(f"{S}/ck_breaks.py").read().split('if os.environ.get("CK_BREAK")')[0]
exec(source[source.index("CAPPED = "):])


def functions(code):
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            yield const.co_qualname, const
            if "<" not in const.co_name and not const.co_flags & 0x02:
                yield from functions(const)


def swap(path, old, new):
    path = f"{TREE}/{path}"
    text = open(path).read()
    assert text.count(old) == 1
    before, after = (dict(functions(compile(t, path, "exec", dont_inherit=True))) for t in (text, text.replace(old, new)))
    changed = {q for q in after if before.get(q) != after[q]}
    found = [f for f in gc.get_objects() if isinstance(f, types.FunctionType) and f.__code__.co_filename == path and f.__qualname__ in changed]
    for f in found:
        f.__code__ = after[f.__qualname__]
    return len(found)


NAME = os.environ.get("CK_SWAP")
if NAME is None:
    for name in ["none", *BREAKS]:
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{TREE!r}]; runpy.run_path({S + '/ck_swap.py'!r}, run_name='__main__')"
        start = time.time()
        run = subprocess.run([*(CAPPED if name != "none" else []), sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, CK_SWAP=name), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        print(f"== {name}: rc {run.returncode}, {time.time() - start:.0f}s", flush=True)
        print(run.stdout[-3500:], flush=True)
    if os.environ.get("CK_STALE", "1"):
        for label, tree in (("base", f"{W}/deeming-speed-1221-base/ws/repo"), ("new", TREE)):
            code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r}]; runpy.run_path({S + '/ck_stale.py'!r}, run_name='__main__')"
            run = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=dict(os.environ, CK_LABEL=label), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            print(run.stdout[-5000:], flush=True)
    print("SWAPS DONE")
    sys.exit(0)

import pytest
import policyengine_us
import cProfile, collections, importlib.util, pstats
print("swapped", swap(*BREAKS[NAME]) if NAME in BREAKS else 0, "functions in", policyengine_us.__file__, flush=True)
folder = tempfile.mkdtemp()
copy = shutil.copy(TEST, folder + "/test_counts_copy.py")
out = io.StringIO()
with contextlib.redirect_stdout(out):
    code = int(pytest.main(["-q", "-p", "no:cacheprovider", "--rootdir", folder, "--tb=line", copy]))
text = out.getvalue()
print("TESTS", code, re.findall(r"^\d+ (?:passed|failed).*", text, re.M), [line.split("::")[1][:190] for line in text.splitlines() if line.startswith("FAILED")], flush=True)
# How often each checkout state repeats the student work when a parent is a working student.
spec = importlib.util.spec_from_file_location("counts", TEST)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
STUDENT_PARENT = {"mother": {"age": 20, "is_full_time_student": True, "employment_income": 9_000}, "father": {"age": 23, "employment_income": 6_000}, "child": {"age": 2, "is_blind": True, "parents": (1, 2)}}
for label, households in {"the test's households": [("TX", module.family()), ("TX", module.student_couple())],
                          "with a student parent": [("TX", module.family()), ("TX", module.student_couple()), ("TX", STUDENT_PARENT)],
                          "with a student parent in PA": [("TX", module.family()), ("TX", module.student_couple()), ("PA", STUDENT_PARENT)]}.items():
    simulation = module.Simulation(situation=module.situation(*households))
    profile = cProfile.Profile()
    profile.runcall(simulation.calculate, "household_benefits", module.YEAR)
    calls = collections.Counter()
    for (_, _, name), (_, count, *_) in pstats.Stats(profile).stats.items():
        calls[name] += count
    print("COUNTS", label, "ssi_student_earnings", calls["ssi_student_earnings"], "(the test allows 12 to 36)", flush=True)
