"""EAEDC in random homes where a report gives the size of the unit or two or more of its members. Usage: check_reported.py OUT.json"""
import json
import pathlib
import random
import sys

from policyengine_us import Simulation

here = pathlib.Path(__file__).resolve().parent
source = (here / "check_random.py").read_text()
names = {}
exec(compile(source[: source.index("\ndrawn = ")], "check_random.py", "exec"), names)
rng = random.Random(1226)
homes, reports = [], []
while len(homes) < 1500:
    people, arrangement = names["draw"]()
    for p in people:
        p["receipt"] = None  # the rule on SSI recipients' income changes these homes on purpose
    size = rng.choice([1, 2, 3])
    if rng.random() < 0.5 and len(people) > 1:
        size = 0
        for p in rng.sample(people, rng.randint(2, len(people))):
            p["report"] = "INCLUDED"
    homes.append((people, arrangement, False))
    reports.append(size)
s = names["situation"](homes)
for h, size in enumerate(reports):
    s["spm_units"][f"h{h:04d}"]["ma_eaedc_reported_assistance_unit_size"] = {"2026-05": size}
sim = Simulation(situation=s)
out = {v: [round(float(x), 2) for x in sim.calculate(v, "2026-05")]
       for v in ["ma_eaedc_if_claimed", "ma_eaedc_eligible", "ma_eaedc_assistance_unit_member", "ma_eaedc_standard_assistance", "ma_eaedc_net_income"]}
pathlib.Path(sys.argv[1]).write_text(json.dumps(out))
print("reported homes", len(homes), "with a size", sum(x > 0 for x in reports), "paid", sum(x > 0 for x in out["ma_eaedc_if_claimed"]))
