"""On a GitHub runner: the made-up national run on several versions, one after another. CASES="label:commit:core ..." SIZE, STEPS, TAG; COMPARE="a b" compares the digests of two labels. VERSIONS: patches for commits that only the hub's store has."""
import json, os, pathlib, resource, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE))
import versions  # noqa: E402

CORE = next(p for p in sys.path if "/runtime/core-" in p)
OUT = pathlib.Path("out", os.environ.get("TAG", "nat")); OUT.mkdir(parents=True, exist_ok=True); OUT = OUT.resolve()
HOLD = pathlib.Path("/w/hold"); HOLD.mkdir(exist_ok=True)
get = {"CASES": os.environ["CASES"], "SIZE": os.environ.get("SIZE", "20000"), "STEPS": os.environ.get("STEPS", "time:2026,prof:2026"), "ONLY": os.environ.get("ONLY", ""),
       "CASES2": os.environ.get("CASES2", ""), "SIZE2": os.environ.get("SIZE2", ""), "STEPS2": os.environ.get("STEPS2", ""), "ONLY2": os.environ.get("ONLY2", "")}
cases = [(*c.split(":"), n) for n in ("", "2") for c in get["CASES" + n].split()]  # a second batch with its own size, steps and states
for label, sha, core, batch in cases:
    where, tree = pathlib.Path(CORE).parent / f"core-{core}", f"/w/tree-{sha[:12]}"
    if not where.exists():
        subprocess.run(["uv", "pip", "install", "-q", "--python", sys.executable, "--no-deps", "--target", str(where), f"policyengine-core=={core}"], check=True)
    if not pathlib.Path(tree).exists():
        subprocess.run(["git", "init", "-q", tree], check=True)
        versions.fetch(tree, [sha])
        subprocess.run(["git", "-C", tree, "checkout", "-q", "--detach", versions.commit(tree, sha)], check=True)
    steps, size = get["STEPS" + batch], get["SIZE" + batch]
    for group, steps in enumerate(steps.split(";")):  # a process for each group of steps: a second run of 20,000 homes in one process needs more than 14 GB
        code = f"import sys,runpy; sys.path[:0]=[{str(where)!r},{tree!r},{str(HERE)!r}]; sys.argv=['nat_child',{tree!r},{label!r},{str(HOLD)!r},{size!r},{steps!r}]; runpy.run_path({str(HERE / 'nat_child.py')!r}, run_name='__main__')"
        began = time.time()
        done = subprocess.run([sys.executable, "-I", "-B", "-c", code], env={**os.environ, "ONLY": get["ONLY" + batch]})
        print(f"CASE {label} {sha} core {core} {steps}: code {done.returncode}, {time.time() - began:.0f} s", flush=True)
        r = HOLD / f"nat-{label}.json"
        if r.exists():
            (OUT / f"nat-{label}{'-' + str(group) if group else ''}.json").write_text(r.read_text()); r.unlink()
if os.environ.get("KEEP"):  # the small answers with entries, to compare two runs of one version each
    for f in HOLD.glob("same-*-edge-*.json"):
        (OUT / f.name).write_text(f.read_text())
pairs = os.environ.get("COMPARE", "").split()
for a, b in zip(pairs[::2], pairs[1::2]):
    for f in sorted(HOLD.glob(f"same-{a}-*.json")):
        g = HOLD / f.name.replace(f"same-{a}-", f"same-{b}-", 1)
        if not g.exists():
            print("COMPARE", f.name, "no partner"); continue
        x, y = json.loads(f.read_text()), json.loads(g.read_text()); both = x.keys() & y.keys(); moved = sorted(k for k in both if x[k] != y[k])
        print(f"COMPARE {a} {b} {f.stem.split('-same-')[-1]}: {len(both)} arrays held by both, {len(moved)} differ; only {a} {len(x.keys() - both)}, only {b} {len(y.keys() - both)}", moved[:60], flush=True)
        for k in moved[:3] if "edge" in f.name else []:
            print("   DIFFERS", k, "|", a, x[k][:300], "|", b, y[k][:300], flush=True)
        print("   only", a, sorted({k.split('@')[0] for k in x.keys() - both})[:40], "only", b, sorted({k.split('@')[0] for k in y.keys() - both})[:40], flush=True)
