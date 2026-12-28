"""The households of the description, one calculation each. Amount by law worked out by hand from the manual's table and unit rules."""
C = dict(immigration_status="LEGAL_PERMANENT_RESIDENT", years_since_us_entry=2)
V, S = dict(is_veteran=True), dict(is_military=True)
U = dict(immigration_status="UNDOCUMENTED")
HOMES = []


def home(key, text, law, people, returns=None, units=None, marital=(), places=None, vet=None, child=None, snap=False):
    """marital: couples (everyone else alone), or None when marital units are left out."""
    for n, (who, x) in enumerate(people.items()):
        x.setdefault("person_id", 101 + n)
    ids = list(people)
    HOMES.append(dict(key=key, text=text, law=law, people=people, returns=returns or [ids], units=units or [ids],
                      marital=marital, places=places or [(ids, "VA")], vet=vet, child=child, snap=snap))


def p(age, *more, **x):
    out = dict(age=age)
    for m in more:
        out.update(m)
    return {**out, **x}


away = lambda here, there, state="MD": [(here, "VA"), (there, state)]
for key, who, law in (("A1", S, 489), ("A2", {}, 0)):
    home(key, "Mother and child 9, father " + ("on active duty" if who else "a civilian") + " in Maryland, both linked", law,
         {"mother": p(38, person_id=11), "child": p(9, C, person_id=12, parent_1_id=11, parent_2_id=13), "father": p(40, who, person_id=13)},
         [["mother", "child"], ["father"]], [["mother", "child"], ["father"]], places=away(["mother", "child"], ["father"]), snap=key == "A1")
home("A3", "The same, child with temporary protected status, father a permanent resident on active duty", 489,
     {"mother": p(38, person_id=11), "child": p(9, person_id=12, parent_1_id=11, parent_2_id=13, immigration_status="TPS", years_since_us_entry=2),
      "father": p(40, S, person_id=13, immigration_status="LEGAL_PERMANENT_RESIDENT", years_since_us_entry=8)},
     [["mother", "child"], ["father"]], [["mother", "child"], ["father"]], places=away(["mother", "child"], ["father"]))
home("A4", "Married 17-year-old at her mother's home, husband on active duty in Maryland", 489,
     {"mother": p(40), "daughter": p(17, C), "husband": p(20, S)}, [["mother", "daughter"], ["husband"]], [["mother", "daughter"], ["husband"]],
     [["daughter", "husband"]], away(["mother", "daughter"], ["husband"]))
home("A5", "Child 10 from a Compact country, permanent resident in 2026", 489,
     {"mother": p(38), "child": p(10, years_since_us_entry=2, immigration_status={"2024": "COFA_RESIDENT", "2025": "COFA_RESIDENT", "2026": "LEGAL_PERMANENT_RESIDENT"})})
home("A6", "Child 10 with temporary protected status before, permanent resident in 2026", 0,
     {"mother": p(38), "child": p(10, years_since_us_entry=2, immigration_status={"2024": "TPS", "2025": "TPS", "2026": "LEGAL_PERMANENT_RESIDENT"})})
home("A7", "Permanent resident child, nobody served", 0, {"mother": p(38), "child": p(9, C)})
home("A8", "Father on active duty elsewhere in Virginia, linked", 489,
     {"mother": p(38, person_id=11), "child": p(9, C, person_id=12, parent_1_id=11, parent_2_id=13), "father": p(40, S, person_id=13)},
     [["mother", "child"], ["father"]], [["mother", "child"], ["father"]], places=away(["mother", "child"], ["father"], "VA"))
# Entered marriage beside a named mother
couple = lambda **x: {"mother": p(34, person_id=11), "veteran": p(36, V, person_id=12), "child": p(9, C, person_id=13, parent_1_id=11), **x}
home("B1", "Mother, veteran husband, child names only her, couple entered, joint return", 587, couple(), marital=[["mother", "veteran"]])
home("B2", "The same, separate returns", 587, couple(), [["mother", "child"], ["veteran"]], marital=[["mother", "veteran"]])
home("B3", "The same, marital units left out", 587, couple(), marital=None, vet="veteran", child="child")
home("B4", "The same, not married, each alone in a marital unit", 587, couple(), vet="veteran", child="child")
home("B5", "Mother, veteran brother or father, child names only her", 0, {"mother": p(34, person_id=11), "relative": p(36, V, person_id=12), "child": p(9, C, person_id=13, parent_1_id=11)})
# Claims
two = lambda age=45: {"filer": p(age, V), "child": p(8, C)}
home("C1", "Veteran mother or father claims child 8, no links", 489, two(), snap=True, vet="filer", child="child")
home("C2", "Veteran aunt, grandmother or housemate, same entries", 0, two())
three = lambda a=40, b=38, **x: {"veteran": p(a, V), "spouse": p(b, **x), "child": p(8, C)}
home("C3", "Married couple, one served, child without links", 587, three(), marital=[["veteran", "spouse"]])
home("C4", "Aunt and her veteran husband, niece without links", 0, three(45, 43), marital=[["veteran", "spouse"]])
home("C5", "Mother, her veteran husband who isn't the father, child without links", 489, three(), marital=[["veteran", "spouse"]])
home("C6", "Married couple, marital units left out", 587, three(), marital=None)
home("C7", "Veteran grandfather, daughter 30 and her child, marital units left out", 0, three(60, 30), marital=None)
home("C38", "Mother 34, her veteran brother 36 and her child, one return, marital units left out", 0, three(36, 34), marital=None)
home("C8", "The same, she is entered as mother", 0, three(60, 30, own_children_in_household=1, is_mother=True), marital=None)
home("C9", "Veteran grandfather, daughter 30 and her child, marital units entered", 0, three(60, 30))
home("C10", "The same, she is entered as mother", 0, three(60, 30, own_children_in_household=1, is_mother=True))
home("C11", "Veteran father, grown son 30 and child 8", 489, three(60, 30), vet="veteran", child="child")
home("C12", "Veteran sister 26, own undocumented child 3 linked, sister 14 without links", 0,
     {"veteran": p(26, V, person_id=11), "own": p(3, U, person_id=12, parent_1_id=11), "child": p(14, C, person_id=13)})
home("C13", "Veteran aunt, own undocumented child 6 linked, niece 10 without links", 0,
     {"veteran": p(45, V, person_id=11), "own": p(6, U, person_id=12, parent_1_id=11), "child": p(10, C, person_id=13)})
home("C14", "Veteran mother, one undocumented child linked, the other child without links", 489,
     {"veteran": p(45, V, person_id=11), "own": p(6, U, person_id=12, parent_1_id=11), "child": p(10, C, person_id=13)}, vet="veteran", child="child")
home("C15", "Veteran uncle claims his nephew, mother at home on her own return", 0,
     {"uncle": p(36, V), "child": p(8, C), "mother": p(34, own_children_in_household=1, is_mother=True)}, [["uncle", "child"], ["mother"]], [["uncle", "child", "mother"]])
home("C16", "Grandmother entered as raising a grandchild, veteran husband", 0, three(60, 58, is_grandparent_raising_grandchild=True), marital=[["veteran", "spouse"]])
home("C17", "Veteran foster parent, child in foster care", 0, {"filer": p(45, V), "child": p(8, C, is_in_foster_care=True)})
home("C18", "Veteran father, unmarried partner who isn't the mother, child without links", 489, three(), [["veteran", "child"], ["spouse"]], [["veteran", "spouse", "child"]], vet="veteran", child="child")
home("C19", "Veteran father, unmarried partner who is the mother, child without links", 587, three(), [["veteran", "child"], ["spouse"]], [["veteran", "spouse", "child"]], vet="veteran", child="child")
home("C20", "Married couple, wife entered as mother, nothing for the veteran father", 587, three(own_children_in_household=1), marital=[["veteran", "spouse"]], vet="veteran", child="child")
four = lambda: {"veteran": p(60, V), "wife": p(58), "grown": p(30), "child": p(8, C)}
home("C21", "Veteran father, wife who is the mother, grown son 30, child 8", 587, four(), marital=[["veteran", "wife"]], vet="veteran", child="child")
home("C22", "Veteran grandfather, wife, daughter 30 and her child", 0, four(), marital=[["veteran", "wife"]])
home("C23", "Mother 28, veteran husband 20 who isn't the father, child 9 without links", 489, {"veteran": p(20, V), "mother": p(28), "child": p(9, C)}, marital=[["veteran", "mother"]], vet="veteran", child="child")
home("C24", "Veteran mother, full-time school child of 18 without links", 489, {"veteran": p(45, V), "child": p(18, C, is_full_time_student=True, is_in_secondary_school=True, is_tax_unit_dependent=True)}, vet="veteran", child="child")
home("C25", "Veteran mother, two children without links, one undocumented", 489, {"veteran": p(45, V), "own": p(6, U), "child": p(10, C)})
home("C26", "Undocumented mother, veteran husband, her child without links", 366, {"veteran": p(40, V), "mother": p(38, U), "child": p(8, C)}, marital=[["veteran", "mother"]])
home("C27", "Veteran without an honorable discharge claims the child", 0, two())
home("C28", "Veteran mother and citizen child", 489, {"filer": p(45, V), "child": p(8)})
many = lambda n, **x: {"veteran": p(45, V, **x), "child": p(8, C), **{f"x{k}": p(k + 3, U) for k in range(n)}}
home("C29", "Veteran mother, child 8, four undocumented children, no links", 489, many(4))
home("C30", "Veteran aunt, the same entries", 0, many(4))
home("C31", "Veteran mother, the same with $500 a month in survivor benefits", 0, many(4, social_security_survivors=6000))
home("C32", "Civilian mother and citizen child, four undocumented children, $500 a month in survivor benefits", 0,
     {"mother": p(45, social_security_survivors=6000), "child": p(8), **{f"x{k}": p(k + 3, U) for k in range(4)}})
home("C33", "Undocumented mother with $360 a month in survivor benefits, veteran husband, her child 8 and seven undocumented children, no links", 0,
     {"veteran": p(45, V), "mother": p(44, U, social_security_survivors=4320), "child": p(8, C), **{f"x{k}": p(k + 1, U) for k in range(7)}}, marital=[["veteran", "mother"]])
home("C34", "Grandfather, daughter 30, her child, three undocumented children, marital units left out", 0, {**three(60, 30), **{f"x{k}": p(k + 3, U) for k in range(3)}}, marital=None)
home("C35", "Veteran mother on SSI, child with $300 a month in child support", 166, {"filer": p(45, V, is_disabled=True, ssi=11928), "child": p(8, C, child_support_received=3600)})
home("C36", "Veteran mother, undocumented child 17 and child 4 without links", 489, {"veteran": p(45, V), "older": p(17, U), "child": p(4, C)}, vet="veteran", child="child")
home("C37", "Veteran mother, her own mother of 65 and child 8 without links", 489, {"veteran": p(40, V), "grandmother": p(65), "child": p(8, C)}, [["veteran", "child"], ["grandmother"]], [["veteran", "grandmother", "child"]], vet="veteran", child="child")
# Counts, other homes, strangers
home("D1", "Veteran parent who reports one child, child without links", 489, {"filer": p(45, V, own_children_in_household=1), "child": p(8, C)})
home("D2", "Veteran parent who reports one child, child names only the absent parent", 489, {"filer": p(45, V, person_id=11, own_children_in_household=1), "child": p(8, C, person_id=12, parent_1_id=19)}, vet="filer", child="child")
home("D3", "Veteran aunt, the same entries", 0, {"filer": p(45, V, person_id=11, own_children_in_household=1), "child": p(8, C, person_id=12, parent_1_id=19)})
apart = lambda: {"mother": p(38, person_id=11), "child": p(9, C, person_id=12, parent_1_id=11), "veteran": p(40, V, person_id=13)}
home("D4", "Mother and child, veteran father in his own unit at home, child names only her", 489, apart(), [["mother", "child"], ["veteran"]], [["mother", "child"], ["veteran"]], vet="veteran", child="child")
home("D5", "Mother and child, veteran father in Maryland claims the child, child names only her", 489, apart(), [["mother"], ["veteran", "child"]], [["mother", "child"], ["veteran"]],
     places=away(["mother", "child"], ["veteran"]), vet="veteran", child="child")
home("D6", "Child at the grandmother's, parents married in Maryland, father on active duty, child names only the mother", 489,
     {"grandmother": p(60, person_id=11), "child": p(9, C, person_id=12, parent_1_id=13), "mother": p(38, person_id=13), "father": p(40, S, person_id=14)},
     [["grandmother", "child"], ["mother", "father"]], [["grandmother", "child"], ["mother", "father"]], [["mother", "father"]], away(["grandmother", "child"], ["mother", "father"]), vet="father", child="child")
stranger = lambda n=0: {"mother": p(38, person_id=11), "child": p(9, C, person_id=12, parent_1_id=11, parent_2_id=13), **{f"x{k}": p(k + 3, U, person_id=30 + k) for k in range(n)}, "stranger": p(40, S, person_id=13)}
here = lambda q: [w for w in q if w != "stranger"]
for key, text, n, state in (("D7", "Stranger on active duty in Maryland has the absent father's number", 0, "MD"), ("D8", "The same, four more undocumented children", 4, "MD"), ("D9", "The stranger lives in Virginia", 0, "VA")):
    q = stranger(n)
    home(key, text, 0, q, [here(q), ["stranger"]], [here(q), ["stranger"]], places=away(here(q), ["stranger"], state))
home("D10", "Veteran mother, child names her", 489, {"filer": p(45, V, person_id=11), "child": p(8, C, person_id=12, parent_1_id=11)})
home("D11", "Veteran mother, both children linked, one undocumented", 489, {"filer": p(45, V, person_id=11), "own": p(6, U, person_id=12, parent_1_id=11), "child": p(10, C, person_id=13, parent_1_id=11)})
home("D12", "Mother, veteran stepfather, child names her and an absent father, couple entered", 489, {"mother": p(34, person_id=11), "veteran": p(36, V, person_id=12), "child": p(9, C, person_id=13, parent_1_id=11, parent_2_id=19)},
     marital=[["mother", "veteran"]])
# The last round: grandparent care on two returns, the two parts that had no case, the entries that say "no parent", the issue's household
care = lambda n=0: {"grandmother": p(58, is_grandparent_raising_grandchild=True), "veteran": p(60, V), "child": p(8, C), **{f"x{k}": p(k + 3, U) for k in range(n)}}
his = lambda q: [["grandmother"], [w for w in q if w != "grandmother"]]
home("G1", "Grandmother entered as raising a grandchild, her veteran husband claims the grandchild on his own return", 0, care(), his(care()), [list(care())], [["grandmother", "veteran"]])
home("G2", "The same with three undocumented children", 0, care(3), his(care(3)), [list(care(3))], [["grandmother", "veteran"]])
home("G3", "The same as G1, one return", 0, care(), marital=[["grandmother", "veteran"]])
home("G4", "Veteran husband and grandchild at home, the grandmother with the entry lives in another home, joint return", 0, care(), [list(care())], [["veteran", "child"], ["grandmother"]], [["grandmother", "veteran"]], [(["veteran", "child"], "VA"), (["grandmother"], "VA")])
home("G5", "The same as G4 with four undocumented children", 0, care(4), [list(care(4))], his(care(4)), [["grandmother", "veteran"]], [(his(care(4))[1], "VA"), (["grandmother"], "VA")])
home("G6", "Grandparent couple without the entry, he claims the grandchild on his own return", 0, {"grandmother": p(58), "veteran": p(60, V), "child": p(8, C)}, his(care()), [list(care())], [["grandmother", "veteran"]])
home("G7", "Wife entered as a mother on her own return, veteran husband claims the child", 587, three(is_mother=True), [["spouse"], ["veteran", "child"]], [["veteran", "spouse", "child"]], [["veteran", "spouse"]], vet="veteran", child="child")
home("G8", "Veteran father and child, his wife lives in another home, joint return", 489, three(45, 43), [["veteran", "spouse", "child"]], [["veteran", "child"], ["spouse"]], [["veteran", "spouse"]], [(["veteran", "child"], "VA"), (["spouse"], "VA")])
home("G9", "Veteran aunt entered as no parent claims her niece", 0, {"filer": p(41, V, is_parent=False), "child": p(8, C, is_parent=False)})
home("G10", "Veteran mother and child, zero own children entered for both, as filled in for a blank", 489, {"filer": p(41, V, own_children_in_household=0), "child": p(8, C, own_children_in_household=0)})
home("G11", "Veteran uncle with zero own children claims his nephew, the mother has one and files her own return", 0, {"uncle": p(41, V, own_children_in_household=0), "child": p(8, C), "mother": p(30, own_children_in_household=1)}, [["uncle", "child"], ["mother"]], [["uncle", "child", "mother"]])
home("G12", "Veteran mother, daughter 17 with one own child, her baby, no links", 489, {"veteran": p(45, V), "child": p(17, C, own_children_in_household=1), "baby": p(1, C, years_since_us_entry=1)}, vet="veteran", child="child")
home("G13", "Issue 13155: mother 30 and child 8, who names the father, on active duty in North Carolina", 489, {"mother": p(30, person_id=11), "child": p(8, C, person_id=12, parent_1_id=13), "father": p(32, S, person_id=13)}, [["mother", "child"], ["father"]], [["mother", "child"], ["father"]], places=away(["mother", "child"], ["father"], "NC"))
home("G14", "The same, the father lives in another home in Virginia", 489, {"mother": p(30, person_id=11), "child": p(8, C, person_id=12, parent_1_id=13), "father": p(32, S, person_id=13)}, [["mother", "child"], ["father"]], [["mother", "child"], ["father"]], places=away(["mother", "child"], ["father"], "VA"))
said = dict(is_parent=False, own_children_in_household=0)
aunt = lambda age, n: {"filer": p(age, V, said), "child": p(8, C, said), **{f"x{k}": p(k + 3, U, said) for k in range(n)}}
for key, who, age, n in (("N1", "Veteran aunt", 45, 0), ("N2", "Veteran aunt", 45, 4), ("N3", "Veteran older sister", 26, 0), ("N4", "Veteran older sister", 26, 4)):
    home(key, f"{who} entered as no parent with zero own children, child 8, {n} undocumented children", 0, aunt(age, n))
home("N5", "Veteran aunt whose one own child, undocumented, has a link, niece 10 without links", 0,
     {"veteran": p(45, V, person_id=11, own_children_in_household=1), "own": p(6, U, person_id=12, parent_1_id=11), "child": p(10, C, person_id=13)})
home("N6", "Veteran aunt and niece, zero own children entered for both and nothing else", 0, {"filer": p(45, V, own_children_in_household=0), "child": p(8, C, own_children_in_household=0)})
home("N7", "Veteran husband and grandchild, the grandmother with the entry lives in another home and files her own return", 0, care(), his(care()), [["veteran", "child"], ["grandmother"]], [["grandmother", "veteran"]], [(["veteran", "child"], "VA"), (["grandmother"], "VA")])
home("N8", "Veteran father and his child, his wife raises her grandchild in another home, joint return", 489,
     {"grandmother": p(58, is_grandparent_raising_grandchild=True), "veteran": p(60, V), "child": p(8, C), "hers": p(7)}, [["grandmother", "veteran", "child", "hers"]], [["veteran", "child"], ["grandmother", "hers"]],
     [["grandmother", "veteran"]], [(["veteran", "child"], "VA"), (["grandmother", "hers"], "MD")], vet="veteran", child="child")
home("N9", "Undocumented mother, child 8 with $400 a month in survivor benefits, who names the father on active duty in Maryland", 0,
     {"mother": p(38, U, person_id=11), "child": p(8, C, person_id=12, parent_1_id=11, parent_2_id=13, social_security_survivors=4800), "father": p(40, S, person_id=13)},
     [["mother", "child"], ["father"]], [["mother", "child"], ["father"]], places=away(["mother", "child"], ["father"]))
home("N10", "Mother, veteran stepfather, child 8 with $500 a month in survivor benefits, who names her, couple entered", 0,
     {"mother": p(34, person_id=11), "veteran": p(36, V, person_id=12), "child": p(8, C, person_id=13, parent_1_id=11, social_security_survivors=6000)}, marital=[["mother", "veteran"]])
home("N11", "Veteran mother, child 8 with $500 a month in survivor benefits, four undocumented children, no links", 0,
     {"veteran": p(45, V), "child": p(8, C, social_security_survivors=6000), **{f"x{k}": p(k + 3, U) for k in range(4)}})
home("N12", "Civilian mother, citizen child 8 with $500 a month in survivor benefits, four undocumented children", 0,
     {"mother": p(45), "child": p(8, social_security_survivors=6000), **{f"x{k}": p(k + 3, U) for k in range(4)}})
home("G15", "Married couple, wife with one own child, the only child at home, veteran husband without an entry, he is a stepfather", 489, three(own_children_in_household=1), marital=[["veteran", "spouse"]])

ZERO, ONE = dict(own_children_in_household=0), dict(own_children_in_household=1)
home("Z1", "Veteran aunt with zero own children claims her niece", 0, {"filer": p(45, V, ZERO), "child": p(8, C)}, snap=True)
home("Z2", "The same with four undocumented children", 0, many(4, own_children_in_household=0))
home("Z3", "Veteran aunt, nothing entered", 0, two())
home("Z4", "Veteran mother with one own child claims the child", 489, {"filer": p(45, V, ONE), "child": p(8, C)})
pair = lambda **link: {"mother": p(38, ONE, person_id=11), "veteran": p(40, V, ZERO, person_id=12), "child": p(8, C, person_id=13, **link)}
home("Z5", "Mother with one own child, veteran stepfather with zero, child names her, couple entered", 489, pair(parent_1_id=11), marital=[["mother", "veteran"]])
home("Z6", "The same, child without links", 489, pair(), marital=[["mother", "veteran"]])
home("Z7", "The same as Z5, not married: he is her brother", 0, pair(parent_1_id=11))
home("Z8", "Married aunt and veteran uncle with zero own children, niece", 0, {"veteran": p(45, V, ZERO), "spouse": p(43), "child": p(8, C)}, marital=[["veteran", "spouse"]])
home("Z9", "Veteran father, stepmother with zero own children, child without links", 489, {"veteran": p(45, V), "spouse": p(43, ZERO), "child": p(8, C)}, marital=[["veteran", "spouse"]])
home("Z10", "Veteran stepfather with zero own children, mother without an entry, child without links, couple entered", 489, {"veteran": p(40, V, ZERO), "spouse": p(38), "child": p(8, C)}, marital=[["veteran", "spouse"]])
for key, who, law in (("Z11", "Veteran mother", 489), ("Z12", "Veteran aunt with zero own children", 0)):
    home(key, who + " and child 8, rent of $18,000 and housing assistance", law, {"filer": p(41, V, ZERO if law == 0 else {}), "child": p(8, C)}, snap=True); HOMES[-1]["rent"] = True
