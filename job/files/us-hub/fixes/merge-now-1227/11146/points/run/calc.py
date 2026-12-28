"""Calculates every home with the tree in front of the path. Homes with the same set of entries and year stand together."""
import json, sys
from collections import defaultdict
import numpy as np
from homes import NAMED, TARGET, random_homes
from policyengine_us import CountryTaxBenefitSystem, Simulation

known = CountryTaxBenefitSystem().variables
new = "state_and_local_tax_election" in known
FACTS = {"agi": "adjusted_gross_income", "std": "standard_deduction", "itemizes": "tax_unit_itemizes", "inc": "state_withheld_income_tax", "loc": "local_income_tax",
         "sal": "state_and_local_sales_tax", "paid": "itemized_medical_expenses", "line5a": "state_and_local_sales_or_income_tax", "salt": "salt_deduction", "tax": "state_income_tax"}
groups = defaultdict(list)
for h in NAMED:
    groups["named", True, h["year"]].append(h)
for h in random_homes():
    groups["random", True, h["year"]].append(h)
    groups["estimated", False, h["year"]].append(h)
out = {}
for (kind, taxes, year), homes in groups.items():
    p, t, hh, fam, spm, mar = {}, {}, {}, {}, {}, {}
    for i, h in enumerate(homes):
        names = [f"p{i}"]
        p[names[0]] = {"age": h["age"], "employment_income": h["wages"], "taxable_private_pension_income": h["pension"], "other_medical_expenses": h["medical"], "charitable_cash_donations": h["gifts"],
                       "real_estate_taxes": h["real"], "deductible_mortgage_interest": h["mortgage"]}
        if h["status"] == "JOINT":
            names.append(f"q{i}")
            p[names[1]] = {"age": h["age"], "employment_income": h["second"], "deductible_mortgage_interest": 0}
        if h["status"] == "HEAD_OF_HOUSEHOLD":
            names.append(f"c{i}")
            p[names[1]] = {"age": 9, "employment_income": 0, "deductible_mortgage_interest": 0}
        unit = {"personal_property_taxes": h["personal"]}
        if taxes:
            unit |= {"state_withheld_income_tax": h["inc"], "local_income_tax": h["loc"], "state_and_local_sales_tax": h["sal"]}
        if new:
            unit |= {"state_and_local_tax_election": h["elect"] or "NOT_REPORTED", "va_conformity_addition": h["add"], "va_conformity_subtraction": h["sub"]}
        t[f"t{i}"] = {"members": names, **{k: {year: v} for k, v in unit.items()}}
        for n in names:
            p[n] = {k: {year: v} for k, v in p[n].items()}
        hh[f"h{i}"], fam[f"f{i}"], spm[f"s{i}"] = {"members": names, "state_code": {year: h["state"]}}, {"members": names}, {"members": names}
        if h["status"] == "HEAD_OF_HOUSEHOLD":
            mar[f"m{i}"], mar[f"n{i}"] = {"members": names[:1]}, {"members": names[1:]}
        else:
            mar[f"m{i}"] = {"members": names}
    sim = Simulation(situation={"people": p, "tax_units": t, "households": hh, "families": fam, "spm_units": spm, "marital_units": mar})
    facts = {k: [float(x) for x in np.asarray(sim.calculate(v, year), dtype=float)] for k, v in FACTS.items()}
    status = sim.calculate("filing_status", year)
    status = status.decode_to_str() if hasattr(status, "decode_to_str") else sim.calculate("filing_status", year, decode_enums=True)
    status = [str(x).split(".")[-1] for x in status]
    wanted = {s: [float(x) for x in np.asarray(sim.calculate(TARGET[s], year), dtype=float)] for s in sorted({h["state"] for h in homes})}
    for i, h in enumerate(homes):
        assert status[i] == h["status"], (h["name"], status[i])
        out[f"{kind}|{h['name']}"] = {"value": wanted[h["state"]][i], **{k: v[i] for k, v in facts.items()}}
    print(sys.argv[2], kind, year, len(homes), flush=True)
json.dump(out, open(sys.argv[1], "w"))
