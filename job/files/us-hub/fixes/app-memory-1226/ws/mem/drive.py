"""Peak memory of the simulation service's own steps for a group of states, on a standard GitHub runner.
VARIANT is the policyengine.py release the service's commit pins, SCALE repeats households, PLAN names the cases (see plans()).
Prints memory, time, household and person counts and versions; no amounts."""
import hashlib, json, os, pathlib, shutil, signal, subprocess, sys, time

VARIANT, SCALE, PLAN = os.environ.get("VARIANT", "6.25.2"), os.environ.get("SCALE", "1"), os.environ.get("PLAN", "first")
OWN = os.environ.get("OWN", "")  # 1: measure the release's own default file instead of the December file
MOVE = os.environ.get("MOVE", "")  # another policyengine release put over the commit's own
COMMIT = {"6.20.0": "5124ffac9d51b5baf61a31761e77d8a1132aca5d", "6.25.2": "c102434b45a9546965f0ff9088af0f3b707f8105", "6.28.10": "33af10bc8b7169f9ef0231533c3ab796e325cbcf"}[VARIANT]
REVISION = "2155df16b8cae2c30b30000355835a3a2d2c2a19"
BUILD = "populace-us-2024-3b3de63-5f8ee819d241-20261216T170247Z"
SHA = "23f749c812fca2c4674a51ec82d9e03c223816d26f72f3617f3856d602647f08"
LIMIT = 14.9e9  # bytes: a case above this is stopped, so the runner itself survives
HERE = pathlib.Path(__file__).resolve().parent
API, PROJECT = pathlib.Path("/w/simapi"), pathlib.Path("/w/simapi/projects/policyengine-simulation-executor")
DATA, TMP = pathlib.Path("/w/data"), pathlib.Path("/w/tmp")
PY = "/w/simenv/bin/python"
FIPS = {"al": 1, "ak": 2, "az": 4, "ar": 5, "ca": 6, "co": 8, "ct": 9, "de": 10, "dc": 11, "fl": 12, "ga": 13, "hi": 15, "id": 16, "il": 17, "in": 18, "ia": 19, "ks": 20,
        "ky": 21, "la": 22, "me": 23, "md": 24, "ma": 25, "mi": 26, "mn": 27, "ms": 28, "mo": 29, "mt": 30, "ne": 31, "nv": 32, "nh": 33, "nj": 34, "nm": 35, "ny": 36, "nc": 37,
        "nd": 38, "oh": 39, "ok": 40, "or": 41, "pa": 42, "ri": 44, "sc": 45, "sd": 46, "tn": 47, "tx": 48, "ut": 49, "vt": 50, "va": 51, "wa": 53, "wv": 54, "wi": 55, "wy": 56}
env = {k: v for k, v in os.environ.items() if not k.startswith(("HF_HUB_OFFLINE", "HF_DATASETS_OFFLINE", "PYTHON", "VIRTUAL_ENV"))}
env.update(UV_PROJECT_ENVIRONMENT="/w/simenv", PYTHONPATH=str(PROJECT), PYTHONDONTWRITEBYTECODE="1", POLICYENGINE_DATA_FOLDER=str(DATA), TMPDIR=str(TMP), OMP_NUM_THREADS="1")


def sh(*command, **kwargs):
    done = subprocess.run([str(c) for c in command], env=env, capture_output=True, text=True, **kwargs)
    if done.returncode:
        print("failed:", " ".join(map(str, command))[:200], "\n", (done.stdout + done.stderr)[-2500:], flush=True)
        sys.exit(1)
    return done.stdout


def setup():
    start = time.time()
    subprocess.run(["sudo", "swapoff", "-a"])  # nothing may leave memory unseen
    print("swap", subprocess.run(["swapon", "--show"], capture_output=True, text=True).stdout.strip() or "none", flush=True)
    sh("git", "init", "-q", API)
    sh("git", "-C", API, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-sim-api", COMMIT)
    sh("git", "-C", API, "checkout", "-q", "FETCH_HEAD")
    sh("uv", "sync", "-q", "--frozen", "--no-dev", "--python", "3.13", "--project", PROJECT)
    if MOVE:
        sh("uv", "pip", "install", "-q", "--python", PY, f"policyengine[models]=={MOVE}")
    versions = sh(PY, "-c", "import importlib.metadata as m, sys; print({n: m.version(n) for n in ('policyengine','policyengine-us','policyengine-core','policyengine-uk','numpy','pandas','tables')}, sys.version.split()[0])").strip()
    print(f"service commit {COMMIT} | {versions} | {time.time() - start:.0f} s", flush=True)
    if VARIANT == "6.20.0":  # the release downloads its own default file in the first case
        env["MEM_SHA"] = ""
        return {}
    reference = json.loads(sh(PY, "-c", "import json; from policyengine.provenance.manifest import get_release_manifest as g; m = g('us'); r = m.datasets[m.default_dataset]; print(json.dumps([m.default_dataset, r.path, r.sha256, r.revision]))"))
    global REVISION, SHA, BUILD
    if OWN:
        REVISION, SHA, BUILD = reference[3], reference[2], reference[1].split("/")[-2]
    print("the release's own default file:", reference[0], reference[1].split("/")[-2], reference[2][:12], "| memory", open("/proc/meminfo").readline().split()[1], "KiB | cpus", os.cpu_count(), flush=True)
    raw = TMP / "source.h5"
    sh("curl", "-sSfL", "--retry", "5", "-o", raw, f"https://huggingface.co/datasets/policyengine/populace-us/resolve/{REVISION}/{reference[1] if OWN else f'releases/microcosm-us-2024-national/{BUILD}/microcosm_us_2024.h5'}")
    digest = hashlib.sha256(raw.read_bytes()).hexdigest()
    print("file", BUILD, "sha256", digest, "as named:", digest == SHA, flush=True)
    if digest != SHA:
        sys.exit("another file")
    place = DATA / reference[1]
    place.parent.mkdir(parents=True)
    print(sh(PY, HERE / "enlarge.py", raw, place, SCALE, TMP / "file.json"), end="", flush=True)
    raw.unlink()
    facts = json.loads((TMP / "file.json").read_text())
    env["MEM_SHA"] = facts["sha256"]
    return {int(k): v for k, v in facts["states"].items()}


def groups(states):
    if VARIANT == "6.20.0":
        return {"first": ["state/hi", "state/ia", "state/wi"], "ca": ["state/ca"]}, lambda codes: "see the file's line"
    def size(codes):
        return [sum(states.get(FIPS[c[-2:]], [0, 0])[i] for c in codes) for i in (0, 1)]
    out = {}
    listed = json.loads(sh(PY, "-c", "import json; from policyengine_simulation_executor.prebuilt_cache.partition import US_REGION_GROUPS as g; print(json.dumps(g))"))
    ranked = sorted(listed, key=lambda codes: -size(codes)[0])
    print("this commit's 20 groups on this file, households/persons:", " ".join(f"{'+'.join(c[-2:] for c in g)}={size(g)[0]}/{size(g)[1]}" for g in ranked), flush=True)
    out["first"] = listed[0]
    out["ca"] = ["state/ca"]
    for name, codes in (("ne+nj+ok", "ne nj ok"), ("az+co+ct", "az co ct"), ("ne+nj", "ne nj")):
        out[name] = [f"state/{c}" for c in codes.split()]
    out["top2"], out["top3"] = [g for g in ranked if g != ["state/ca"]][:2]
    total = size(["state/ca"])[0]
    for factor in (1.25, 1.5, 2, 2.5, 3):  # California joined with whole states until it holds about this many times its households
        codes, left = ["state/ca"], (factor - 1) * total
        while left > 60:
            fit = [c for c in FIPS if f"state/{c}" not in codes and size([f"state/{c}"])[0] <= left * 1.02]
            if not fit:
                break
            best = max(fit, key=lambda c: size([f"state/{c}"])[0])
            codes.append(f"state/{best}"); left -= size([f"state/{best}"])[0]
        out[f"ca x{factor}"] = codes
    for count in (20000, 35000, 52000, 78000):  # California joined with the largest states until it holds about this many households
        codes = ["state/ca"]
        for c in sorted(FIPS, key=lambda c: -size([f"state/{c}"])[0]):
            if c != "ca" and size(codes)[0] + size([f"state/{c}"])[0] <= count * 1.02:
                codes.append(f"state/{c}")
        out[f"ca to {count}"] = codes
    out["nation"] = [f"state/{c}" for c in FIPS]
    return out, size


def plans():
    one = lambda app, side, year, group, **more: dict(app=app, calls=[(side, year, group)], **more)
    v2, v1 = (lambda *a, **k: one("v2", *a, **k)), (lambda *a, **k: one("v1", *a, **k))
    many = lambda app, *calls, **more: dict(app=app, calls=list(calls), **more)
    return {
        "first": [v2("baseline", 2026, "ca", keep=1), v2("baseline", 2026, "ca"), v2("reform", 2026, "ca"), v1("reform", 2026, "first", keep=1), v1("reform", 2026, "ca", keep=1), v1("reform", 2026, "ca"),
                  v2("reform", 2030, "ca"), v1("reform", 2030, "ca"), v2("baseline", 2030, "ca")],
        "smoke": [v2("reform", 2026, "ca"), v1("reform", 2026, "first", keep=1)],
        "next": [v1("reform", 2026, "first", keep=1), *[c for g in ("top2", "top3") for c in (v2("reform", 2026, g), v1("reform", 2026, g), v1("reform", 2030, g))]],
        "joined": [v1("reform", 2026, "first", keep=1), *[c for f in ("1.25", "1.5", "2", "2.5", "3") for c in (v2("reform", 2026, f"ca x{f}"), v1("reform", 2026, f"ca x{f}"))], v1("reform", 2030, "ca x2"), v2("reform", 2030, "ca x2")],
        "scaled": [v2("reform", 2026, "ca"), v1("reform", 2026, "first", keep=1), v1("reform", 2026, "ca"), v2("reform", 2030, "ca"), v1("reform", 2030, "ca")],
        "wide": [v1("reform", 2026, "first", keep=1), *[c for g in ("ca to 20000", "ca to 35000", "ca to 52000", "ca to 78000", "nation") for c in (v2("reform", 2026, g), v1("reform", 2026, g))]],
        "newer": [v2("reform", 2026, "ca"), v1("reform", 2026, "first", keep=1), v1("reform", 2026, "ca"), v2("reform", 2030, "ca"), v1("reform", 2030, "ca")],
        "again": [v1("reform", 2026, "first", keep=1), many("v2", *[(s, 2026, "ca") for s in ("reform", "baseline", "reform", "reform", "reform", "reform")]),
                  many("v2", ("reform", 2030, "ca"), ("baseline", 2030, "ca"), ("reform", 2031, "ca"), ("reform", 2032, "ca"), ("reform", 2033, "ca")),
                  many("v1", *[("reform", 2026, "ca")] * 5), many("v1", ("reform", 2030, "ca"), ("reform", 2031, "ca"), ("reform", 2032, "ca"))],
        "heavy": [v1("reform", 2026, "first", keep=1), v2("lsr", 2030, "ca"), v1("lsr", 2030, "ca"), v2("cliff", 2026, "ca"), v1("cliff", 2026, "ca"), v2("lsr cliff", 2026, "ca"), v1("lsr cliff", 2026, "ca"),
                  v2("cliff", 2030, "ca"), v1("cliff", 2030, "ca"), v2("lsr", 2026, "ca"), v1("lsr", 2026, "ca")],
        "heavyjoined": [v1("reform", 2026, "first", keep=1), *[c for f in ("1.25", "1.5", "2", "2.5", "3") for c in (v2("lsr", 2026, f"ca x{f}"), v1("lsr", 2026, f"ca x{f}"))]],
        "heavynext": [v1("reform", 2026, "first", keep=1), *[c for g in ("top2", "top3") for c in (v2("lsr", 2026, g), v1("lsr", 2026, g), v2("lsr", 2030, g))]],
        "heavyagain": [v1("reform", 2026, "first", keep=1), many("v2", *[("lsr", 2026, "ca")] * 3), many("v1", *[("lsr", 2026, "ca")] * 3), many("v2", *[("lsr", y, "ca") for y in (2030, 2031, 2032)])],
        "heavyscaled": [v1("reform", 2026, "first", keep=1), v2("lsr", 2026, "ca"), v1("lsr", 2026, "ca"), v2("lsr", 2030, "ca"), v1("lsr", 2030, "ca")],
        "box": [v2("reform", 2026, "ca"), v1("reform", 2026, "first", keep=1), v1("reform", 2026, "first"), v1("reform", 2026, "ca"), v2("reform", 2030, "ca"), v1("reform", 2030, "ca"), v2("lsr", 2026, "ca"), v1("lsr", 2026, "ca"), v2("lsr", 2030, "ca"), v1("lsr", 2030, "ca")],
        "boxsmall": [v1("reform", 2026, "first", keep=1), v1("reform", 2026, "first"), v2("reform", 2026, "ca"), v1("reform", 2026, "ca"), v2("reform", 2030, "ca"), v1("reform", 2030, "ca")],
        "old": [v1("reform", 2026, "first", keep=1), v1("reform", 2026, "first"), v1("reform", 2026, "ca"), v1("reform", 2030, "first"), v1("reform", 2030, "ca")],
        "years": [v1("reform", 2026, "first", keep=1), *[many(app, *[("reform", y, "ca") for y in range(2030, 2037)]) for app in ("v1", "v2")], many("v2", *[("lsr", y, "ca") for y in range(2030, 2037)])],
        "newgroups": [v1("reform", 2026, "first", keep=1), v2("lsr", 2026, "ne+nj"), v2("lsr", 2026, "top2"), v2("lsr", 2026, "ca x1.25"), v2("lsr", 2026, "ca x1.5"),
                      v2("lsr cliff", 2026, "ne+nj"), v2("lsr cliff", 2026, "top2"), v2("lsr cliff", 2026, "ca"), v2("lsr cliff", 2026, "ca x1.25"), many("v2", *[("lsr", y, "ca") for y in (2030, 2031, 2032)])],
        "response": [v2("lsr", 2026, "ca"), v1("reform", 2026, "first", keep=1), v1("lsr", 2026, "ca")],
    }[PLAN]


def run(spec, name):
    """One container, one process. Memory is read from outside as well, and a case above LIMIT is stopped."""
    start, top, stopped = time.time(), {"anon": 0, "file": 0, "all": 0}, False
    box, whole = pathlib.Path("/sys/fs/cgroup") / f"case{int(start * 1000)}", {"current": 0}
    subprocess.run(["sudo", "sh", "-c", f"sync; echo 3 > /proc/sys/vm/drop_caches; mkdir {box}"], check=True)  # cold file cache, so the case is charged for the files it reads
    child = subprocess.Popen(["bash", "-c", 'read _; exec "$@"', "case", PY, str(HERE / "case.py"), json.dumps(spec)], cwd=PROJECT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=open(TMP / "err.txt", "w"), text=True)
    subprocess.run(["sudo", "sh", "-c", f"echo {child.pid} > {box}/cgroup.procs"], check=True)
    child.stdin.write("go\n"); child.stdin.flush()
    with open(TMP / f"{name}.txt", "w") as sink:
        import threading
        lines = []
        reader = threading.Thread(target=lambda: [(lines.append(line), print(line.rstrip()[:1800], flush=True)) for line in child.stdout], daemon=True)
        reader.start()
        while child.poll() is None:
            try:
                fields = dict(line.split(":", 1) for line in open(f"/proc/{child.pid}/status").read().splitlines() if ":" in line)
                anon, held = (int(fields[k].split()[0]) for k in ("RssAnon", "RssFile"))
            except (OSError, KeyError, ValueError):
                break
            current = int((box / "memory.current").read_text())
            if current > whole["current"]:
                stat = dict(line.split() for line in (box / "memory.stat").read_text().splitlines())
                whole = {"current": current, "anon": int(stat["anon"]), "file": int(stat["file"]), "mapped": int(stat["file_mapped"]), "kernel": int(stat.get("kernel", 0))}
            top["anon"], top["file"], top["all"] = max(top["anon"], anon), max(top["file"], held), max(top["all"], anon + held)
            if (anon + held) * 1024 > LIMIT:
                stopped = True
                child.send_signal(signal.SIGKILL)
                break
            time.sleep(0.05)
        child.wait(); reader.join(10)
        sink.writelines(lines)
    if stopped or child.returncode:
        print("ERR", (TMP / "err.txt").read_text()[-600:].replace("\n", " | "), flush=True)
    print(f"SEEN {name}: {'STOPPED above ' + str(round(LIMIT / 2**30, 1)) + ' GiB' if stopped else 'rc ' + str(child.returncode)}, from outside {top['all'] / 2**20:.3f} GiB (anonymous {top['anon'] / 2**20:.3f}, files {top['file'] / 2**20:.3f}), {time.time() - start:.0f} s", flush=True)
    peak = int((box / "memory.peak").read_text()) if (box / "memory.peak").exists() else 0
    print(f"BOX {name}: whole container peak {peak / 2**30:.3f} GiB; highest seen " + ", ".join(f"{k} {v / 2**30:.3f}" for k, v in whole.items()), flush=True)
    subprocess.run(["sudo", "rmdir", str(box)])
    return lines


def main():
    states = setup()
    names, size = groups(states)
    built = [json.loads(line[5:]) for line in run({"id": "build-2026", "app": "v2", "build": [2026], "old": VARIANT == "6.20.0"}, "build-2026") if line.startswith("CASE ")]
    built = next((b for b in built if b["step"] == "year file alone"), None)
    if not built:
        sys.exit("no year file")
    folder = DATA / built["folder"]
    folder.mkdir(parents=True, exist_ok=True)
    if VARIANT == "6.20.0":
        source = next(p for p in DATA.rglob("*.h5") if "_year_" not in p.name)
        print(source.name, sh(PY, HERE / "enlarge.py", source, source, 1, TMP / "file.json"), json.loads((TMP / "file.json").read_text())["sha256"][:16], flush=True)
        states = {int(k): v for k, v in json.loads((TMP / "file.json").read_text())["states"].items()}
        print("hi+ia+wi", [sum(states[f][i] for f in (15, 19, 55)) for i in (0, 1)], "ca", states[6], flush=True)
    else:
        shutil.move(built["file"], folder)
    kept = {p for p in folder.iterdir() if p.is_file()}
    for number, case in enumerate(plans(), 1):
        name = f"{number}-{case['app']}-" + "-".join(f"{s[0]}{y}" for s, y, _ in case["calls"][:3]) + "-" + case["calls"][0][2].replace(" ", "")
        calls = [{"side": s, "year": y, "name": g, "codes": names[g]} for s, y, g in case["calls"]]
        print(f"== {name}: {'+'.join(c[-2:] for c in calls[0]['codes'])} households/persons {size(calls[0]['codes'])}", flush=True)
        run({"id": name, "app": case["app"], "calls": calls, "warm": VARIANT != "6.20.0"}, name)
        if case.get("keep"):
            kept |= {p for p in folder.iterdir() if p.is_file()}
        for path in {p for p in [*folder.iterdir(), *DATA.glob("*.h5")] if p.is_file() and p not in kept}:  # the next container starts with the image's files only
            path.unlink()
    print("DONE", VARIANT, MOVE, "scale", SCALE, PLAN, "free disk GB", shutil.disk_usage("/w").free // 10**9, flush=True)


main()
