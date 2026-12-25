"""Kentucky K-TAP: the same households on main and with this change."""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.join(HERE, "repo")
CORE = sys.argv[1]
TREES = {"main": os.path.join(HERE, "head_from_main.patch"), "now": None}

CHILD = r'''
import json, sys
sys.path[:0] = [sys.argv[1], sys.argv[2]]
import policyengine_us, policyengine_core
from policyengine_us import Simulation
from policyengine_us.system import system
print("tree", policyengine_us.__file__, "core", policyengine_core.__file__, file=sys.stderr)
known = system.variables
out = {}
for case in json.load(open(sys.argv[3])):
    people, dropped = {}, []
    for name, given in case["people"].items():
        person = {}
        for variable, value in given.items():
            if variable not in known:
                dropped.append(variable)
                continue
            if isinstance(value, dict):
                person[variable] = value
                continue
            monthly = known[variable].definition_period == "month"
            person[variable] = {case["months"][0] if monthly else case["months"][0][:4]: value}
        people[name] = person
    members = list(people)
    year = case["months"][0][:4]
    unit = {"members": members}
    for variable, value in case.get("unit", {}).items():
        if variable not in known:
            dropped.append(variable)
            continue
        monthly = known[variable].definition_period == "month"
        unit[variable] = {case["months"][0] if monthly else year: value}
    situation = {
        "people": people,
        "spm_units": {"family": unit},
        "households": {"home": {"members": members, "state_code": {year: "KY"}}},
    }
    if case.get("couples") is not None:
        situation["marital_units"] = {f"m{i}": {"members": g} for i, g in enumerate(case["couples"])}
    sim = Simulation(situation=situation)
    size = "ky_ktap_benefit_group_size" if "ky_ktap_benefit_group_size" in known else "spm_unit_size"
    row = {}
    for month in case["months"]:
        when = month if known[size].definition_period == "month" else year
        row[month] = [int(sim.calculate(size, when)[0]), round(float(sim.calculate("ky_ktap", month)[0]), 3),
                      bool(sim.calculate("ky_ktap_income_eligible", month)[0]), bool(sim.calculate("ky_ktap_eligible", month)[0])]
    out[case["name"]] = {"rows": row, "marital_units": int(sim.populations["marital_unit"].count), "dropped": dropped}
print("RESULT" + json.dumps(out))
'''

JAN = ["2026-01"]
S = {"is_in_secondary_school": True}
W = "employment_income_before_lsr"


def couple(name, husband=None, wife=None, months=JAN, **more):
    h, w = {"age": 22, **(husband or {})}, {"age": 19, **S, **(wife or {})}
    return {"name": name, "months": months, "people": {"husband": h, "wife": w, "baby": {"age": 1}}, "couples": [["husband", "wife"], ["baby"]], **more}


CASES = [
    couple("couple, wife in high school, no income"),
    *[couple(f"couple, husband's wages {m} a month", {W: m * 12}) for m in (1021, 1022, 1100, 1169, 1170)],
    couple("couple, wife turns 19 in July", wife={"age": 18, "monthly_age": {"2026-06": 18, "2026-07": 19}}, months=["2026-06", "2026-07"]),
    couple("couple, husband on SSI", {"age": 30, "receives_ssi": True}),
    couple("couple, husband a stepparent", {"age": 25, "ky_ktap_stepparent_without_common_child": True}),
    couple("couple, January 2023, wife of 17 out of school", wife={"age": 17, "is_in_secondary_school": False}, months=["2023-01"]),
    couple("couple, both entered as parents", {"own_children_in_household": 1}, {"own_children_in_household": 1}),
    {"name": "couple, both out of school", "months": JAN, "people": {"husband": {"age": 22}, "wife": {"age": 19}, "baby": {"age": 1}}, "couples": [["husband", "wife"], ["baby"]]},
    {"name": "grandmother, student of 19, baby, own marital units", "months": JAN, "people": {"grandmother": {"age": 45}, "student": {"age": 19, **S}, "baby": {"age": 1}}, "couples": [["grandmother"], ["student"], ["baby"]]},
    {"name": "grandmother, student of 19, baby, no marital units", "months": JAN, "people": {"grandmother": {"age": 45}, "student": {"age": 19, **S}, "baby": {"age": 1}}},
    {"name": "unmarried couple, one in high school", "months": JAN, "people": {"father": {"age": 22}, "mother": {"age": 19, **S}, "baby": {"age": 1}}, "couples": [["father"], ["mother"], ["baby"]]},
    {"name": "unmarried couple, both entered as parents", "months": JAN, "people": {"father": {"age": 22, "own_children_in_household": 1}, "mother": {"age": 19, "own_children_in_household": 1, **S}, "baby": {"age": 1}}, "couples": [["father"], ["mother"], ["baby"]]},
    {"name": "grandmother with the couple and the baby", "months": JAN, "people": {"grandmother": {"age": 45}, "husband": {"age": 22}, "wife": {"age": 19, **S}, "baby": {"age": 1}}, "couples": [["grandmother"], ["husband", "wife"], ["baby"]]},
    {"name": "grandmother with a couple out of school and the baby", "months": JAN, "people": {"grandmother": {"age": 45}, "husband": {"age": 22}, "wife": {"age": 19}, "baby": {"age": 1}}, "couples": [["grandmother"], ["husband", "wife"], ["baby"]]},
    {"name": "parent of 19 in high school, baby", "months": JAN, "people": {"parent": {"age": 19, **S}, "baby": {"age": 0}}},
    {"name": "two parents of 19 in high school, baby", "months": JAN, "people": {"parent": {"age": 19, **S}, "other": {"age": 19, **S}, "baby": {"age": 0}}},
    {"name": "parent of 25 in school, wages 1100, child of 4", "months": JAN, "people": {"parent": {"age": 25, W: 13200, **S}, "child": {"age": 4}}},
    {"name": "January 2023, parent of 17 out of school, baby", "months": ["2023-01"], "people": {"parent": {"age": 17, "is_in_secondary_school": False}, "baby": {"age": 0}}},
    {"name": "three people, wages 1169, assets 10000", "months": JAN, "people": {"parent": {"age": 30, W: 14028}, "a": {"age": 5}, "b": {"age": 7}}, "unit": {"spm_unit_cash_assets": 10000}},
    {"name": "two people, wages 1000, child support 50", "months": JAN, "people": {"parent": {"age": 30, W: 12000, "child_support_received": {"2026": 600}}, "child": {"age": 5}}},
    {"name": "two people, unemployment pay 552", "months": JAN, "people": {"parent": {"age": 30, "unemployment_compensation": 6624}, "child": {"age": 5}}},
    {"name": "two people, unemployment pay 553", "months": JAN, "people": {"parent": {"age": 30, "unemployment_compensation": 6636}, "child": {"age": 5}}},
    *[{"name": f"stepparent's wages {m} a month, {left} left for the group", "months": JAN, "people": {"parent": {"age": 35}, "child": {"age": 7}, "step": {"age": 36, W: m * 12, "ky_ktap_stepparent_without_common_child": True}}, "unit": {"ky_ktap_attributed_income": left}} for m, left in ((1156, 500), (1207, 551), (1208, 552))],
    {"name": "pregnant adult of 30 alone", "months": JAN, "people": {"adult": {"age": 30, "is_pregnant": True}}},
    {"name": "two people entered without marital units", "months": JAN, "people": {"adult": {"age": 45}, "student": {"age": 19, **S}}},
]

tmp = os.environ.get("TMPDIR", "/tmp")
cases = os.path.join(tmp, "cases.json")
json.dump(CASES, open(cases, "w"))
results, bad = {}, 0
for name, patch in TREES.items():
    tree = REPO
    if patch:  # HEAD without this pull request is main
        tree = os.path.join(tmp, "tree-" + name)
        os.makedirs(tree)
        archive = subprocess.Popen(["git", "-C", REPO, "archive", "HEAD"], stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", tree], stdin=archive.stdout, check=True)
        if archive.wait():
            sys.exit("no archive")
        subprocess.run(["git", "apply", "-R", "--whitespace=nowarn", patch], cwd=tree, check=True)
        left = os.path.join(tree, "policyengine_us/variables/gov/states/ky/dcbs/ktap/eligibility/ky_ktap_benefit_group_member.py")
        print("main has the new variable:", os.path.exists(left))
    done = subprocess.run([sys.executable, "-I", "-c", CHILD, CORE, tree, cases], capture_output=True, text=True)
    print(name, done.returncode, [l for l in done.stderr.splitlines() if l.startswith("tree")])
    line = [l for l in done.stdout.splitlines() if l.startswith("RESULT")]
    if done.returncode or not line:
        bad = 1
        print(done.stderr[-3000:])
        continue
    results[name] = json.loads(line[0][6:])
print("people / grant / income test / eligible")
for case in CASES:
    for month in case["months"]:
        print(f"{case['name']} | {month} | " + " | ".join(f"{t}: {results[t][case['name']]['rows'][month]}" for t in results))
print("marital units made:", {c["name"]: results["now"][c["name"]]["marital_units"] for c in CASES if "couples" not in c} if "now" in results else "")
print("inputs main doesn't have:", {k: v["dropped"] for k, v in results.get("main", {}).items() if v["dropped"]})
sys.exit(bad)
