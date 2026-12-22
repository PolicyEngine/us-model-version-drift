"""California applicant test: does rounding choose which $450 deduction a family gets? 400 made-up families each of one, two, three and four workers."""
import numpy as np
import policyengine_core, importlib.metadata as m
from policyengine_us import Simulation

for W in (1, 2, 3, 4):
    rng = np.random.default_rng(1222)
    YEAR, N = 2026, 400
    people, units, households = {}, {}, {}
    for i in range(N):
        names = []
        for j in range(W):
            people[f"p{i}_{j}"] = {"age": {YEAR: 40 if j == 0 else 19 + j}, "employment_income": {YEAR: round(float(rng.uniform(6000, 26000)), 2)}}
            names.append(f"p{i}_{j}")
        people[f"p{i}_k"] = {"age": {YEAR: 6}}
        names.append(f"p{i}_k")
        units[f"u{i}"] = {"members": names}
        households[f"h{i}"] = {"members": names, "state_name": {YEAR: "CA"}}
    sim = Simulation(situation={"people": people, "spm_units": units, "families": units, "tax_units": units, "households": households})
    gross = sim.calculate("ca_tanf_earned_income", YEAR).astype(np.float64)
    from_people = sim.calculate("ca_tanf_earned_income_person", YEAR, map_to="spm_unit").astype(np.float64)
    person = sim.calculate("employment_income", YEAR).astype(np.float64).reshape(N, W + 1)
    applicant = sim.calculate("ca_tanf_countable_income_applicant", YEAR).astype(np.float64)
    per_worker = np.maximum(person / 12 - 450, 0).sum(1) * 12
    once = np.maximum(person.sum(1) / 12 - 450, 0) * 12
    print("== workers", W, "core", policyengine_core.__file__.split("core-")[-1][:8], "families", N)
    print("two sums differ:", int((gross != from_people).sum()), "largest gap $", round(float(abs(gross - from_people).max()), 4))
    print("$450 for each worker:", int((abs(applicant - per_worker) < 1).sum()), "| $450 once:", int((abs(applicant - once) < 1).sum()))
    i = int(np.argmax(abs(applicant - per_worker)))
    print("example: pay", person[i].tolist(), "applicant income", round(applicant[i], 2), "| each worker", round(per_worker[i], 2), "| once", round(once[i], 2))
