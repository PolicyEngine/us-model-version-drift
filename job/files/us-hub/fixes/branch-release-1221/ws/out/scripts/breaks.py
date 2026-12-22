"""Break the release code one line at a time and list the tests that fail.

Each break edits a copy of period_branch.py in memory, puts the changed code in
the loaded functions, runs the tests and puts the code back. The file on disk
is never changed.
"""

import os
import sys

import pytest

REPO = "/w/us-hub/fixes/branch-release-1221/ws/repo"
TESTS = f"{REPO}/policyengine_us/tests/core/test_released_temporary_branches.py"
SELECT = os.environ.get(
    "SELECT", "not dropped_branches or Medicaid or marginal"
)
import policyengine_us.tools.period_branch as module

assert module.__file__.startswith(REPO), module.__file__
SOURCE = open(module.__file__).read()
FUNCTIONS = ["release_branch", "released", "open_temporarily", "temporary_override_branch"]

BREAKS = {
    "nothing broken": ("", ""),
    "holders are not cleared": ("            population._holders.clear()\n", "            pass\n"),
    "population attributes are kept": (
        "if name in _HELD_OUTSIDE_POPULATIONS or isinstance(value, Population):",
        "if name in _HELD_OUTSIDE_POPULATIONS:",
    ),
    "populations are kept": ("        member.populations = {}\n", ""),
    "calculate still works": ("        member.calculate = _refuse_released\n", ""),
    "open calculations are ignored": (
        "    if any(member._open_frames for member in family):\n        return\n", ""),
    "only the branch itself is checked for an open calculation": (
        "if any(member._open_frames for member in family):", "if branch._open_frames:"),
    "child branches are not emptied": (
        "        family += [c for c in member.branches.values() if c.parent_branch is member]\n",
        "        pass\n"),
    "only direct children are emptied": ("    for member in family:\n        family +=", "    for member in [branch]:\n        family +="),
    "a branch only referred to is emptied": (" if c.parent_branch is member]", "]"),
    "child branches are forgotten": ("        member.populations = {}\n", "        member.populations = {}\n        member.branches = {}\n"),
    "temporary branch is removed but not emptied": (
        "                del simulation.branches[name]\n            release_branch(branch)\n",
        "                del simulation.branches[name]\n"),
    "temporary branch is emptied but not removed": (
        "            if registered is branch:\n                del simulation.branches[name]\n", ""),
    "the simulation itself is not spared": (
        "if branch is not None and branch is not simulation:", "if branch is not None:"),
    "whatever has the name is removed": ("            if registered is branch:\n", "            if registered is not None:\n"),
    "a held branch is not set aside": (
        "held = simulation.branches.pop(name, None)", "held = simulation.branches.get(name)"),
    "a held branch is not put back": ("        if held is not None:\n            simulation.branches[name] = held\n", ""),
    "a branch whose opening failed is ignored": ("        branch = registered if branch is None else branch\n", ""),
    "no clean-up when the block raises": (
        "        yield branch\n    finally:\n        # If opening",
        "        yield branch\n    except ():\n        raise\n    else:\n        # If opening"),
    "core's temporary branch is not emptied": (
        "        if branch is not None:\n            release_branch(branch)\n", "        pass\n"),
}
for held in module._HELD_OUTSIDE_POPULATIONS:
    BREAKS[f"{held} is kept"] = (f'    "{held}",\n', "")


class Failures:
    def __init__(self):
        self.names = []
        self.passed = 0

    def pytest_runtest_logreport(self, report):
        if report.failed:
            self.names.append(report.nodeid.split("::")[-1])
        elif report.when == "call" and report.passed:
            self.passed += 1


def code_of(function):
    return getattr(function, "__wrapped__", function)


only = os.environ.get("ONLY")
part, parts = map(int, os.environ.get("PART", "0/1").split("/"))
undetected = []
for number, (label, (old, new)) in enumerate(BREAKS.items()):
    if number and number % parts != part:
        continue
    if only and not any(word in label for word in only.split("|")):
        continue
    if old:
        assert SOURCE.count(old) == 1, (label, SOURCE.count(old))
    namespace = {"__name__": module.__name__}
    exec(compile(SOURCE.replace(old, new) if old else SOURCE, module.__file__, "exec"), namespace)
    kept = {name: code_of(getattr(module, name)).__code__ for name in FUNCTIONS}
    kept_names = module._HELD_OUTSIDE_POPULATIONS
    for name in FUNCTIONS:
        code_of(getattr(module, name)).__code__ = code_of(namespace[name]).__code__
    module._HELD_OUTSIDE_POPULATIONS = namespace["_HELD_OUTSIDE_POPULATIONS"]
    failures = Failures()
    try:
        pytest.main(
            [TESTS, "-q", "-k", SELECT, "--no-header", "-p", "no:cacheprovider", "--tb=no", "-rN"],
            plugins=[failures],
        )
    finally:
        for name in FUNCTIONS:
            code_of(getattr(module, name)).__code__ = kept[name]
        module._HELD_OUTSIDE_POPULATIONS = kept_names
    print(f"BREAK {label}: {len(failures.names)} failed, {failures.passed} passed")
    for name in failures.names:
        print("    ", name)
    sys.stdout.flush()
    if old and not failures.names:
        undetected.append(label)
print("UNDETECTED:", undetected)
