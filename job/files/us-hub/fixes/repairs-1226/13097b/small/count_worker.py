"""Runs the made-up homes of rules_count.py through the model in this tree and keeps the amounts on the runner."""
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent) if "__file__" in globals() else ".")
import rules_count as R  # noqa: E402
from policyengine_us import Simulation  # noqa: E402

NAME = sys.argv[1]
READ = {"ssi": ["ssi"], "optional": ["medicaid_optional_senior_or_disabled_countable_income"], "medically needy": ["medicaid_medically_needy_ssi_countable_income_monthly"],
        "care": ["ssi", "ia_ssa"], "blind": ["nh_ssp_unearned_income_deemed_from_ineligible_parent", "ssi"], "months": ["ssi", "ssi_countable_income"]}
groups = {}
for number, home in enumerate(R.homes()):
    groups.setdefault((home.get("test", "ssi"), home.get("year", 2026)), []).append((number, home))
out = {}
for (test, year), homes in groups.items():
    start = time.time()
    s = dict(people={}, tax_units={}, marital_units={}, households={}, families={}, spm_units={})
    ids, order, who = 0, [], []
    for number, home in homes:
        members, couple = [], []

        def add(label, **fields):
            order.append((number, label))
            members.append(f"p{number}_{label}")
            s["people"][members[-1]] = {k: ({f"{year}-{m:02d}": v for m in range(1, 13)} if k.startswith("ia_ssa_") else {year: v}) for k, v in fields.items() if v is not None}

        if "amount" in home:
            form = home["form"]
            ids += 3
            both = form.startswith("both")
            add("parent0", age=45, person_id=ids - 2, child_support_expense=12 * home["amount"] if "enters it" in form else None)
            if both:
                add("parent1", age=46, person_id=ids - 1)
            couple = list(members)
            add("child0", age=home["age"], person_id=ids, parent_1_id=ids - 2, parent_2_id=None if form.startswith("one id") else ids - 1,
                meets_ssi_disability_criteria=True, is_full_time_student=True, child_support_received=12 * home["amount"])
        else:
            first = ids + 1
            for i, p in enumerate(home["parents"]):
                ids += 1
                add(f"parent{i}", age=40 + i, person_id=ids, employment_income=R.yearly_wages(p), taxable_private_pension_income=12 * p["pension"] or None,
                    rental_income=12 * p["rent"] or None, child_support_expense=12 * p["pays"] or None, alimony_expense=12 * p.get("court_alimony", 0) or None)
            couple = list(members)
            for i, c in enumerate(home["children"]):
                ids += 1
                more = dict(ia_ssa_category="IN_HOME_CARE", ia_ssa_ihhrc_monthly_cost=home["cost"]) if test == "care" else {}
                disabled = {"is_blind": True} if test == "blind" else {"meets_ssi_disability_criteria": True}
                add(f"child{i}", age=c["age"], person_id=ids, parent_1_id=first, parent_2_id=first + 1 if len(couple) == 2 else None,
                    child_support_received=12 * (c["from_absent"] + c["from_home"]) or None, **(disabled if c["disabled"] else {}), **more)
        s["tax_units"][f"t{number}"] = dict(members=members)
        s["families"][f"f{number}"] = dict(members=members)
        s["spm_units"][f"s{number}"] = dict(members=members)
        s["households"][f"h{number}"] = dict(members=members, state_code={year: home["state"]})
        s["marital_units"][f"m{number}"] = dict(members=couple)
        for m in members[len(couple):]:
            s["marital_units"][f"m_{m}"] = dict(members=[m])
    sim = Simulation(situation=s)
    for variable in READ[test]:
        for (number, label), value in zip(order, sim.calculate(variable, year)):
            if label.startswith("child"):
                out.setdefault(str(number), {}).setdefault(variable, {})[label] = float(value)
    print(NAME, test, year, len(homes), "homes", len(order), "people", round(time.time() - start), "s", flush=True)
    del sim, s
pathlib.Path(f"/tmp/count-{NAME}.json").write_text(json.dumps(out))
