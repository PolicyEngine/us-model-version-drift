"""On a GitHub runner: prove a local commit's tree, compare its formula findings with the base, and find where one guard test starts to fail."""
import json, os, pathlib, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/check-tree"
FILE = "policyengine_us/tests/test_state_benefit_railroad_income.py"
ONE = FILE + "::test_state_programs_that_read_a_federal_list_without_railroad_are_known"
EARLIER = "70f98be813b32750336462ab82560d832d04aa76"
URL = "https://github.com/PolicyEngine/policyengine-us"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=test", "-c", "user.email=test@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
run = lambda code: subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + code]).returncode
def test(label, what):
    print("##### test:", label, git("rev-parse", "HEAD^{tree}"), flush=True)
    rc = run(f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '-W', 'ignore', '--tb=line', '--rootdir={TREE}', {what!r}]))")
    results.append((label, "passed" if not rc else f"FAILED ({rc})"))
results = []
subprocess.run(["git", "init", "-q", TREE], check=True)
git("fetch", "-q", "--depth", "1", URL, word("base"))
git("checkout", "-q", "FETCH_HEAD")
test("main", ONE)
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("commit", "-q", "-m", "change")
for words in (["check-formulas"], ["rules", "guard"]):
    print("#####", *words, flush=True)
    rc = run(f"sys.argv = {['policyengine-core', *words, '--base-ref', word('base')]!r}\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())")
    results.append((" ".join(words), "passed" if not rc else f"FAILED ({rc})"))
test("joined commit", ONE)
for e in json.loads((F / "proposal.json").read_text()):
    p = pathlib.Path(TREE) / e["path"]
    s = p.read_text()
    assert s.count(e["old"]) == 1
    p.write_text(s.replace(e["old"], e["new"]))
git("commit", "-q", "-a", "-m", "proposal")
test("joined commit with the two list entries, whole file", FILE)
git("fetch", "-q", "--depth", "1", URL, EARLIER)
git("checkout", "-q", "FETCH_HEAD")
test("the change before the join", ONE)
print("SUMMARY:", " | ".join(f"{a}: {b}" for a, b in results))
