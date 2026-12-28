"""Florida cash aid (TCA) for named made-up homes, one simulation for each home. Prints April 2026 and the year 2026."""
import json, sys

MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]
RENT = 9_600  # $800 a month
year = lambda v: {"2026": v}
every = lambda v: {m: v for m in MONTHS}


def P(age, ssi=0, hs=0, noft=0, w=0, cs=0, sb=0, dis=0, mark=0, preg=0, un=0, id=0, p1=0, p2=0, born=None, day=0, g=None, u=None, rent=0):
    d = {"age": year(age)}
    if ssi: d["ssi"] = every(400)
    if hs: d["is_in_secondary_school"] = year(True); d["is_full_time_student"] = year(True)
    if noft: d["is_full_time_student"] = year(False)
    if w: d["employment_income_before_lsr"] = year(w * 12)
    if cs: d["child_support_received"] = year(cs * 12)
    if sb: d["survivor_benefits"] = year(sb * 12)
    if dis: d["social_security_disability"] = year(dis * 12)
    if mark: d["own_children_in_household"] = year(mark)
    if preg: d["is_pregnant"] = year(True); d["current_pregnancy_month"] = every(9)
    if un: d["immigration_status"] = year("UNDOCUMENTED")
    if id: d["person_id"] = year(id)
    if p1: d["parent_1_id"] = year(p1)
    if p2: d["parent_2_id"] = year(p2)
    if born is not None: d["monthly_age"] = {m: age + (i + 1 >= born) for i, m in enumerate(MONTHS)}
    if day: d["social_security_birth_day"] = year(day)
    if g is not None: d["fl_tca_is_in_filing_unit"] = every(bool(g))
    if u is not None: d["fl_tca_monthly_unearned_income"] = every(u)
    if rent: d["pre_subsidy_rent"] = year(RENT)
    return d


HOMES = []


def H(key, *people, tax=None, spm=None, wed=None, rent=0):
    """tax, spm: lists of index lists. wed: index pairs who are married (everybody else alone); None leaves the marital units out."""
    n = len(people)
    if rent is not None:
        people[rent]["pre_subsidy_rent"] = year(RENT)
    name = [f"p{i}" for i in range(n)]
    group = lambda lists: {f"g{i}": {"members": [name[j] for j in l]} for i, l in enumerate(lists)}
    s = {"people": dict(zip(name, people)), "tax_units": group(tax or [range(n)]), "spm_units": group(spm or [range(n)]),
         "households": {"h": {"members": name, "state_code": year("FL")}}}
    if wed is not None:
        s["marital_units"] = group(wed + [[i] for i in range(n) if not any(i in w for w in wed)])
    HOMES.append((key, s))


# Second set: entries that settle a home, controls and what stays as on main
H("r1 parent on SSI, child 8, savings 2500", P(35, ssi=1), P(8)); HOMES[-1][1]["spm_units"]["g0"]["spm_unit_cash_assets"] = year(2_500)
H("r2 parent, child 8, grown child 20 w1000 shown by is_child_of_tax_head", P(42), P(8), P(20, w=1000)); HOMES[-1][1]["people"]["p2"]["is_child_of_tax_head"] = year(True)
H("r3 parent, child 8 without an id, grown child 20 w1000 with ids", P(42, id=1), P(8, id=2), P(20, w=1000, id=3, p1=1))
H("r4 mother 38 in the ninth month, partner 45, child turns 18 on April 17, ids for both parents", P(38, preg=1, id=1), P(45, id=2), P(17, born=4, day=17, id=3, p1=1, p2=2), tax=[[0, 2], [1]], wed=[])
H("r4b group entry, partner not a parent", P(38, preg=1, g=1), P(45, g=0), P(17, born=4, day=17, g=1), tax=[[0, 2], [1]], wed=[])
H("r5 grandmother 47, daughter 21 on SSI, child 2 cs100, ids", P(47, id=1), P(21, ssi=1, id=2, p1=1), P(2, cs=100, id=3, p1=2))
H("r6 parent 17 out of school, child on SSI cs300, false for both", P(17, noft=1, g=0), P(1, ssi=1, cs=300, g=0))
H("r7 mother 40, married 17, spouse on SSI w400, false for all", P(40, g=0), P(17, noft=1, g=0), P(25, ssi=1, w=400, g=0), tax=[[0], [1, 2]], wed=[[1, 2]])
H("r8 adult 23, student parent 18 marked, child on SSI cs61, sister, group entry", P(23, g=0), P(18, hs=1, mark=1, g=1), P(3, ssi=1, cs=61, g=0), wed=[])
H("r9 grandmother 60, child 5, no parent in the home", P(60), P(5))
H("r9w grandmother 60 w300, child 5", P(60, w=300), P(5))
H("r9e child 5 with the grandmother outside the group", P(60, g=0), P(5, g=1))
H("r10 parent w300, child on SSI", P(35, w=300), P(8, ssi=1))
H("r10b parent w300, child 8", P(35, w=300), P(8))
H("r11 grandmother 40 on SSI, mother 17 in school, baby, one SPM unit, ids", P(40, ssi=1, id=1), P(17, hs=1, id=2, p1=1), P(1, id=3, p1=2))
H("r12 parent and child 5 on SSI | child 8, rent with the child of 8", P(36), P(5, ssi=1), P(8), spm=[[0, 1], [2]], rent=2)
H("r13 parent on SSI and child 5 on SSI | child 8, no SSI on anybody", P(36), P(5), P(8), spm=[[0, 1], [2]], rent=2)
H("r14 sister 31, student parent 18 marked, child 3", P(31), P(18, hs=1, mark=1), P(3), wed=[])
H("r15 parents 34 and 32, one on SSI w500, child 8, unmarked, one return", P(34), P(32, ssi=1, w=500), P(8))
H("r15g group entry", P(34, g=1), P(32, ssi=1, w=500, g=0), P(8, g=1))
H("r16 k12 with parent ids", P(45, id=1), P(18, hs=1, id=2, p1=1), P(18, hs=1, id=3, p1=1), tax=[[0], [1, 2]])
H("r17 two students of 18 on one return, parent on another, child 8 with the parent", P(45), P(18, hs=1), P(18, hs=1), P(8), tax=[[0, 3], [1, 2]])
H("r18 parent on SSI w500, child of 8, the same with the website's defaults", *[dict(p, child_support_received=year(0), survivor_benefits=year(0), social_security_disability=year(0), own_children_in_household=year(0), parent_1_id=year(0), parent_2_id=year(0), social_security_birth_day=year(0), receives_ssi=year(False), is_pregnant=year(False), current_pregnancy_month=year(0), is_in_secondary_school=year(False)) for p in (P(35, ssi=1, w=500), P(8))])
H("r19 parent 40, child 8, student 19, the same defaults", *[dict(child_support_received=year(0), survivor_benefits=year(0), social_security_disability=year(0), own_children_in_household=year(0), parent_1_id=year(0), parent_2_id=year(0), social_security_birth_day=year(0), receives_ssi=year(False), is_pregnant=year(False), current_pregnancy_month=year(0), is_in_secondary_school=year(False), **{k: v for k, v in p.items() if k != "is_in_secondary_school"}, **({"is_in_secondary_school": year(True)} if 0 else {})) for p in (P(40), P(8))], P(19, hs=1))
H("r20 grandmother 45 on SSI w250, mother 17, baby on SSI no income, ids", P(45, ssi=1, w=250, id=1), P(17, hs=1, id=2, p1=1), P(1, ssi=1, id=3, p1=2))
H("r21 mother 17 in school on SSI, grandmother 40, baby, ids", P(40, id=1), P(17, hs=1, ssi=1, id=2, p1=1), P(1, id=3, p1=2))
H("r22 parent sb200 for a grown child 20 with ids, child 8", P(42, sb=200, id=1), P(8, id=2, p1=1), P(20, id=3, p1=1))
H("r23 student 18 marked w360 cs190, child 3 on SSI, child 1, other parent marked, ids for all", P(24, id=1), P(18, hs=1, w=360, cs=190, id=2), P(3, ssi=1, id=3, p1=1, p2=2), P(1, id=4, p1=1, p2=2), wed=[])
H("r24 the same, cs190 on the child on SSI", P(24, id=1), P(18, hs=1, w=360, id=2), P(3, ssi=1, cs=190, id=3, p1=1, p2=2), P(1, id=4, p1=1, p2=2), wed=[])
H("r25 the same as k7b, cs190 for the child of 1", P(24, mark=2), P(18, hs=1, w=360, mark=2), P(3, ssi=1), P(1, cs=190), wed=[])
H("r26 undocumented parent w300, citizen child 8", P(32, un=1, w=300), P(8))
H("r27 grandmother 50, mother 25 cs100 for the child, child 2, ids", P(50, id=1), P(25, id=2, p1=1, cs=100), P(2, id=3, p1=2))
H("r28 parent on SSI with 200 of disability benefits, two children", P(35, ssi=1, dis=200), P(8), P(5))
H("r29 parent 40, child 8, student 19 cs300, no ids", P(40), P(8), P(19, hs=1, cs=300))
H("r31 parent 36, child 8, student 19, one return", P(36), P(8), P(19, hs=1))
H("r32 parent 40, child 6, student 19, one return", P(40), P(6), P(19, hs=1))
H("r33 student 19 files alone with a brother of 8 on another return, w420, no adult", P(19, hs=1, w=420), P(8), tax=[[0], [1]])
H("r30 k4 where the support is the sister's own", P(42, id=1, g=1, u=0), P(8, id=2, p1=1, g=1, u=0), P(20, ssi=1, cs=200, id=3, p1=1, g=0, u=0))

assert len({k for k, _ in HOMES}) == len(HOMES)
if __name__ == "__main__":
    from policyengine_us import Simulation

    rows = {}
    for key, situation in HOMES:
        try:
            sim = Simulation(situation=situation)
            april = [round(float(v), 2) for v in sim.calculate("fl_tca", "2026-04")]
            size = [int(v) for v in sim.calculate("fl_tca_assistance_group_size", "2026-04")]
            total = sum(round(float(v), 2) for m in MONTHS for v in sim.calculate("fl_tca", m))
            rows[key] = [april, size, round(total, 2)]
        except Exception as error:
            rows[key] = [f"{type(error).__name__}: {error}"[:300]]
    json.dump(rows, open(sys.argv[1], "w"))
    print(len(rows), "homes", flush=True)
