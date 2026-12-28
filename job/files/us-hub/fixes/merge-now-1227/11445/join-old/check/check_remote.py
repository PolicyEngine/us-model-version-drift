"""On a GitHub runner: apply a local commit's patch to a base commit that is on GitHub, prove the tree, and compare the formula findings with the base."""
import os, pathlib, subprocess, sys

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/check-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=test", "-c", "user.email=test@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
git("fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base"))
git("checkout", "-q", "FETCH_HEAD")
print("##### the new cases on main, without the change", flush=True)
subprocess.run([sys.executable, "-I", "-B", "-c", f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nfrom policyengine_core.tools.test_runner import run_tests\nfrom policyengine_us import CountryTaxBenefitSystem\nsys.exit(run_tests(CountryTaxBenefitSystem(), [{str(F / 'probe.yaml')!r}], {{'verbose': False}}))"])
git("apply", "--index", str(F / "change.patch"))
have = git("write-tree")
print("tree", have, "is the commit's tree:", have == word("tree.txt"), flush=True)
if have != word("tree.txt"):
    sys.exit("another tree")
git("commit", "-q", "-m", "change")
codes = []
for words in (["check-formulas"], ["rules", "guard"]):
    code = f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\nsys.argv = {['policyengine-core', *words, '--base-ref', word('base')]!r}\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
    print("#####", *words, flush=True)
    codes.append(subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode)
print("SUMMARY: check-formulas", "passed" if not codes[0] else f"FAILED ({codes[0]})", "| rules guard", "passed" if not codes[1] else f"FAILED ({codes[1]})")
sys.exit(1 if any(codes) else 0)
