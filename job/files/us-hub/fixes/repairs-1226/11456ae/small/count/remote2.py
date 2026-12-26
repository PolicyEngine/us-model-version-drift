"""On a GitHub runner: the families of the 100,000 in which a child stands on a return without an adult, before and now. Prints the ones that changed."""
import gzip, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; D = pathlib.Path(os.environ["COUNTDIR"]); OLD = pathlib.Path(os.environ["OLDCOUNT"]); LAWS = pathlib.Path(os.environ["LAWS"])
sys.path[:0] = [str(HERE), str(OLD)]; TMP = pathlib.Path("/w/count-tmp"); TMP.mkdir(exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in ("main", "before", "now"):
    trees[name] = where = f"/w/own-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name != "main": subprocess.run([*git, "apply", str(D / f"{name}.patch")], check=True)
import sweep_homes_nj as s
homes = s.draw(100000); child = lambda q: q["age"] < 18 or q.get("student")


def apart(h):
    p = {q["id"]: q for q in h["people"]}
    return any(all(child(p[i]) for i in f + d) for f, d in h["returns"] if f + d)


some = [h for h in homes if apart(h)]; print(len(some), "families with a child on a return without an adult; in the first 12,000:", sum(h["n"] < 12000 for h in some), flush=True); (TMP / "same.json").write_text(json.dumps(some)); running = {}
for v, tree in trees.items():
    code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r},{str(HERE)!r},{str(OLD)!r}]; sys.argv=['child','same',{tree!r},{str(TMP / 'same.json')!r},{str(TMP / f'{v}.json')!r}]; runpy.run_path({str(HERE / 'child.py')!r}, run_name='__main__')"
    running[v] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(TMP / f"{v}.log", "w"), stderr=subprocess.STDOUT)
codes = {v: p.wait() for v, p in running.items()}; [print((TMP / f"{v}.log").read_text()[-1500:]) for v, c in codes.items() if c]
G = {v: json.load(open(TMP / f"{v}.json")) for v in trees}; L = {int(k): v for k, v in json.load(gzip.open(LAWS)).items()}
for k, h in enumerate(some):
    if any(abs(a - b) > .02 for a, b in zip(G["before"][k], G["now"][k])):
        print("changed", h["n"], h["kind"], h["entered"]["style"], h["returns"]); [print("     ", {a: b for a, b in q.items() if b not in (None, [], False)}) for q in h["people"]]
        for name, m in (("main", G["main"][k]), ("before", G["before"][k]), ("now", G["now"][k]), ("law", L[h["n"]])): print("     ", name, "Jan", m[0], "Jul", m[6], "year", round(sum(m), 2))
sys.exit(1 if any(codes.values()) else 0)
