"""On a GitHub runner: single households on main, on the commit before and on the new commit, with the yearly amounts; then the 5,304 families of the earlier rounds (probe.yaml) on the new commit."""
import json, os, pathlib, shutil, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent; F = pathlib.Path(os.environ.get("PROBEDIR", HERE)); C3 = HERE.parents[2] / "13167c/small"; PATHS = [str(HERE), str(C3 / "count"), str(C3 / "check/count")]; sys.path[:0] = PATHS


def cases():
    from hand2 import case, young_mother, brother, stepmother, E, S, dep, w
    r = [young_mother("older error: father 25 with 70,000, mother of 18 with 4,000 claimed by an aunt, child of 1", "child no: 74,000 over 72,684", 70000, 4000)]
    b = brother("older error: 2025, unmarried parents with 45,000 and 40,000, brother of 16 with 4,000 claimed by a grandmother", "child no: 89,000 over 85,548", 4000); b["situation"]["people"]["mother"]["employment_income"] = {"2025": 40000}; r.append(b)
    s = stepmother("older error: father 72,600, stepmother of 18 with 460 on her mother's return, child of 9 claimed by the mother elsewhere", "child no: 73,060 over 72,684", 460); s["situation"]["people"]["father"]["employment_income"] = {"2026": 72600}; r.append(s)
    def couple(title, by, m, son, wife, y=2025): return case(title, by, dict(mother={"age": 45, **w(m)}, son={"age": 21, **dep, **w(son)}, wife={"age": 21, **dep, **w(wife)}, child={"age": 10, **dep}), dict(all=(["mother", "son", "wife", "child"], E)), couples=[("son", "wife")], y=y)
    r += [couple("older error: 2025, mother 20,000, claimed son of 21 with 20,000 and his wife with 12,000, child of 10", "mother no: 52,000 over 44,388", 20000, 20000, 12000), couple("2025, the same, mother 24,382", "mother no: 56,382", 24382, 20000, 12000),
          couple("2025, son without wages, wife with 12,000, mother 44,382", "mother yes", 44382, 0, 12000), couple("2025, son with 8,000, wife with 12,000, mother 44,382", "mother no if the couple files separate returns: 64,382, else yes", 44382, 8000, 12000), couple("2026, mother 20,000, son 20,000, wife 12,000", "mother no: 52,000 over 45,528", 20000, 20000, 12000, 2026)]
    def other(title, by, m, d, wed=True):
        p = dict(mother={"age": 43, "own_children_in_household": 1, **w(m)}, daughter={"age": 20, "medicaid_claiming_tax_unit_id": 1, **w(d)}); u = dict(first=(["mother"], {**E, "tax_unit_id": 1}), second=(["daughter"], {"tax_unit_id": 2}))
        if wed: p["husband"] = {"age": 25, **w(30000)}; u["third"] = (["husband"], {**E, "tax_unit_id": 3, "filing_status": "SEPARATE"})
        return case(title, by, p, u, couples=[("daughter", "husband")] if wed else [])
    r += [other("older error: mother 29,000 claims a married daughter of 20 with 4,000 from another tax unit, husband files apart", "mother no: 33,000 over 29,880", 29000, 4000), other("the same, 29,874 and 460", "mother no: 30,334", 29874, 460), other("the same, daughter unmarried", "mother yes", 29874, 460, False)]
    def son(title, by, m, name=None, wages=20000):
        p = dict(mother={"age": 43, "own_children_in_household": 2, **w(m)}, child={"age": 8, **dep}, son={"age": 18, "claimed_as_dependent_on_another_return": True, **w(wages)}, aunt={"age": 45, **w(40000)})
        if name: p["son"]["medicaid_claiming_tax_unit_id"] = name
        return case(title, by, p, dict(first=(["mother", "child"], {**E, "tax_unit_id": 1}), second=(["son"], {"tax_unit_id": 2}), third=(["aunt"], {**E, "tax_unit_id": 3})), homes=dict(home=["mother", "child", "son"], other=["aunt"]))
    r += [son("older error: mother 20,000 and child of 8, son of 18 with 20,000 whom an unnamed return claims", "mother no if she claims him: 40,000 over 37,716", 20000), son("the same, mother 29,874", "mother no if she claims him: 49,874; yes if an aunt does", 29874),
          son("the same, the mother's return named", "mother no: 49,874", 29874, 1), son("the same, an aunt's return named", "mother yes", 29874, 3), son("mother 29,874, son with 4,000 whom an unnamed return claims", "mother yes: he needn't file", 29874, None, 4000)]
    def aunt(title, by, name=None):
        p = dict(son={"age": 18, "claimed_as_dependent_on_another_return": True, **w(20000)}, aunt={"age": 45, "own_children_in_household": 1, **w(29874)}, cousin={"age": 9, **dep})
        if name: p["son"]["medicaid_claiming_tax_unit_id"] = 2
        return case(title, by, p, dict(first=(["son"], {"tax_unit_id": 1}), second=(["aunt", "cousin"], {**E, "tax_unit_id": 2})), homes=dict(home=["son"], other=["aunt", "cousin"]))
    r += [aunt("aunt in another home with 29,874 and a child, son of 18 with 20,000 whom an unnamed return claims", "aunt no if she claims him, else yes"), aunt("the same, the aunt's return named", "aunt no: 49,874", 2)]
    def home(title, by, father, mother, second, extra, e2, y=2025):
        p = dict(father={"person_id": 1, "age": 45, **w(father)}, mother={"person_id": 2, "age": 43, **mother}, child={"person_id": 3, "age": 9, **dep, "parent_1_id": 1, "parent_2_id": 2}, brother={"person_id": 4, "age": 18 if "wife" in extra else 16, **dep, "parent_1_id": 1, "parent_2_id": 2, **w(4000)}, **extra)
        u = dict(first=(["father", "child"], {**E, "tax_unit_id": 1}), second=(second, {**e2, "tax_unit_id": 2}))
        if "grandmother" in extra: u["third"] = (["grandmother"], {**E, "tax_unit_id": 3})
        return case(title, by, p, u, couples=[("brother", "wife")] if "wife" in extra else [], homes=dict(home=["father", "mother", "child", "brother"], other=list(extra)), y=y)
    r += [home("2025, brother on the return of a mother whom a grandmother claims, father 85,536", "child no: 89,536 over 85,548", 85536, {"medicaid_claiming_tax_unit_id": 3}, ["mother", "brother"], dict(grandmother={"person_id": 5, "age": 63, **w(30000)}), {}),
          home("2025, brother on a return of the mother and an uncle", "child no if the uncle claims him: 89,536", 45000, w(40536), ["mother", "uncle", "brother"], dict(uncle={"person_id": 5, "age": 44}), E),
          home("2025, brother of 18 whose wife lives in another home, both on the mother's return", "child no: 89,536", 45000, w(40536), ["mother", "brother", "wife"], dict(wife={"person_id": 5, "age": 19, **dep}), E)]
    return r


def model(name):
    from policyengine_us import Simulation
    word = lambda e: " ".join("yes" if x else "no" for x in e)
    for c in cases():
        sim = Simulation(situation=c["situation"]); y = c["y"]; get = lambda v: [x for x in sim.calculate(v, y)]
        if name == "main": print("HAND", c["title"], "| by hand:", c["by_hand"], "|", c["names"])
        print(f"    {name:7}", c["title"][:60], "|", word(get("is_medicaid_eligible")), "| size", [int(x) for x in get("medicaid_household_size")], "income", [round(float(x), 2) for x in get("medicaid_household_income")],
              "settled", word(get("medicaid_household_is_settled")) if name != "main" else "-", "amount", [round(float(x), 2) for x in get("medicaid")], flush=True)
