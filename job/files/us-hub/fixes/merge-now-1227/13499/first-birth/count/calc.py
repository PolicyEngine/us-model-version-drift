"""calc.py <label> <out> [right]: the factor and the funding of every home in the tree on the path. Homes that enter is_parent run by themselves."""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import homes as H
import numpy as np
from policyengine_us import Simulation

label, out = sys.argv[1], pathlib.Path(sys.argv[2])
drawn = [H.draw(i) for i in range(H.N)]
FACTOR = "il_isbe_was_teen_parent_at_first_birth"


def run(pool, website, given=None):
    s = H.situation(pool, website)
    if given is not None:
        for h in pool:
            s["spm_units"][f"h{h['i']}"][FACTOR] = {"2026": bool(h["right"])}
    sim = Simulation(situation=s)
    flag = sim.calculate(FACTOR, 2026)
    money = sum(np.asarray(sim.calculate(v, 2026, map_to="spm_unit"), dtype=float) for v in ("il_pi", "il_pfae"))
    return {h["i"]: [bool(f), round(float(m), 2)] for h, f, m in zip(pool, flag, money)}


result = {}
for website in (False, True):
    for said in (False, True):
        pool = [h for h in drawn if any("is_parent" in e for e in h["entries"]) == said]
        for k in range(0, len(pool), 250):
            part = pool[k : k + 250]
            for i, x in run(part, website).items():
                result[f"{int(website)}-{i}"] = x
            if label == "now":
                for i, x in run(part, website, "right").items():
                    result[f"law-{int(website)}-{i}"] = x
(out / f"{label}.json").write_text(json.dumps(result))
print(label, len(result), "results")
