"""Total the Python test results on the changed code, and name any file the brief asks for that has no result."""
import glob, json, os, re
W = "/w/us-hub/fixes/deeming-speed-1221/ws"
got = {}
for path in [f"{W}/out/regress.json"] + [f"{W}/out/regress-{n}.json" for n in ("rest-0", "rest-1", "rest-2", "rest-3", "last", "batch9-new", "batch9-round20")]:
    for name, d in json.load(open(path)).items():
        if name.startswith("yaml"):
            continue
        name = name.removeprefix("py extra ").removesuffix(".py")
        name = "core/" + name.removeprefix("py ") if name.startswith("py ") else name
        text = " ".join(d["summary"])
        passed, failed = (sum(map(int, re.findall(rf"(\d+) {w}", text))) for w in ("passed", "failed"))
        got[name] = (passed, failed, d["code"])  # A later file replaces an earlier result: the rerun after the test's list was extended.
core = f"{W}/repo/policyengine_us/tests/core"
named = {"core/" + f[:-3] for f in os.listdir(core) if f.startswith("test_") and f.endswith(".py") and re.search("ssi|deem|medicaid|parent|spouse", f)}
files = {n.split("::")[0] for n in got}
print("named", len(named), "without a result:", sorted(named - files), "| extra files", len(files - named))
print("passed in named files", sum(v[0] for n, v in got.items() if n.split("::")[0] in named), "in extra files", sum(v[0] for n, v in got.items() if n.split("::")[0] not in named))
print("failing", [n for n, v in got.items() if v[1] or v[2]])
