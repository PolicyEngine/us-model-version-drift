"""One version of policyengine-us: every household of cases.json in a Simulation of its own. Entries that this version doesn't know are left out and listed."""
import copy, importlib.metadata, json, re, sys, time, traceback, warnings

warnings.filterwarnings("ignore")
tree, version, sha, cases, target = sys.argv[1:]
sys.path.insert(0, tree)
import numpy as np  # noqa: E402
import policyengine_core, policyengine_us  # noqa: E402,E401
from policyengine_us import Simulation  # noqa: E402

assert policyengine_us.__file__.startswith(tree + "/"), policyengine_us.__file__
V = Simulation.default_tax_benefit_system_instance.variables
packages = {n: importlib.metadata.version(n) for n in ("policyengine-core", "numpy", "pandas", "spm-calculator", "microdf-python")}
print(version, sha, packages, len(V), "variables", flush=True)


def periods(value, years, monthly):
    """{period: value} for one entry."""
    if isinstance(value, dict) and "each_month" in value:
        return {f"{y}-{m:02d}": value["each_month"] for y in years for m in range(1, 13)}
    if isinstance(value, dict) and "months" in value:
        return value["months"]
    if monthly:
        raise ValueError("a monthly entry needs each_month")
    return {str(y): value for y in years}


def build(case):
    left, situation = [], {"people": {}}
    alias = case["alias"]
    groups = {"people": copy.deepcopy(case["people"]), **copy.deepcopy(case["units"])}
    for kind, units in case["only"].get(version, {}).items():
        for name, entries in units.items():
            groups[kind][name].update(entries)
    for kind, units in groups.items():
        situation[kind] = {}
        for name, entries in units.items():
            row = situation[kind][name] = {}
            for key, value in entries.items():
                if key == "members":
                    row[key] = value
                    continue
                k = key if key in V else alias.get(key, key)
                if k not in V:
                    left.append(f"{name}.{key}")
                    continue
                row[k] = periods(value, case["years"], V[k].definition_period == "month")
    return situation, left


def words(x):
    return x.decode_to_str() if hasattr(x, "decode_to_str") else x


def read(sim, case, name, period):
    k = name if name in V else case["alias"].get(name, name)
    if k not in V:
        return {"absent": True}
    v = V[k]
    monthly = v.definition_period == "month"
    if len(period) > 4 and not monthly:
        x = sim.calculate(k, period[:4]); how = "the year's"
    elif len(period) == 4 and monthly:
        x = sim.calculate_add(k, period) if v.value_type is float else sim.calculate(k, period + "-01"); how = "sum of 12 months"
    else:
        x = sim.calculate(k, period); how = ""
    x = np.asarray(words(x)).tolist()
    x = [round(y, 6) if isinstance(y, float) else y for y in x]
    ids = [str(i) for i in sim.populations[v.entity.key].ids]
    return {"name": k, "by": dict(zip(ids, x)), "how": how, **({"sum": round(sum(x), 4)} if all(isinstance(y, (int, float)) for y in x) else {})}


answers, began = {}, time.time()
for case in json.load(open(cases)):
    row = {"left_out": [], "results": {}}
    try:
        situation, row["left_out"] = build(case)
        sim = Simulation(situation=situation)
        for name, period in case["out"]:
            try:
                row["results"][f"{name}@{period}"] = read(sim, case, name, period)
            except Exception as error:
                row["results"][f"{name}@{period}"] = {"error": type(error).__name__ + ": " + re.sub(r"\s+", " ", str(error))[:300]}
    except Exception:
        row["stopped"] = traceback.format_exc()[-900:]
    answers[case["id"]] = row
    print(version, case["id"], json.dumps({k: r.get("sum", r.get("by", "absent" if r.get("absent") else "ERROR " + r.get("error", "")[:90])) for k, r in row["results"].items()})[:700], "| left out:", ",".join(sorted({e.split('.')[1] for e in row["left_out"]})), row.get("stopped", "")[-250:], flush=True)
    json.dump({"version": version, "commit": sha, "core": packages["policyengine-core"], "packages": packages, "seconds": round(time.time() - began), "cases": answers}, open(target, "w"))
