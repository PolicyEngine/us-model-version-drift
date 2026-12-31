"""On a GitHub runner: homeless and housed couples in every state at main and at two local commits built from patches.
Prints Minnesota's couples and every variable that differs between main and a commit, by program folder."""
import json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
word = lambda n: (F / n).read_text().split()[0]
NAMES = (F / "trees.txt").read_text().split()   # main first, then commits with <name>.patch and <name>.tree
W = pathlib.Path("/w/measure"); W.mkdir(exist_ok=True)
YEAR = 2026
STATES = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
ss = lambda monthly: {"social_security_retirement": monthly * 12}
A = {"age": 70}
PROFILES = {
    "both on SSI": (A, A),
    "one on SSI, spouse 45 no income": (A, {"age": 45}),
    "both $400 SS": ({**A, **ss(400)}, {**A, **ss(400)}),
    "one on SSI, spouse 70 with $1,500 SS": (A, {**A, **ss(1500)}),
    "one $1,050 SS, spouse 45": ({**A, **ss(1050)}, {"age": 45}),
    "both $1,000 SS": ({**A, **ss(1000)}, {**A, **ss(1000)}),
    "both $1,300 SS": ({**A, **ss(1300)}, {**A, **ss(1300)}),
    "one on SSI, spouse 70 saves $2,500": (A, {**A, "bank_account_assets": 2500}),
    "both save $4,000": ({**A, "bank_account_assets": 4000}, {**A, "bank_account_assets": 4000}),
    "one on SSI, spouse 45 earns $2,000": (A, {"age": 45, "employment_income": 24000}),
    "both blind 45": ({"age": 45, "is_blind": True}, {"age": 45, "is_blind": True}),
    "disabled worker $1,500, spouse 45": ({"age": 45, "is_disabled": True, "employment_income": 18000}, {"age": 45}),
    "undocumented both 70": ({**A, "immigration_status": "UNDOCUMENTED"}, {**A, "immigration_status": "UNDOCUMENTED"}),
}
DIRS = ("gov/ssa/ssi", "gov/hhs/medicaid", "gov/hhs/medicare", "gov/usda/snap", "gov/states")


def child(tree, out):
    sys.path[:0] = [CORE, tree]
    import numpy as np
    from policyengine_us import Simulation
    homes, people, units = [], {}, {k: {} for k in ("marital_units", "tax_units", "spm_units", "families", "households")}
    for state in STATES:
        for profile, pair in PROFILES.items():
            for homeless in (True, False):
                n = len(homes); homes.append([state, profile, homeless]); m = [f"h{n}a", f"h{n}b"]
                for who, facts in zip(m, pair):
                    people[who] = {k: {str(YEAR): v} for k, v in {"social_security_retirement": 0, "bank_account_assets": 0, "employment_income": 0, "is_blind": False, "is_disabled": False, "immigration_status": "CITIZEN", **facts}.items()}
                for k in units:
                    units[k][f"h{n}"] = {"members": m}
                units["households"][f"h{n}"].update(state_code={str(YEAR): state}, is_homeless={str(YEAR): homeless})
    sim = Simulation(situation={"people": people, **units})
    tbs = sim.tax_benefit_system
    import re
    root = pathlib.Path(tree) / "policyengine_us/variables"
    where_is = {}
    for f in root.rglob("*.py"):
        for name in re.findall(r"^class (\w+)\(Variable\)", f.read_text(), re.M):
            where_is[name] = str(f.relative_to(root))
    result, errors, t = {}, {}, time.time()
    for name, var in sorted(tbs.variables.items()):
        rel = where_is.get(name, "")
        if not rel.startswith(DIRS) or var.value_type in (str,) or str(var.definition_period) == "eternity":
            continue
        if rel.startswith("gov/states/") and any(x in rel for x in ("/tax/", "/tanf", "/ccap", "/ccdf", "/liheap/payment/mt_liheap_dwelling")):
            continue
        period = str(YEAR) if str(var.definition_period) == "year" else f"{YEAR}-01"
        try:
            v = sim.calculate(name, period)
            v = v.decode_to_str() if hasattr(v, "decode_to_str") else np.asarray(v)
        except Exception as e:
            errors[name] = f"{type(e).__name__}: {str(e)[:100]}"; continue
        key = var.entity.key
        if key == "person":
            v = [list(x) for x in zip(v[0::2].tolist(), v[1::2].tolist())]
        elif len(v) == len(homes):
            v = v.tolist()
        else:
            errors[name] = f"{key} has {len(v)} rows"; continue
        result[name] = dict(rel=rel, v=v)
        if time.time() - t > 5400:
            errors["TIME"] = name; break
    json.dump(dict(homes=homes, result=result, errors=errors), open(out, "w"), default=str)
    print(tree, len(result), "variables", len(errors), "errors", round(time.time() - t), "s", flush=True)


if os.environ.get("CHILD"):
    child(*os.environ["CHILD"].split("|")); sys.exit()

git = lambda tree, *a: subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
data = {}
for i, name in enumerate(NAMES):
    tree = W / name; tree.mkdir(exist_ok=True); git(tree, "init", "-q")
    if i == 0:
        for tried in range(3):
            if not subprocess.run(["git", "-C", str(tree), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode:
                break
            time.sleep(20)
    else:
        git(tree, "fetch", "-q", "--update-shallow", str(W / NAMES[0]), "HEAD")
    git(tree, "checkout", "-q", "FETCH_HEAD")
    if i:
        git(tree, "apply", "--index", str(F / f"{name}.patch")); have = git(tree, "write-tree")
        print(name, "tree", have, "is the commit's tree:", have == word(f"{name}.tree"), flush=True)
        if have != word(f"{name}.tree"):
            sys.exit("another tree")
    r = subprocess.run([sys.executable, "-B", str(pathlib.Path(__file__).resolve())], env={**os.environ, "CHILD": f"{tree}|{W}/{name}.json", "PYTHONPATH": os.pathsep.join([CORE, str(tree)])})
    if r.returncode:
        sys.exit(f"{name} stopped: {r.returncode}")
    data[name] = json.load(open(W / f"{name}.json"))

homes = data[NAMES[0]]["homes"]
get = lambda n, v, h: data[n]["result"].get(v, {}).get("v", [None] * len(homes))[h]
def same(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or (a != a and b != b) or abs(a - b) < 0.006
    return a == b
short = lambda x: [short(y) for y in x] if isinstance(x, list) else round(x, 2) if isinstance(x, float) else x
print("\n##### Minnesota, January", YEAR, "| columns:", " | ".join(NAMES))
for h, (state, profile, homeless) in enumerate(homes):
    if state == "MN":
        for v in ("ssi", "mn_msa_person"):
            print("homeless" if homeless else "housed  ", "|", profile, "|", v, "|", " | ".join(str(short(get(n, v, h))) for n in NAMES))
print("\n##### Housed homes that differ from main in any variable")
for n in NAMES[1:]:
    print(n, "variables:", sorted({v for v in data[NAMES[0]]["result"] for h in range(len(homes)) if not homes[h][2] and not same(get(NAMES[0], v, h), get(n, v, h))})[:40])
    print(n, sum(1 for h in range(len(homes)) if not homes[h][2] and any(not same(get(NAMES[0], v, h), get(n, v, h)) for v in data[NAMES[0]]["result"])))
print("\n##### Homeless couples: variables that differ, by folder | homes changed per commit | first example")
rows = {}
for v, r in data[NAMES[0]]["result"].items():
    changed = {n: [h for h in range(len(homes)) if homes[h][2] and not same(get(NAMES[0], v, h), get(n, v, h))] for n in NAMES[1:]}
    if any(changed.values()):
        rows[v] = (r["rel"], changed)
for v, (rel, changed) in sorted(rows.items(), key=lambda x: x[1][0]):
    h = next(iter(next(c for c in changed.values() if c)))
    states = sorted({homes[x][0] for c in changed.values() for x in c})
    print(rel, "|", v, "|", {n: len(c) for n, c in changed.items()}, "|", ",".join(states) if len(states) < 9 else f"{len(states)} states", "|", homes[h][0], homes[h][1], "|", " -> ".join(str(short(get(n, v, h))) for n in NAMES))
print("\n##### State payments and eligibility: one line for each home that differs (homeless)")
FINAL = [v for v in rows if rows[v][0].startswith("gov/states/")]
for v in sorted(FINAL, key=lambda v: rows[v][0]):
    seen = 0
    for h in sorted({x for c in rows[v][1].values() for x in c}):
        if seen < 14 and (rows[v][0].count("/") <= 5):
            print(v, "|", homes[h][0], homes[h][1], "|", " -> ".join(str(short(get(n, v, h))) for n in NAMES)); seen += 1
print("\n##### Formula check against main")
for n in NAMES[1:]:
    tree = W / n
    git(tree, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "head")
    r = subprocess.run([sys.executable, "-B", "-m", "policyengine_core.scripts.policyengine_command", "check-formulas", "--base-ref", word("base")], cwd=tree, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": os.pathsep.join([CORE, str(tree)])})
    print(n, "rc", r.returncode, (r.stdout + r.stderr)[-1500:])
errors = {n: data[n]["errors"] for n in NAMES}
print("\n##### Errors"); print({n: len(e) for n, e in errors.items()})
print(json.dumps(errors[NAMES[-1]])[:3000])
