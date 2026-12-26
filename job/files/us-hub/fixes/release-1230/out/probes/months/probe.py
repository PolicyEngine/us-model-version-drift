"""One look at chosen homes on chosen versions. probe.json: {"commits": [...], "cases": [{"name", "year", "home", "outputs", "cut": optional result}]}. With "cut", the home is reduced between the first and the last commit."""
import json, os, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
CORE = next(p for p in sys.path if "/runtime/core-" in p)
OUT = pathlib.Path("out", os.environ.get("TAG", "probe")); OUT.mkdir(parents=True, exist_ok=True)
SPEC = json.loads((HERE / "probe.json").read_text())
MONTHS = SPEC.get("months", list(range(1, 13)))


def fetch(where, sha):
    subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", where, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", where, "checkout", "-q", "FETCH_HEAD"], check=True)


class Child:
    def __init__(self, sha):
        where = f"/w/v-{sha[:10]}"; fetch(where, sha)
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{where!r}]; sys.argv=['child',{where!r}]; runpy.run_path({str(HERE / 'child.py')!r}, run_name='__main__')"
        self.p = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))

    def run(self, homes, year, outputs):
        self.p.stdin.write(json.dumps(dict(do="run", homes=homes, year=year, outputs=outputs, months=MONTHS)) + "\n"); self.p.stdin.flush()
        reply = json.loads(self.p.stdout.readline())
        return reply.get("ok") or {n: "ERROR " + reply["error"][-300:] for n in outputs}


def parts(h):
    return [(("person", i), n) for i, p in enumerate(h["people"]) for n in p if n != "age"] + [((e, 0), n) for e, d in h["given"].items() for n in d if n != "state_code"]


def without(h, gone):
    h = json.loads(json.dumps(h))
    for (e, i), n in gone:
        (h["people"][i] if e == "person" else h["given"][e]).pop(n, None)
    return h


lines = []
def show(*a):
    lines.append(" ".join(map(str, a))); print(lines[-1], flush=True)


children = {}
for c in SPEC["commits"]:
    children[c] = Child(c)
    if len(children) % 3 == 0 and len(SPEC["commits"]) > 4:
        pass
first, last = SPEC["commits"][0], SPEC["commits"][-1]
for case in SPEC["cases"]:
    h = case["home"]
    if case.get("cut"):
        key = case["cut"]; name = key.split("@")[0]
        differs = lambda home: (lambda x, y: x.get(key) != y.get(key))(children[first].run([home], case["year"], [name]), children[last].run([home], case["year"], [name]))
        for part in parts(h):
            if differs(without(h, [part])):
                h = without(h, [part])
    show("##", case["name"], case["year"], json.dumps(h))
    for c, child in children.items():
        got = child.run([h], case["year"], case["outputs"])
        by_name = {}
        for k, v in got.items():  # the twelve months of a result on one line
            by_name.setdefault(k.split("@")[0], []).append(v[0] if not isinstance(v, str) else v)
        show("  ", c[:10], "; ".join(f"{k}={v[0] if len(v) == 1 or all(x == v[0] for x in v) else v}" for k, v in by_name.items()))
(OUT / "probe.txt").write_text("\n".join(lines) + "\n")
