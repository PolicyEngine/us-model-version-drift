"""still.py, on a GitHub runner: for each cause of causes.json, the variable that stopped, asked on several versions: VERSIONS_ASKED="name:commit name:commit". The example home of follow.json by itself. Prints one line for each cause and writes still.json."""
import json, os, pathlib, subprocess, sys, threading
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent)); sys.path.insert(1, str(HERE))
import past as P  # noqa: E402
C = P.C
OUT = pathlib.Path("out", os.environ.get("TAG", "still")); OUT.mkdir(parents=True, exist_ok=True)
DATA = pathlib.Path(os.environ["CASES"])
os.environ["TRACE"] = "1"
homes = [h for h in json.loads((DATA / "follow.json").read_text()) if h["what"] == "stop"]; causes = {c["n"]: c for c in json.loads((DATA / "causes.json").read_text())}
asked = [x.split(":") for x in os.environ["VERSIONS_ASKED"].split()]
got = {}


def one(name, sha):
    where = f"/w/v-{name}"; subprocess.run(["git", "init", "-q", where], check=True)
    subprocess.run(["git", "-C", where, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha], check=True)
    subprocess.run(["git", "-C", where, "checkout", "-q", "FETCH_HEAD"], check=True)
    child = P.Child(where)
    for h in homes:
        child.ask(do="run", homes=h["homes"], year=h["year"], keys=h["keys"]); r = child.get()
        got[name, h["id"]] = {k: (r["ok"].get(k, "ABSENT") if "ok" in r else "ERROR run " + r["error"][:200]) for k in h["keys"]}
    P.say(name, sha[:10], "done")


threads = [threading.Thread(target=one, args=x) for x in asked]
[t.start() for t in threads]; [t.join() for t in threads]
out = []
for h in homes:
    n = int(h["id"].split(":")[1]); c = causes[n]; k = h["keys"][0]; row = dict(n=n, side=c["side"], key=k, year=h["year"])
    for name, _ in asked:
        v = got.get((name, h["id"]), {}).get(k, "NOT RUN"); row[name] = v[:700] if isinstance(v, str) else "answers " + json.dumps(v)[:60]
    out.append(row)
    if c["side"] == "new":
        P.say("CAUSE", n, h["year"], k, "|", " | ".join(f"{name}: {'answers' if row[name][:7] == 'answers' else row[name].partition(' @@ ')[2].replace('policyengine_us/variables/', '')[:330] or row[name][:120]}" for name, _ in asked))
(OUT / "still.json").write_text(json.dumps(out, separators=(",", ":")))
