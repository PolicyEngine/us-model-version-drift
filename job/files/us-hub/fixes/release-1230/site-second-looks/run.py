"""On a GitHub runner: the same households on two versions of policyengine-us, one version after the other, one household at a time.
Each version gets an environment of its own from its own uv.lock, so it runs with the policyengine-core that it names."""
import json, os, pathlib, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
OUT = pathlib.Path("out", os.environ.get("TAG", "site-looks")); OUT.mkdir(parents=True, exist_ok=True)
VERSIONS = [("2.276.19", "adf8e54a8676db7c5f2c46bf21fdad6284bba4dd"), ("2.2.6", "10691fccc71ca35cab1d66b2471d1ab4d64826c6")]


def sh(*a, **k):
    return subprocess.run([str(x) for x in a], check=True, **k)


for name, sha in VERSIONS:
    tree, venv = f"/w/tree-{name}", f"/w/env-{name}"
    sh("git", "init", "-q", tree)
    for tried in range(4):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    sh("git", "-C", tree, "checkout", "-q", "FETCH_HEAD")
    at = subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert at == sha, (at, sha)
    wanted = subprocess.run(["uv", "export", "-q", "--frozen", "--no-emit-project", "--project", tree], check=True, capture_output=True, text=True).stdout
    pathlib.Path(f"/w/{name}.txt").write_text(wanted)
    sh("uv", "venv", "-q", "--python", "3.13", venv)
    sh("uv", "pip", "install", "-q", "--python", f"{venv}/bin/python", "-r", f"/w/{name}.txt")
    sh("uv", "pip", "install", "-q", "--python", f"{venv}/bin/python", "--no-deps", "-e", tree)
    began = time.time()
    done = subprocess.run([f"{venv}/bin/python", "-I", "-B", str(HERE / "child.py"), tree, name, sha, str(HERE / "cases.json"), str(OUT / f"{name}.json")])
    print(f"##### {name} {sha} ended with {done.returncode} after {time.time() - began:.0f} s", flush=True)
got = {name: json.loads((OUT / f"{name}.json").read_text()) for name, _ in VERSIONS if (OUT / f"{name}.json").exists()}
print("households answered:", {n: len(g["cases"]) for n, g in got.items()}, "core:", {n: g["core"] for n, g in got.items()})
sys.exit(0 if len(got) == len(VERSIONS) else 1)
