"""On a GitHub runner: main, the public commit, the new commit and the new commit without one edit as four trees; draw the homes, work out every award once per tree, one after the other, and count."""
import json, os, pathlib, re, shutil, subprocess, sys, time
import yaml
CORE = next(p for p in sys.path if "/runtime/core-" in p); F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/tmp/count"); W.mkdir(parents=True, exist_ok=True); HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
word = lambda n: (F / n).read_text().split()[0]
def git(tree, *a): return subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
def tree(name, sha, patch=None):
    t = pathlib.Path("/w/tree-" + name); subprocess.run(["git", "init", "-q", str(t)], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", str(t), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
        time.sleep(20)
    git(t, "checkout", "-q", "FETCH_HEAD"); print(name, "at", git(t, "rev-parse", "HEAD"), flush=True)
    if patch:
        git(t, "apply", "--index", str(F / patch)); have = git(t, "write-tree"); print(name, "is the commit's tree:", have == word("tree.txt"), have, flush=True); assert have == word("tree.txt")
    return t
base = tree("base", word("main")); old = tree("old", word("base")); new = tree("new", word("base"), "change.patch"); alt = tree("alt", word("base"), "change.patch")
p = alt / "policyengine_us/variables/gov/states/in/ihcda/eap/in_eap_separate_household.py"; was = p.read_text(); a = "            has_roommate | other_left_out | stipend_known\n"; assert was.count(a) == 1; p.write_text(was.replace(a, "            has_roommate\n"))
import draw
recorded = pathlib.Path(os.environ["RECORDED"]).read_text(); L = getattr(yaml, "CSafeLoader", yaml.SafeLoader); cs = []
for s in re.split(r"(?m)^(?=- name: )", recorded):
    if s.startswith("- name:"):
        c = yaml.load(s, L)[0]
        if "spm_units" in c["input"] and "households" in c["input"]: cs.append(dict(name=c["name"], period=c["period"], input=c["input"]))
n = len(cs); cs += draw.cases()
def plain(x): return {str(a): plain(b) for a, b in x.items()} if isinstance(x, dict) else [plain(v) for v in x] if isinstance(x, list) else x
(W / "cases.json").write_text(json.dumps([plain(c) for c in cs])); print(n, "recorded cases,", len(cs) - n, "new ones", flush=True)
for t, q in (("base", base), ("old", old), ("new", new), ("alt", alt)): subprocess.run([sys.executable, "-I", "-B", str(HERE / "sim.py"), str(q), CORE, str(W / "cases.json"), str(W / f"{t}.json")], check=True)
sys.exit(subprocess.run([sys.executable, "-I", "-B", "-c", f"import sys, runpy; sys.path.insert(0, {str(HERE)!r}); sys.argv = ['tally.py', {str(W)!r}]; runpy.run_path({str(HERE / 'tally.py')!r}, run_name='__main__')"]).returncode)
