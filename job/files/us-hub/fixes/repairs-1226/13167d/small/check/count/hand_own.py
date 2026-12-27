"""Single households with exact amounts. by: who has Medi-Cal by the rule, worked out by hand."""


def case(title, by, people, units, couples=(), homes=None, y=2026, state="CA"):
    at = lambda d: {k: {str(y): v} for k, v in d.items()}; names = list(people); homes = homes or {"home": names}; single = [n for n in names if not any(n in c for c in couples)]
    return dict(title=title, y=y, names=names, by=by, situation=dict(people={n: at(v) for n, v in people.items()}, tax_units={u: {"members": m, **at(e)} for u, (m, e) in units.items()},
        marital_units={f"m_{c[0]}": {"members": list(c)} for c in [*couples, *[(n,) for n in single]]}, families={f"f_{h}": {"members": m} for h, m in homes.items()},
        households={h: {"members": m, "state_code": {str(y): state}} for h, m in homes.items()}))


E = {"medicaid_applicant_expects_to_file": True}; dep = {"is_tax_unit_dependent": True}; w = lambda x: {"employment_income": x} if x else {}


def claimed(title, by, x, g, y=2026, kids=1, blind=True, inside=False, age=20, named=True, state="CA"):
    """mother with x claims a child of 20 with g from the child's own tax unit"""
    p = dict(mother={"age": 43, "own_children_in_household": kids + 1, **w(x)}, son={"age": age, **w(g), **({"is_blind": True} if blind else {})}); p.update({f"child{i}": {"age": 8 + i, **dep} for i in range(kids)})
    if inside: p["son"].update(dep)
    elif named: p["son"]["medicaid_claiming_tax_unit_id"] = 1
    else: p["son"]["claimed_as_dependent_on_another_return"] = True
    u = dict(first=(["mother"] + (["son"] if inside else []) + [f"child{i}" for i in range(kids)], {**E, "tax_unit_id": 1}))
    if not inside: u["second"] = (["son"], {"tax_unit_id": 2})
    return case(title, by, p, u, y=y, state=state)


def parents(title, by, a, b, z, who="father", y=2025, state="CA"):
    """unmarried parents, child of 9 and brother of 16"""
    p = dict(father={"person_id": 1, "age": 45, **w(a)}, mother={"person_id": 2, "age": 43, **w(b)}, child={"person_id": 3, "age": 9, **dep, "parent_1_id": 1, "parent_2_id": 2},
             brother={"person_id": 4, "age": 16, **dep, **w(z), "parent_1_id": 1, "parent_2_id": 2}, grandmother={"person_id": 5, "age": 63, **w(30000)})
    if who == "own id": del p["brother"]["is_tax_unit_dependent"]; p["brother"]["medicaid_claiming_tax_unit_id"] = 1
    u = dict(first=(["father", "child"] + (["brother"] if who == "father" else []), {**E, "tax_unit_id": 1}), second=(["mother"] + (["brother"] if who == "mother" else []), {**E, "tax_unit_id": 2}), third=(["grandmother"] + (["brother"] if who == "grandmother" else []), {**E, "tax_unit_id": 3}))
    if who == "own id": u["fourth"] = (["brother"], {"tax_unit_id": 4})
    return case(title, by, p, u, homes=dict(home=["father", "mother", "child", "brother"], other=["grandmother"]), y=y, state=state)


def pair(title, by, x, a, b, y=2025, apart=False):
    """mother with x claims her child of 10, her son of 21 with a and his wife of 21 with b"""
    p = dict(mother={"age": 45, "own_children_in_household": 2, **w(x)}, son={"age": 21, **dep, **w(a)}, wife={"age": 21, **dep, **w(b)}, child={"age": 10, **dep})
    return case(title, by, p, dict(all=(list(p), E)), couples=[("son", "wife")], y=y, homes=dict(home=["mother", "son", "child"], other=["wife"]) if apart else None)


def cases():
    return [
        claimed("A1 2026: mother with 29,874 claims her blind son of 20 with 17,000 from his own tax unit (6012(a)(1)(A): he must file)", "mother no: 46,874 over 29,880", 29874, 17000, kids=0),
        claimed("A2 the same, son inside her tax unit", "mother no", 29874, 17000, kids=0, inside=True),
        claimed("A3 the same from his own unit, not blind", "mother no", 29874, 17000, kids=0, blind=False),
        claimed("A4 the same, blind, with 12,000: needn't file", "mother yes: 29,874", 29874, 12000, kids=0),
        claimed("A5 the same, blind, with 18,200", "mother no", 29874, 18200, kids=0),
        claimed("A6 2025, two more children: mother with 44,382, blind son with 17,000 needn't file (limit 17,750)", "mother yes: 44,382 under 44,388", 44382, 17000, y=2025, kids=2),
        claimed("A7 2026, unnamed return claims the blind son of 18 with 17,000, one more child", "mother no if she claims him (46,874), yes if an aunt does", 29874, 17000, age=18, named=False),
        claimed("A8 the same with 16,100, not blind", "mother no if she claims him, yes if an aunt does", 29874, 16100, age=18, blind=False, named=False),
        claimed("A9 the same with 16,100.01, not blind", "mother no if she claims him, yes if an aunt does", 29874, 16100.01, age=18, blind=False, named=False),
        claimed("A10 the same with 16,099, not blind", "mother yes", 29874, 16099, age=18, blind=False, named=False),
        parents("B1 2025: parents with 45,000 and 40,536, brother of 16 with 4,000 claimed by a grandmother", "child no: 89,536 over 85,548", 45000, 40536, 4000, "grandmother"),
        parents("B2 the same, brother with 0", "child yes", 45000, 40536, 0, "grandmother"),
        parents("B3 the father claims the brother, father 45,012: exactly 85,548", "child yes", 45012, 40536, 4000),
        parents("B4 the same with 45,012.01", "child no", 45012.01, 40536, 4000),
        parents("B5 the mother claims the brother, father 45,012", "child yes", 45012, 40536, 4000, "mother"),
        parents("B6 the father claims the brother from the brother's own unit, father 45,006", "child yes", 45006, 40536, 4000, "own id"),
        parents("B7 2021, before the start: father 35,000 and mother 35,506: 70,506, limit 70,500", "child no", 35000, 35506, 0, y=2021),
        parents("B8 2022, after the start: father 38,000 and mother 35,830: 73,830, limit 73,836", "child yes", 38000, 35830, 0, y=2022),
        parents("B9 Nevada 2025, parents with 45,000 and 40,546", "must not move", 45000, 40546, 4000, state="NV"),
        pair("C1 2025: mother with 24,382, son 20,000 and wife 12,000 on her return", "mother no: 56,382 over 44,388", 24382, 20000, 12000),
        pair("C2 the same, 44,382, son 0 and wife 12,000", "mother yes", 44382, 0, 12000),
        pair("C3 the same, 44,388, son 0 and wife 12,000", "mother yes", 44388, 0, 12000),
        pair("C4 the same, 44,388.01", "mother no", 44388.01, 0, 12000),
        pair("C5 44,382, wife with 12,000 in another home: she must file (f)(2)(B)", "mother no", 44382, 0, 12000, apart=True),
        claimed("A11 as A1 with 29,000: under both limits", "mother no: 46,000 over 29,880", 29000, 17000, kids=0),
        claimed("A12 as A1 with 6 for the son", "mother yes: 29,874, he needn't file", 29874, 6, kids=0),
        case("E1 2025: parents of 40 without a return, son of 17 with 41,650 in his own tax unit, entered as its head", "son yes: 41,650 under 41,664", dict(mother={"age": 40, "own_children_in_household": 1}, son={"age": 17, "is_tax_unit_head": True, **w(41650)}), dict(first=(["mother"], {}), second=(["son"], {})), y=2025),
        case("E2 the same, not entered as the head", "son yes", dict(mother={"age": 40, "own_children_in_household": 1}, son={"age": 17, **w(41650)}), dict(first=(["mother"], {}), second=(["son"], {})), y=2025),
        case("E3 the son of 18, not entered as the head", "son yes", dict(mother={"age": 40, "own_children_in_household": 1}, son={"age": 18, **w(41650)}), dict(first=(["mother"], {}), second=(["son"], {})), y=2025),
        case("D1 2025: person of 20 with 21,606 alone, medicaid_claiming_tax_unit_id names a unit that isn't entered, no flag", "not settled by the entries", dict(person={"age": 20, "medicaid_claiming_tax_unit_id": 9, **w(21606)}), dict(one=(["person"], {**E, "tax_unit_id": 1})), y=2025),
        case("D2 the same without the id", "yes", dict(person={"age": 20, **w(21606)}), dict(one=(["person"], {**E, "tax_unit_id": 1})), y=2025),
    ]
