"""Which new test catches which break.

Part 1 leaves one formula's branch unreleased at a time and runs that formula's
own property test. Part 2 breaks one line of the release code at a time and
runs every rule test. Part 3 runs the property test on the original code.
"""

import collections
import os
import subprocess
import sys

import pytest

W = os.path.abspath(sys.argv[0]).split("/out/check/")[0]
FILE = f"{W}/repo/policyengine_us/tests/core/test_released_temporary_branches.py"
import policyengine_us
import policyengine_us.tools.period_branch as module

print("core", [p for p in sys.path if "/runtime/core-" in p][0], flush=True)
SOURCE = open(module.__file__).read()
FUNCTIONS = ["release_branch", "released", "open_temporarily", "temporary_override_branch"]
table = {"__name__": "table"}
exec(compile(open(FILE).read(), FILE, "exec"), table)


class Noted:
    def __init__(self):
        self.failed, self.passed, self.why = [], [], {}

    def pytest_runtest_logreport(self, report):
        name = report.nodeid.split("::")[-1]
        if report.failed:
            self.failed.append(name)
            self.why[name] = str(report.longrepr).strip().splitlines()[-1][:200]
        elif report.when == "call" and report.passed:
            self.passed.append(name)


def run(*arguments):
    noted = Noted()
    pytest.main([*arguments, "-q", "--no-header", "-p", "no:cacheprovider", "--tb=line", "-rN", "-W", "ignore"], plugins=[noted])
    return noted


real = module.release_branch
for name, (_, _, _, words, _) in table["FORMULAS"].items():
    for word in words:
        skipped = []

        def leaving(branch):
            label = branch.branch_name
            if word in label and not (word == "behavioral_response_measurement" and label.startswith("baseline")):
                skipped.append(label)
                return
            real(branch)

        module.release_branch = leaving
        try:
            for kind in ("plain", "read-only"):
                noted = run(f"{FILE}::test_dropped_branches_hold_no_array_while_the_calculation_runs[{name}-{kind}]")
                print("SITE", "caught" if noted.failed else "NOT CAUGHT", "|", name, "|", word, "|", kind, "| left alone", len(skipped), flush=True)
        finally:
            module.release_branch = real

text = open(f"{W}/out/scripts/breaks.py").read()
start, end = text.index("BREAKS = {"), text.index("class Failures")
space = {"module": module}
exec(text[start:end], space)
BREAKS = space["BREAKS"]
LOOP = "            if name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):"
BREAKS.update({
    "mine: children of children are matched to the first branch": ("if c.parent_branch is member]", "if c.parent_branch is branch]"),
    "mine: released empties only when nothing raised": ("            yield branch\n    finally:\n        if branch is not None:\n            release_branch(branch)", "            yield branch\n    except ():\n        raise\n    else:\n        if branch is not None:\n            release_branch(branch)"),
    "mine: every attribute is dropped": (LOOP, "            if True:"),
    "mine: the tracer is dropped too": (LOOP, "            if name == 'tracer' or name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):"),
    "mine: the recorder is dropped too": (LOOP, "            if name == '_dependency_recorder' or name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):"),
    "mine: the trace flag is dropped too": (LOOP, "            if name == '_trace' or name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):"),
    "mine: the input count is reset": ("        member.populations = {}\n", "        member.populations = {}\n        member._inputs_set = 0\n"),
    "mine: a held branch comes back only if ours was registered": ("        if held is not None:\n", "        if held is not None and registered is branch:\n"),
    "mine: an open calculation raises": ("    if any(member._open_frames for member in family):\n        return\n", "    if any(member._open_frames for member in family):\n        raise RuntimeError\n"),
    "mine: the branch is emptied before it is removed": ("            if registered is branch:\n                del simulation.branches[name]\n            release_branch(branch)\n", "            release_branch(branch)\n            if registered is branch:\n                del simulation.branches[name]\n"),
})
code_of = lambda f: getattr(f, "__wrapped__", f)
caught = collections.defaultdict(list)
everything = set()
for label, (old, new) in BREAKS.items():
    if old and SOURCE.count(old) != 1:
        print("SKIPPED", label, SOURCE.count(old))
        continue
    space = {"__name__": module.__name__}
    exec(compile(SOURCE.replace(old, new) if old else SOURCE, module.__file__, "exec"), space)
    kept = {n: code_of(getattr(module, n)).__code__ for n in FUNCTIONS}
    names = module._HELD_OUTSIDE_POPULATIONS
    for n in FUNCTIONS:
        code_of(getattr(module, n)).__code__ = code_of(space[n]).__code__
    module._HELD_OUTSIDE_POPULATIONS = space["_HELD_OUTSIDE_POPULATIONS"]
    try:
        noted = run(FILE, "-k", "not dropped_branches")
    finally:
        for n in FUNCTIONS:
            code_of(getattr(module, n)).__code__ = kept[n]
        module._HELD_OUTSIDE_POPULATIONS = names
    everything |= set(noted.passed) | set(noted.failed)
    for test in set(noted.failed):
        caught[test].append(label)
    print("RULE", "caught" if noted.failed else ("-" if not old else "NOT CAUGHT"), "|", label, "|", len(set(noted.failed)), "failed", len(noted.passed), "passed", flush=True)
for test in sorted(everything):
    print("TEST", test, "| caught", len(caught[test]), "|", caught[test][:4])

orig = f"{W}/tmp/orig"
os.makedirs(orig, exist_ok=True)
subprocess.run(f"git -C {W}/repo archive HEAD | tar -x -C {orig}", shell=True, check=True)
core = [p for p in sys.path if "/runtime/core-" in p][0]
script = f"{W}/out/scripts/original.py"
code = f"import sys,runpy; sys.path[:0]=['{core}','{orig}']; sys.argv=['{script}']; runpy.run_path('{script}', run_name='__main__')"
done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
print("ORIGINAL", done.stdout[-3500:], done.stderr[-500:])
