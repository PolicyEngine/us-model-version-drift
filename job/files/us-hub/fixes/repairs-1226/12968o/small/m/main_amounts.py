"""On a GitHub runner: what main pays the claims of the Kansas test file ks_ui_benefits_already_paid.yaml and of the waiting-week file. Main has no input for the amount paid, so that input is left out. Prints each case's amounts, all its people together and each alone."""
import os, pathlib, subprocess, sys, time
import yaml

F = pathlib.Path(os.environ["PROBEDIR"])
CORE = next(p for p in sys.path if "/runtime/core-" in p)
main, tree = (F / "main").read_text().split()[0], "/w/main-amounts-tree"
subprocess.run(["git", "init", "-q", tree], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", main]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", tree, "checkout", "-q", "FETCH_HEAD"], check=True)
print("main at", subprocess.run(["git", "-C", tree, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), "| core", CORE.rsplit("/", 1)[1], flush=True)
sys.path[:0] = [CORE, tree]
os.chdir(tree)
from policyengine_core.simulations import SimulationBuilder
from policyengine_us import CountryTaxBenefitSystem
import policyengine_us
assert policyengine_us.__file__.startswith(tree), policyengine_us.__file__
system = CountryTaxBenefitSystem()
known = set(system.variables)


def amounts(case, people):
    y = case["period"]
    given = {n: {k: (v if isinstance(v, dict) else {y: v}) for k, v in case["input"]["people"][n].items() if k in known} for n in people}
    houses = {n: {"members": [m for m in h["members"] if m in people], "state_code": h["state_code"] if isinstance(h["state_code"], dict) else {y: h["state_code"]}} for n, h in case["input"]["households"].items() if set(h["members"]) & set(people)}
    builder = SimulationBuilder()
    builder.set_default_period(y)
    return [float(a) for a in builder.build_from_dict(system, {"people": given, "households": houses}).calculate("ks_ui", y)]


different = 0
for name in ("ks_ui_benefits_already_paid.yaml", "ks_ui_waiting_weeks.yaml"):
    print("##", name)
    for case in yaml.safe_load((F / name).read_text()):
        people = list(case["input"].get("people", {}))
        if not people:
            print(case["period"], "|", case["name"], "| no people named, left out")
            continue
        together, alone = amounts(case, people), [amounts(case, [p])[0] for p in people]
        different += sum(abs(a - b) > 0.005 for a, b in zip(together, alone))
        left_out = sorted({k for p in people for k in case["input"]["people"][p] if k not in known})
        print(case["period"], "|", case["name"], "| main", together, "| now", case["output"].get("ks_ui"), "| left out", left_out, flush=True)
print("people whose amount differs alone and beside the others:", different)
print("MAIN AMOUNTS DONE")
