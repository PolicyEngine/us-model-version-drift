"""Runs on a GitHub runner: set up the checkouts, run one test command, keep what it wrote."""
import json, os, pathlib, shutil, subprocess, sys, time

JOB = pathlib.Path(__file__).resolve().parent
SPEC = json.loads((JOB / "job.json").read_text())
W = pathlib.Path("/w")
WS = pathlib.Path(SPEC["ws"])
RESULT = pathlib.Path(os.environ.get("GITHUB_WORKSPACE", ".")) / "result"
MARK = W / "started"


def sh(*command, **kwargs):
    print("+", " ".join(str(part) for part in command)[:300], flush=True)
    return subprocess.run([str(part) for part in command], check=True, **kwargs)


def setup():
    sh("sudo", "mkdir", "-p", W)
    sh("sudo", "chown", f"{os.getuid()}:{os.getgid()}", W)
    for number, tree in enumerate(SPEC["trees"]):
        path = pathlib.Path(tree["path"])
        path.mkdir(parents=True)
        sh("git", "init", "-q", path)
        for sha in [*(SPEC["commits"] if number == 0 else []), tree["sha"]]:
            sh("git", "-C", path, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-" + tree["package"], sha)
        sh("git", "-C", path, "checkout", "-q", "FETCH_HEAD")
        for name in (f"tree{number}.head.patch", f"tree{number}.patch"):
            if (JOB / name).stat().st_size:
                sh("git", "-C", path, "apply", "--whitespace=nowarn", JOB / name)
            if name.endswith(".head.patch"):
                sh("git", "-C", path, "add", "-A")
                sh("git", "-C", path, "-c", "user.name=run", "-c", "user.email=run@example.com", "commit", "-q", "--allow-empty", "-m", "state")
    made = {}
    for tree in SPEC["trees"]:
        venv = {"us": "venv", "core": "core-venv", "uk": "uk-venv"}[tree["package"]]
        if venv in made:
            continue
        made[venv] = python = W / venv / "bin/python"
        sh("uv", "venv", "-q", "--python", "3.13", W / venv)
        extras = ["--extra", "dev"]
        wanted = subprocess.run(["uv", "export", "-q", "--frozen", *extras, "--no-emit-project", "--project", tree["path"]],
                                check=True, capture_output=True, text=True).stdout
        (W / f"{venv}.txt").write_text(wanted)
        sh("uv", "pip", "install", "-q", "--python", python, "-r", W / f"{venv}.txt")
        sh("uv", "pip", "install", "-q", "--python", python, "--no-deps", "-e", tree["path"])
    for version in SPEC["cores"] if "venv" in made else []:
        sh("uv", "pip", "install", "-q", "--python", made["venv"], "--no-deps", "--target",
           W / f"us-hub/runtime/core-{version}", f"policyengine-core=={version}")
        if tuple(int(part) for part in version.split(".")) < (3, 49):  # older Cores need a package newer ones dropped
            sh("uv", "pip", "install", "-q", "--python", made["venv"], "dpath<3")
    if SPEC["zsh"]:
        sh("sudo", "apt-get", "install", "-y", "-qq", "zsh")
        (W / "bin").mkdir()
        (W / "bin/sysctl").write_text("#!/bin/sh\necho 0\n")
        (W / "bin/sysctl").chmod(0o755)
        (W / "fleet-ops/queue").mkdir(parents=True)
        (W / "home").mkdir(exist_ok=True)
    if (JOB / "files").exists():
        shutil.copytree(JOB / "files", W, dirs_exist_ok=True)
    for folder in SPEC.get("folders", []):
        pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
    if SPEC["zsh"]:
        stub = W / "us-hub/scripts/one_run.zsh"
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_text("one_run() { cap=5400; return 0 }\none_run_note() { return 0 }\n")
    tool = W / "uk-hub/tools/run_capped.py"
    tool.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(JOB / "capped.py", tool)


def run():
    tmp = W / "tmp"
    for folder in (tmp, WS / "out", WS / "tmp"):
        folder.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1",
               **{name: str(tmp) for name in ("TMPDIR", "XDG_CACHE_HOME", "NUMBA_CACHE_DIR", "MPLCONFIGDIR")}, **SPEC["env"])
    env["PATH"] = f"{W}/bin:{env['PATH']}"
    MARK.write_text("")
    time.sleep(1.1)
    log = WS / "out" / f"{SPEC['id']}.log"
    command = ["/usr/bin/python3", "-I", W / "uk-hub/tools/run_capped.py", "--rss-gb", SPEC["gb"], "--timeout", SPEC["timeout"], "--",
               *(["zsh", "-f", SPEC["zsh"]] if SPEC["zsh"] else [W / "venv/bin/python", "-I", "-B", "-c", SPEC["code"], *SPEC["args"]])]
    start = time.time()
    with open(log, "w") as handle:
        code = subprocess.run([str(part) for part in command], cwd=WS, env=env, stdout=handle, stderr=subprocess.STDOUT).returncode
    RESULT.mkdir(exist_ok=True)
    (RESULT / "rc.json").write_text(json.dumps({"rc": code, "seconds": round(time.time() - start)}))
    print(log.read_text(errors="replace")[-6000:])
    print("rc", code)


def collect():
    RESULT.mkdir(exist_ok=True)
    if not MARK.exists():
        return
    began = MARK.stat().st_mtime
    skip = [pathlib.Path(tree["path"]) for tree in SPEC["trees"]] + [WS / "tmp"]
    for path in sorted((W).rglob("*")):
        if not path.is_file() or path.is_symlink() or path.stat().st_mtime <= began:
            continue
        if any(folder in path.parents for folder in skip) or not (WS in path.parents or W / "sc" in path.parents):
            continue
        if path.suffix == ".pyc" or path.stat().st_size > 60_000_000:
            print("left out", path)
            continue
        target = RESULT / "files" / path.relative_to(W)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)


{"setup": setup, "run": run, "collect": collect}[sys.argv[1]]()
