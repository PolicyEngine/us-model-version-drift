"""On a GitHub runner: fetch a base commit, apply a change to it, prove that the tree is the wanted one, and run named groups of tests.
Each group has a process and a memory limit of its own, so that one heavy group can't end the others. A group that fails is run again on the base commit without the change."""
import json, os, pathlib, re, shutil, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
TREE, PLAIN = "/w/change-tree", "/w/plain-tree"
LIMIT = 12.5e9
word = lambda n: (F / n).read_text().split()[0]


def git(*a, at=TREE):
    return subprocess.run(["git", "-C", at, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()


subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("worktree", "add", "-q", "--detach", PLAIN, word("base"))
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("commit", "-q", "-m", "state")
print("ran at", word("head"), "on", word("base"), flush=True)


def memory(top):
    """Resident memory of a process and its descendants."""
    parent, size = {}, {}
    for name in os.listdir("/proc"):
        if name.isdigit():
            try:
                fields = open(f"/proc/{name}/stat").read().rsplit(")", 1)[1].split()
            except OSError:
                continue
            parent[int(name)], size[int(name)] = int(fields[1]), int(fields[21]) * os.sysconf("SC_PAGE_SIZE")
    mine, grew = {top}, True
    while grew:
        more = {p for p, q in parent.items() if q in mine} - mine
        grew = bool(more)
        mine |= more
    return sum(size.get(p, 0) for p in mine), mine


def run(code, tree):
    start, peak, why = time.time(), 0, ""
    child = subprocess.Popen([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nos.chdir({tree!r})\n" + code])
    while child.poll() is None:
        now, mine = memory(child.pid)
        peak = max(peak, now)
        if now > LIMIT:
            why = " STOPPED BY THE MEMORY LIMIT"
            for p in sorted(mine, reverse=True):
                try:
                    os.kill(p, 9)
                except OSError:
                    pass
            child.wait()
            break
        time.sleep(0.5)
    return child.returncode, f"{time.time() - start:.0f} s, at most {peak / 1e9:.1f} GB{why}"


def yaml(files, tree):
    return run(f"""import policyengine_us, policyengine_core
assert policyengine_us.__file__.startswith({tree!r}), policyengine_us.__file__
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({tree!r}, p) for p in {files!r}], {{'verbose': False}}))""", tree)


def python(files, tree):
    return run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--rootdir={tree}', *{files!r}]))", tree)


def formulas(files, tree):
    return run(f"""import importlib.metadata as m
entry = next(e for d in m.distributions(path=[{CORE!r}]) for e in d.entry_points if e.name == 'policyengine-core')
print('core', next(d.version for d in m.distributions(path=[{CORE!r}]) if d.metadata['Name'].lower().replace('_', '-') == 'policyengine-core'), flush=True)
main, codes = entry.load(), []
for command in (['check-formulas'], ['rules', 'guard']):
    print('policyengine-core', *command, flush=True)
    sys.argv = ['policyengine-core', *command, '--base-ref', {word('base')!r}]
    try:
        codes.append(main() or 0)
    except SystemExit as end:
        codes.append(end.code or 0)
    print('code', codes[-1], flush=True)
sys.exit(1 if any(codes) else 0)""", tree)


KIND = {"yaml": yaml, "python": python, "formulas": formulas}
results, all_good = [], True
for group in json.loads((F / "groups.json").read_text()):
    name, kind, files, extra = group["name"], group["kind"], list(group.get("files", [])), None
    print(f"\n##### {name}", flush=True)
    gone = [f for f in files if not (pathlib.Path(TREE) / f).exists()]
    if gone:
        results.append(f"{name}: FAILED, not in the tree: {gone}")
        all_good = False
        continue
    if group.get("copy") or group.get("cases_with"):  # cases that aren't part of the commit, or some of a file's cases
        extra = "policyengine_us/tests/policy/extra_cases.yaml"
        if group.get("copy"):
            text = (F / group["copy"]).read_text()
        else:
            parts = re.split(r"(?m)^(?=- name:)", (pathlib.Path(TREE) / files[0]).read_text())
            chosen = [p for p in parts if p.startswith("- name:") and group["cases_with"] in p]
            print(len(chosen), "of", len(parts) - 1, "cases", flush=True)
            text = "".join(chosen)
        for tree in (TREE, PLAIN):
            (pathlib.Path(tree) / extra).write_text(text)
        files = [extra]
    code, note = KIND[kind](files, TREE)
    line = f"{name}: {'passed' if code == 0 else f'FAILED (code {code})'}, {note}"
    if code and kind != "formulas":
        print(f"\n##### {name}: again on the base commit without the change", flush=True)
        there = [f for f in files if (pathlib.Path(PLAIN) / f).exists()]
        if there:
            before, note = KIND[kind](there, PLAIN)
            line += f"; without the change: {'passed' if before == 0 else f'FAILED (code {before})'}, {note}"
        else:
            line += "; these files are new, so nothing to compare"
    all_good &= code == 0
    if extra:
        for tree in (TREE, PLAIN):
            (pathlib.Path(tree) / extra).unlink()
    results.append(line)
    print(line, flush=True)
print("\nstate of the tree after the tests:", git("status", "--porcelain") or "unchanged")
print("RESULTS")
print("\n".join(results))
print("SUMMARY:", "every group passed" if all_good else "NOT every group passed", flush=True)
sys.exit(0 if all_good else 1)
