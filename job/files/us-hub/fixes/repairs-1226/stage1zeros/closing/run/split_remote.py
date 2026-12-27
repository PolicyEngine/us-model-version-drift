"""On a GitHub runner: fetch the base commit, apply the change, prove its tree, and run each line of the list in WHAT in a process of its own, two at a time.
A process that passes 6 GB is stopped and runs again alone with up to 12.5 GB; one that passes that too is cut into halves (YAML: by case; Python: by test)."""
import collections, os, pathlib, re, signal, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, "-c", "user.name=run", "-c", "user.email=run@example.com", *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
        break
    time.sleep(20)
git("checkout", "-q", "FETCH_HEAD")
git("apply", "--index", str(F / "change.patch"))
same = git("write-tree") == word("tree.txt")
print("core", CORE.rsplit("-", 1)[-1], "| the commit's tree:", same, word("head"), "| on", word("base"), flush=True)
if not same:
    sys.exit("another tree")
git("commit", "-q", "--no-verify", "-m", "the change")
START, LOGS = time.time(), pathlib.Path("/w/split-logs")
LOGS.mkdir(exist_ok=True)
CHECK = """import importlib.metadata
found = next(d for d in importlib.metadata.distributions(path=[%r]) if d.metadata["Name"] == "policyengine-core")
module, name = next(e for e in found.entry_points if e.name == "policyengine-core").value.split(":")
sys.argv = ["policyengine-core", *%r, "--base-ref", %r]
sys.exit(getattr(__import__(module, fromlist=[name]), name)())"""


def code(kind, paths):
    if kind == "yaml":
        body = f"""import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREE!r}, p) for p in {paths!r}], {{'verbose': False}}))"""
    elif kind == "check":
        body = CHECK % (CORE, paths, git("rev-parse", "HEAD^1"))
    else:
        body = f"import pytest\nsys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', '--tb=short', '--durations=3', '--rootdir={TREE}', *{paths!r}]))"
    return f"import os, sys\nsys.path[:0] = [{CORE!r}, {TREE!r}]\nos.chdir({TREE!r})\n" + body


def memory(pid):
    try:
        own = int(open(f"/proc/{pid}/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
        return own + sum(memory(int(c)) for c in open(f"/proc/{pid}/task/{pid}/children").read().split())
    except (OSError, IndexError):
        return 0


number, passed, bad = 0, collections.Counter(), []
KIND = {"yaml": "YAML cases", "py": "Python tests", "check": "checks"}


class Job:
    def __init__(self, kind, paths):
        global number
        number += 1
        self.kind, self.paths, self.log, self.t, self.peak = kind, paths, LOGS / f"{number}.log", time.time(), 0
        self.name = f"{kind} {paths[0].replace('policyengine_us/tests/', '')}" + (f" and {len(paths) - 1} more" if len(paths) > 1 else "")
        self.child = subprocess.Popen([sys.executable, "-I", "-B", "-c", code(kind, paths)], stdout=open(self.log, "w"), stderr=subprocess.STDOUT)

    def look(self, cap):
        """None while it runs, else 'passed', 'failed' or 'memory'."""
        r = self.child.poll()
        self.peak = max(self.peak, memory(self.child.pid)) if r is None else self.peak
        if r is None and self.peak <= cap * 1e9:
            return None
        if r is None:
            self.child.send_signal(signal.SIGKILL)
            self.child.wait()
        text = self.log.read_text(errors="replace")
        end = "memory" if r is None or r == -9 else "failed" if r else "passed"
        print(f"RESULT {self.name}: {end} in {time.time() - self.t:.0f} s, {self.peak / 1e9:.1f} GB, at minute {(time.time() - START) / 60:.0f}", flush=True)
        if end != "memory":
            last = re.findall(r"(?m)^.*\b\d+ (?:passed|failed|skipped|error).*$", text)[-1:]
            for n, what in re.findall(r"(\d+) (passed|failed|skipped|error)", last[0] if last else ""):
                passed[self.kind, what] += int(n)
            if self.kind == "check":
                passed["check", end] += 1
            print("   ", last[0] if last else text[-1500:], flush=True)
            if end == "failed":
                bad.append(self.name)
                print(text[-9000:], flush=True)
        return end


def halves(kind, paths):
    """The same tests in two parts, or None if one test is left."""
    if kind == "yaml" and len(paths) == 1:
        whole = pathlib.Path(TREE) / paths[0]
        head, *cases = re.split(r"(?m)^(?=- name:)", whole.read_text())
        if len(cases) < 2:
            return None
        out = []
        for i, part in enumerate((cases[: len(cases) // 2], cases[len(cases) // 2 :])):
            piece = whole.with_name(f"{whole.stem}_part{i}.yaml")
            piece.write_text(head + "".join(part))
            out.append((kind, [str(piece.relative_to(TREE))]))
        return out
    if kind == "py" and len(paths) == 1 and "::" not in paths[0]:
        found = subprocess.run([sys.executable, "-I", "-B", "-c", code("py", ["--collect-only", *paths])], capture_output=True, text=True).stdout
        paths = [line for line in found.splitlines() if "::" in line]
    if len(paths) < 2:
        return None
    return [(kind, paths[: len(paths) // 2]), (kind, paths[len(paths) // 2 :])]


wait = collections.deque((kind, paths) for kind, *paths in (x.split() for x in (F / os.environ["WHAT"]).read_text().splitlines() if x.strip()))
alone, running = collections.deque(), []
while wait or running:
    while wait and len(running) < 2:
        running.append(Job(*wait.popleft()))
    for job in list(running):
        end = job.look(6)
        if end:
            running.remove(job)
            if end == "memory":
                alone.append((job.kind, job.paths))
    time.sleep(0.5)
while alone:
    kind, paths = alone.popleft()
    job = Job(kind, paths)
    while not (end := job.look(12.5)):
        time.sleep(0.5)
    if end == "memory":
        parts = halves(kind, paths)
        if parts:
            alone.extendleft(reversed(parts))
        else:
            bad.append(job.name + " (memory)")
for (kind, what), n in sorted(passed.items()):
    print("COUNT", KIND[kind], what, n, flush=True)
print("SUMMARY", "all passed" if not bad else "FAILED: " + "; ".join(bad), flush=True)
sys.exit(1 if bad else 0)
