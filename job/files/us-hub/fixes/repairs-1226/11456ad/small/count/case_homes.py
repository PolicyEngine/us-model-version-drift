"""The families whose amounts the description of 13251 states, each with its entries. Three groups, because an entry for one person is an entry for everybody in the run."""
E = dict(ssi="entered", style="full", ids="none", away=False, step=False, own="nobody", raising=False, support="parent", hours="total", school="default"); CASES = []


def add(name, people, returns=None, group="cases", wed=(), enrolled=None):
    """people: {id: (age, entries by year)}."""
    P = []
    for i, (age, row) in people.items():
        row = dict(row); ssi = row.pop("ssi", 0); q = dict(id=i, age=age, ssi=bool(ssi), row=row)
        for w in wed:
            if i in w: q["spouse"] = next(x for x in w if x != i)
        P.append(q)
    CASES.append(dict(n=name, group=group, kind="case", entered=E, good_cause=True, people=P, returns=returns or [[[next(iter(people))], list(people)[1:]]]))


O, W, P, H, A, G = "own_children_in_household", "employment_income_before_lsr", "self_employment_income_before_lsr", "weekly_hours_worked_before_lsr", "alimony_expense", "child_support_received"
S = {"is_in_secondary_school": True}; got = {G: 3600.0}; apart = [[["a"], []], [["m"], ["c", "d"]]]
young = lambda m, c: dict(a=(21, {"person_id": 1, O: 1}), m=(18, {"person_id": 2, "parent_1_id": 99, O: 2, "ssi": 1, **S, **m}), c=(2, {"person_id": 3, "parent_1_id": 2, **c}), d=(0, {"person_id": 4, "parent_1_id": 2, "parent_2_id": 1}))
add("father, mother of 18, two children; support on the mother", young(got, {}), apart); add("the same, support on the child of 2", young({}, got), apart)
three = lambda a={}, m={}, b={}, on="m": dict(a=(40, dict(a)), m=(18, {**S, "ssi": 1, **m, **(got if on == "m" else {})}), b=(0, {**b, **(got if on == "b" else {})}))
add("three generations, nothing entered, support on the daughter", three()); add("three generations, own children 1 for the daughter", three(m={O: 1})); add("three generations, the baby's id names the daughter", three({"person_id": 1}, {"person_id": 2}, {"person_id": 3, "parent_1_id": 2}))
add("three generations, support on the baby", three(on="b")); add("the grandmother's baby by ids for both", three({"person_id": 1}, {"person_id": 2, "parent_1_id": 1}, {"person_id": 3, "parent_1_id": 1})); add("the grandmother's baby by her count of two", three({O: 2}))
add("the grandmother's baby by the baby's id alone", three({"person_id": 1}, {"person_id": 2}, {"person_id": 3, "parent_1_id": 1})); add("three generations, $600 of support", {**three(), "m": (18, {**S, "ssi": 1, G: 7200.0})})
pay = lambda w, p, h, a, **k: dict(a=(39, {O: 1, W: w, P: p, H: h, A: a, **k}), c=(8, {}))
for name, w, p, h, a in (("48,000.24 + 3,000 at 40 h", 48000.24, 3000.0, 40, 43344.23), ("48,000.23 + 3,000 at 40 h", 48000.23, 3000.0, 40, 43344.23), ("48,000.24 + 3,000 at 15 h", 48000.24, 3000.0, 15, 43344.23), ("48,000.23 + 3,000 at 15 h", 48000.23, 3000.0, 15, 43344.23),
                         ("65,536.16 at 40 h", 65536.16, 0.0, 40, 57880.15), ("65,536.15 at 40 h", 65536.15, 0.0, 40, 57880.15), ("48,000 + 3,000 at 40 h, 43,344", 48000.0, 3000.0, 40, 43344.0), ("48,000 at 40 h, 40,344", 48000.0, 0.0, 40, 40344.0)): add(name, pay(w, p, h, a))
add("eight people, 72,000 + 3,000 at 40 h, 60,000", dict(a=(39, {O: 7, W: 72000.0, P: 3000.0, H: 40, A: 60000.0}), **{f"c{i}": (i + 1, {}) for i in range(7)}))
preg = {"is_pregnant": True}
add("pregnant, alone", dict(a=(30, preg))); add("pregnant, with a partner", dict(a=(30, preg), b=(32, {})), [[["a"], []], [["b"], []]])
add("pregnant, husband on SSI with $180", dict(a=(30, preg), b=(33, {"ssi": 1, "social_security": 2160.0})), [[["a", "b"], []]], wed=[("a", "b")])
six = {**S, W: 6000.0, H: 6}
add("pupil of 17, no entry on full-time school", dict(a=(39, {}), k=(17, six)))
add("pupil of 18, no entry on full-time school", dict(a=(39, {}), k=(18, six)))
for name, v in (("false", False), ("true", True)): add(f"pupil of 17, is_full_time_student {name}", dict(a=(39, {"is_full_time_student": False}), k=(17, {**six, "is_full_time_student": v})), group="cases, full-time entered")
paid = {"child_support_expense": 1200.0}
for name, row, kid in (("$600 of wages, $100 of support, no hours", {W: 7200.0}, (8, {})), ("the same at 7 hours", {W: 7200.0, H: 7}, (8, {})), ("$400 of profit, $100 of support, no hours", {P: 4800.0}, (8, {})), ("the same, own children 1", {P: 4800.0, O: 1}, (8, {})), ("$300 pension, $100 of support, pupil with pay", {"pension_income": 3600.0}, (17, {**S, W: 3600.0}))): add(name, dict(a=(38, {**row, **paid}), c=kid))
# ONE RETURN and SCHOOL OF ONE CHILD (named in the description). None = nothing entered. A group of its own for each, because an entry for one person is an entry for everybody in the run.
def alone_run(name, people, style="full", wed=()):
    add(name, people, group="cases, " + name, wed=wed); CASES[-1]["entered"] = dict(E, style=style)
blank = {"is_in_k12_school": None, "is_in_secondary_school": None, H: None}
pays = {"pension_income": 3600.0, "child_support_expense": 1608.0, **blank}
alone_run("mother, sister, child on one return, nothing else", dict(a=(33, pays), s=(30, blank), c=(6, blank)), "bare"); alone_run("the same, the sister is a dependent", dict(a=(33, pays), s=(30, blank), c=(6, blank)), "roles")
alone_run("the same entries, a married couple", dict(a=(33, pays), s=(30, blank), c=(6, blank)), "full", [("a", "s")])
mate = {**blank, W: 7200.0, H: 30.0, "child_support_expense": 3000.0}
alone_run("mother, partner with pay and support, child on one return", dict(a=(33, blank), s=(35, mate), c=(6, blank)), "bare"); alone_run("the same, the partner is a dependent", dict(a=(33, blank), s=(35, mate), c=(6, blank)), "roles")
left = {**blank, "is_in_k12_school": False}; job = {**blank, W: 4800.0, H: 10.0}; onssi = {**blank, "ssi": 1, "social_security": 2400.0, O: 2}; own_work = {**blank, P: 4800.0, H: 30.0, O: 2}; small = {**blank, W: 2400.0, H: 5.0}
alone_run("parent on SSI, 17 left school, pupil of 16 with pay", dict(a=(45, onssi), b=(17, left), c=(16, job))); alone_run("the same, the pupil in secondary school", dict(a=(45, onssi), b=(17, left), c=(16, {**job, "is_in_secondary_school": True})))
alone_run("the same, both left school and entered so", dict(a=(45, onssi), b=(17, left), c=(16, {**job, "is_in_k12_school": False})))
alone_run("self-employed parent, 17 left school, pupil of 15 with pay", dict(a=(40, own_work), b=(17, left), c=(15, small))); alone_run("the same with the school of the pupil", dict(a=(40, own_work), b=(17, left), c=(15, {**small, "is_in_secondary_school": True})))
# DECISIONS OF 26 DECEMBER, 20:42 UTC: larger amounts for a sister or partner on one return, the school entries and the stepparent.
CASES.clear(); ssikid = {**blank, "ssi": 1}
def two(name, a, s, kids, own=33, other=30):
    P = lambda: dict(a=(own, {**blank, **a}), s=(other, {**blank, **s}), **kids); alone_run(name + ", one return, nothing else", P(), "bare"); alone_run(name + ", a married couple", P(), "full", [("a", "s")]); alone_run(name + ", the other adult is a dependent", P(), "roles")
six = {f"c{i}": (i + 1, blank) for i in range(6)}; PEN, SUP = "pension_income", "child_support_expense"
two("sister, $300 pension, $134 of support", {PEN: 3600.0, SUP: 1608.0}, {}, dict(c=(6, blank)))
two("sister, child on SSI, $300 pension, $211 of support", {PEN: 3600.0, SUP: 2532.0}, {}, dict(c=(6, ssikid)))
two("sister pays $559, $559 pension", {PEN: 6708.0}, {SUP: 6708.0}, dict(c=(6, blank)))
two("partner with $600 pays $250", {}, {W: 7200.0, H: 30.0, SUP: 3000.0}, dict(c=(6, blank)), other=35)
two("partner with $1,500 pays $1,200, $430 pension", {PEN: 5160.0}, {W: 18000.0, H: 40.0, SUP: 14400.0}, dict(c=(6, blank)), other=35)
two("partner with $2,000 pays $1,900, $894 pension, six children", {PEN: 10728.0}, {W: 24000.0, H: 40.0, SUP: 22800.0}, six, other=35)
alone_run("parent on SSI, 17 left school, pupil of 16 with pay", dict(a=(45, onssi), b=(17, left), c=(16, job))); alone_run("the same, the pupil in secondary school", dict(a=(45, onssi), b=(17, left), c=(16, {**job, "is_in_secondary_school": True})))
alone_run("the same, both left school and entered so", dict(a=(45, onssi), b=(17, left), c=(16, {**job, "is_in_k12_school": False})))
alone_run("self-employed parent, 17 left school, pupil of 15 with pay", dict(a=(40, own_work), b=(17, left), c=(15, small))); alone_run("the same with the school of the pupil", dict(a=(40, own_work), b=(17, left), c=(15, {**small, "is_in_secondary_school": True})))
alone_run("parent on SSI, a child of 5 not in school, pupil of 16 with pay", dict(a=(45, onssi), b=(5, left), c=(16, job))); alone_run("parent on SSI, 17 left school with pay, sister of 8", dict(a=(45, onssi), b=(17, {**job, "is_in_k12_school": False}), c=(8, blank)))
step = {"ssi": 1, "social_security": 3600.0}
for name, i in (("the child's id names the adult", 1), ("the id names somebody else", 99)): alone_run("adult on SSI alone with a child of 8, " + name, dict(a=(45, {**step, "person_id": 1}), c=(8, {"person_id": 2, "parent_1_id": i})))
if __name__ == "__main__": print(len(CASES)); [print(c["n"]) for c in CASES]
