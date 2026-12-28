"""Calculates the made-up homes with the tree in front of the path. Usage: calc.py <output file> <main|change>"""
import json, sys, time
import numpy as np
from homes import groups
from policyengine_us import Simulation

TARGET = {"VA": "va_itemized_deductions", "CO": "co_state_addback", "MD": "md_itemized_deductions", "MO": "mo_net_state_income_taxes",
          "MT": "mt_state_income_tax_itemized_add_back", "OR": "or_itemized_deductions", "UT": "ut_federal_deductions_for_taxpayer_credit",
          "NE": "ne_itemized_deductions", "IA": "ia_itemized_deductions_unit"}
FACTS = ["adjusted_gross_income", "itemized_medical_expenses", "state_withheld_income_tax", "local_income_tax", "state_and_local_sales_tax",
         "standard_deduction", "tax_unit_itemizes", "state_and_local_sales_or_income_tax", "salt_deduction", "itemized_taxable_income_deductions"]
RESULTS = ["state_income_tax", "income_tax", "household_net_income"]
new = sys.argv[2] == "change"


def situation(homes, year, taxes):
    p, t, h, f, s, m = {}, {}, {}, {}, {}, {}
    for home in homes:
        k = str(home["id"])
        people = [{"age": home["age"], "employment_income": home["wages"], "charitable_cash_donations": home["gifts"], "other_medical_expenses": home["medical"], "real_estate_taxes": home["real"]}]
        if home["status"] == "JOINT":
            people.append({"age": max(home["age"] - 2, 25), "employment_income": home["second"]})
        if home["status"] == "HEAD_OF_HOUSEHOLD":
            people.append({"age": 10, "employment_income": 0})
        names = []
        for i, person in enumerate(people):
            names.append(f"p{k}_{i}")
            p[names[-1]] = {n: {year: v} for n, v in person.items()}
        unit = {"members": names, "personal_property_taxes": {year: home["personal"]}}
        if new:
            unit["state_and_local_tax_election"] = {year: home["elect"] or "NOT_REPORTED"}
            unit["va_conformity_addition"] = {year: home["add"]}
            unit["va_conformity_subtraction"] = {year: home["sub"]}
        if taxes:
            unit["state_withheld_income_tax"] = {year: home["income_tax"]}
            unit["local_income_tax"] = {year: home["local_tax"]}
            unit["state_and_local_sales_tax"] = {year: home["sales_tax"]}
        t["t" + k] = unit
        h["h" + k] = {"members": names, "state_code": {year: home["state"]}}
        f["f" + k] = {"members": names}
        s["s" + k] = {"members": names}
        if home["status"] == "HEAD_OF_HOUSEHOLD":
            m["m" + k] = {"members": names[:1]}
            m["n" + k] = {"members": names[1:]}
        else:
            m["m" + k] = {"members": names}
    return {"people": p, "tax_units": t, "households": h, "families": f, "spm_units": s, "marital_units": m}


out = {}
for name, homes, years, taxes in groups():
    for year in years:
        began = time.time()
        sim = Simulation(situation=situation(homes, year, taxes))
        columns = {v: np.asarray(sim.calculate(v, year), dtype=float) for v in FACTS + RESULTS}
        status = sim.calculate("filing_status", year)
        status = status.decode_to_str() if hasattr(status, "decode_to_str") else sim.calculate("filing_status", year, decode_enums=True)
        columns["filing_status"] = [str(x).split(".")[-1] for x in status]
        known = {"SINGLE", "JOINT", "HEAD_OF_HOUSEHOLD", "SEPARATE", "SURVIVING_SPOUSE"}
        assert set(columns["filing_status"]) <= known, set(columns["filing_status"])
        for state in sorted({home["state"] for home in homes}):
            if state in TARGET and not (state == "IA" and year > 2022):
                columns[TARGET[state]] = np.asarray(sim.calculate(TARGET[state], year), dtype=float)
        out[f"{name}|{year}"] = {v: [x if isinstance(x, str) else float(x) for x in c] for v, c in columns.items()}
        print(sys.argv[2], name, year, len(homes), "homes", round(time.time() - began), "s", flush=True)
json.dump({"target": TARGET, "values": out}, open(sys.argv[1], "w"))
