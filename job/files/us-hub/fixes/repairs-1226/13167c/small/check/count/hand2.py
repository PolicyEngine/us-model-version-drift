"""Single households with exact amounts, worked out by hand. by_hand: who has Medi-Cal by the rule."""


def case(title, by_hand, people, units, couples=(), homes=None, y=2026, state="CA"):
    """people: name -> entries. units: name -> (members, entries). couples: pairs. homes: name -> members (one home if left out)."""
    at = lambda d: {k: {str(y): v} for k, v in d.items()}; names = list(people); homes = homes or {"home": names}; single = [n for n in names if not any(n in c for c in couples)]
    return dict(title=title, y=y, names=names, by_hand=by_hand, situation=dict(
        people={n: at(v) for n, v in people.items()}, tax_units={u: {"members": m, **at(e)} for u, (m, e) in units.items()},
        marital_units={f"m_{c[0]}": {"members": list(c)} for c in [*couples, *[(n,) for n in single]]}, families={f"f_{h}": {"members": m} for h, m in homes.items()},
        households={h: {"members": m, "state_code": {str(y): state}} for h, m in homes.items()}))


E = {"medicaid_applicant_expects_to_file": True}; S = {**E, "filing_status": "SEPARATE", "cohabitating_spouses": True}; dep = {"is_tax_unit_dependent": True}; w = lambda x: {"employment_income": x}


def young_mother(title, by, x, hers, claimed_by="aunt", links=(901, 902)):
    p = dict(father={"person_id": 1, "age": 25, "own_children_in_household": 1, **w(x)}, mother={"person_id": 2, "age": 18, "own_children_in_household": 1, **dep, **w(hers)},
             child={"person_id": 3, "age": 1, **dep, "parent_1_id": 1, "parent_2_id": 2}, relative={"person_id": 4, "age": 45, **w(40000)})
    if links: p["mother"].update(parent_1_id=4 if claimed_by == "her mother" else links[0], parent_2_id=links[1])
    return case(title, by, p, dict(first=(["father", "child"], E), second=(["relative", "mother"], E)), homes=dict(home=["father", "mother", "child"], other=["relative"]))


def brother(title, by, wages, claimed="grandmother"):
    p = dict(father={"person_id": 1, "age": 45, "own_children_in_household": 2, **w(45000)}, mother={"person_id": 2, "age": 43, "own_children_in_household": 2, **w(40536)},
             child={"person_id": 3, "age": 9, **dep, "parent_1_id": 1, "parent_2_id": 2}, brother={"person_id": 4, "age": 16, **dep, "parent_1_id": 1, "parent_2_id": 2, **w(wages)},
             grandmother={"person_id": 5, "age": 63, **w(30000)})
    g = claimed == "grandmother"
    return case(title, by, p, dict(first=(["father", "child"] + ([] if g else ["brother"]), E), second=(["mother"], E), third=(["grandmother"] + (["brother"] if g else []), E)),
                homes=dict(home=["father", "mother", "child", "brother"], other=["grandmother"]), y=2025)


def stepmother(title, by, hers, age=18, on="her mother"):
    p = dict(father={"person_id": 1, "age": 38, "own_children_in_household": 1, **w(72678)}, wife={"person_id": 2, "age": age, **w(hers)},
             child={"person_id": 3, "age": 9, **dep, "parent_1_id": 1, "parent_2_id": 5}, grandmother={"person_id": 4, "age": 43, **w(40000)}, mother={"person_id": 5, "age": 36, **w(20000)})
    if on == "her mother": p["wife"].update(**dep, parent_1_id=4, parent_2_id=901)
    u = dict(first=(["father"] + (["wife"] if on == "joint" else []), E if on == "joint" else {**E, "cohabitating_spouses": True}), second=(["grandmother"] + (["wife"] if on == "her mother" else []), E), third=(["mother", "child"], E))
    return case(title, by, p, u, couples=[("father", "wife")], homes=dict(home=["father", "wife", "child"], other=["grandmother"], third=["mother"]))


def couple(title, by, a, x, b, z, joint=False, y=2026, state="CA", flag=True, extra=None):
    e = S if flag else {k: v for k, v in S.items() if k != "cohabitating_spouses"}
    p = dict(husband={"age": a, **w(x), **(extra or {})}, wife={"age": b, **w(z)})
    return case(title, by, p, dict(both=(["husband", "wife"], E)) if joint else dict(first=(["husband"], e), second=(["wife"], e)), couples=[("husband", "wife")], y=y, state=state)


def family(title, by, x, y, kids=1, state="CA"):
    p = dict(mother={"age": 40, "own_children_in_household": kids, **w(x)}, father={"age": 41, "own_children_in_household": kids}); p.update({f"child{i}": {"age": 8 + i, **dep} for i in range(kids)})
    return case(title, by, p, dict(all=(list(p), E)), couples=[("mother", "father")], y=y, state=state)


def cases():
    r = []
    for z, by in ((4000, "yes no, child no"), (6, "child yes"), (6.01, "child no")): r.append(young_mother(f"S2 father 25 with 72,678, mother of 18 with {z:,} claimed by an aunt elsewhere, child of 1, links", by, 72678, z))
    r.append(young_mother("S2 the same with 4,000, nobody enters her parents", "child no", 72678, 4000, links=None))
    r.append(young_mother("S2 the same with 4,000, claimed by her own mother elsewhere", "child yes: (d)(2)(i) leaves her wages out", 72678, 4000, "her mother"))
    r += [brother("S1 2025, unmarried parents with 45,000 and 40,536, child of 9 claimed by the father, brother of 16 with 4,000 claimed by a grandmother elsewhere, links", "child no: 89,536 over 85,548", 4000),
          brother("S1 the same, brother with 12: exactly 85,548", "child yes", 12), brother("S1 the same, brother with 12.01", "child no", 12.01),
          brother("S1 the same with 4,000, father claims the brother too", "child yes: (d)(2)(i)", 4000, "father")]
    for z, by in ((460, "child no: 73,138 over 72,684"), (6, "child yes"), (6.01, "child no")): r.append(stepmother(f"S3 child of 9 claimed by the mother elsewhere, lives with father (72,678, separate) and stepmother of 18 with {z:,} on her own mother's return, links", by, z))
    r.append(stepmother("S3 the same with 460, stepmother of 20", "child no", 460, age=20)); r.append(stepmother("S3 the same with 460, joint return of father and stepmother", "child no", 460, on="joint"))
    r += [couple("husband 30 with 29,874, wife of 18 without income, separate returns", "yes yes", 30, 29874, 18, 0),
          couple("husband 30 with 12,874, wife of 18 with 17,000 (must file), separate returns: 29,874", "yes yes", 30, 12874, 18, 17000),
          couple("husband 30 with 12,880.01, wife of 18 with 17,000, separate returns: 29,880.01", "no yes", 30, 12880.01, 18, 17000),
          couple("husband 30 with 20,000, wife of 18 with 9,880.01, separate returns: 29,880.01", "no yes", 30, 20000, 18, 9880.01),
          couple("husband 30 with 29,874, wife of 24 with 6, living together not entered", "yes yes", 30, 29874, 24, 6, flag=False),
          couple("joint return 29,880", "yes yes", 35, 20000, 33, 9880, joint=True), couple("joint return 29,880.01", "no no", 35, 20000, 33, 9880.01, joint=True),
          couple("joint return 29,868, the earlier limit", "yes yes", 35, 20000, 33, 9868, joint=True), couple("Nevada, joint return 29,880", "no no, must not move", 35, 20000, 33, 9880, joint=True, state="NV"),
          couple("husband of 17 entered as no dependent, joint return, 57,576", "yes no", 17, 57576, 20, 0, joint=True, extra={"is_tax_unit_dependent": False}),
          family("2021, before the start: couple and two children, 36,580", "no no yes yes, must not move", 36580, 2021, 2),
          family("2022, after the start: couple and one child, 31,800", "yes yes yes", 31800, 2022), family("2022, couple and one child, 31,800.01", "no no yes", 31800.01, 2022), family("2022, couple and one child, 31,788, the earlier limit", "yes yes yes", 31788, 2022)]
    for t, x, e, by in (("mother of 17 who files and claims her baby, 57,576", 57576, {"is_tax_unit_dependent": False}, "yes yes"), ("the same, entered as the head", 57576, {"is_tax_unit_head": True}, "yes yes"), ("the same, entered as the head, 57,588.01", 57588.01, {"is_tax_unit_head": True}, "no no")):
        r.append(case(t, by, dict(mother={"age": 17, "own_children_in_household": 1, **w(x), **e}, baby={"age": 1, **dep}), dict(both=(["mother", "baby"], E))))
    return r
