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


# Birthdays
H("a1 parent, child turns 18 on April 15", P(40), P(17, born=4, day=15))
H("a2 born on April 1", P(40), P(17, born=4, day=1))
H("a3 parent, student turns 19 on April 15", P(40), P(18, hs=1, born=4, day=15))
H("a4 parent on SSI, child turns 18 on April 15", P(40, ssi=1), P(17, born=4, day=15))
H("a5 parent on SSI, child turns 18 on April 15, ids", P(40, ssi=1, id=1), P(17, born=4, day=15, id=2, p1=1))
# Wages of students
H("b1 pregnant student 19 alone, w420", P(19, hs=1, preg=1, w=420))
H("b2 same, no wages", P(19, hs=1, preg=1))
H("b3 pregnant married student 18, husband 24, w420", P(24), P(18, hs=1, preg=1, w=420), wed=[[0, 1]])
H("b4 same, no wages", P(24), P(18, hs=1, preg=1), wed=[[0, 1]])
H("b5 pregnant wife 22, husband student 19 w420", P(22, preg=1), P(19, hs=1, w=420), wed=[[0, 1]])
H("b6 married student 18, husband 24", P(24), P(18, hs=1), wed=[[0, 1]])
H("b7 married 24 and student 19 w500, child 3", P(24), P(19, hs=1, w=500), P(3), wed=[[0, 1]])
H("b8 unmarried 26 and student 18 w510, child 2, marked", P(26, mark=1), P(18, hs=1, w=510, mark=1), P(2), wed=[])
H("b8u same, nobody marked", P(26), P(18, hs=1, w=510), P(2), wed=[])
H("b9 parent 44, child 9, pregnant student 19 w500, ids", P(44, id=1), P(9, id=2, p1=1), P(19, hs=1, preg=1, w=500, id=3, p1=1))
H("b10 pregnant student 18 w420, unmarried partner 24", P(24), P(18, hs=1, preg=1, w=420), tax=[[0], [1]], wed=[])
H("b11 same, no wages", P(24), P(18, hs=1, preg=1), tax=[[0], [1]], wed=[])
# A student of 19
H("c1 parent 40, child 8, student 19, one return", P(40), P(8), P(19, hs=1))
H("c1w same, student w1000", P(40), P(8), P(19, hs=1, w=1000))
H("c1i same with ids, no wages", P(40, id=1), P(8, id=2, p1=1), P(19, hs=1, id=3, p1=1))
H("c2 ids, cs300 of the student's own", P(40, id=1), P(8, id=2, p1=1), P(19, hs=1, id=3, p1=1, cs=300))
H("c3 parent 40, child 2, brother 19", P(40), P(2), P(19, hs=1))
H("c4 parent 40, child 8, student 19 files alone", P(40), P(8), P(19, hs=1), tax=[[0, 1], [2]])
H("c4i same with an id for the student", P(40, id=1), P(8, id=2), P(19, hs=1, id=3, p1=1), tax=[[0, 1], [2]])
H("c5 parent sb200, child 8, student 19", P(40, sb=200), P(8), P(19, hs=1))
H("c5s benefit on the student", P(40), P(8), P(19, hs=1, sb=200))
H("c5i parent sb200, child 8, student 19, ids", P(40, sb=200, id=1), P(8, id=2, p1=1), P(19, hs=1, id=3, p1=1))
H("c6 parent, child 8, student 19 sb300", P(40), P(8), P(19, hs=1, sb=300))
# SSI
H("d1 parent on SSI, child 8", P(35, ssi=1), P(8))
H("d2 parent on SSI w500, child 8", P(35, ssi=1, w=500), P(8))
H("d3 parent on SSI with 200 of disability benefits, child 8", P(35, ssi=1, dis=200), P(8))
H("d4 parent on SSI collects cs100, child 8", P(35, ssi=1, cs=100), P(8))
H("d5 undocumented parent, only child on SSI", P(32, un=1), P(8, ssi=1))
H("d6 parent collects cs100, only child on SSI", P(35, cs=100), P(8, ssi=1))
H("d6c cs100 on the child on SSI", P(35), P(8, ssi=1, cs=100))
H("d7 parent, child 8 cs100, child 15 on SSI cs100", P(40), P(8, cs=100), P(15, ssi=1, cs=100))
H("d8 cs200 on the parent for both", P(40, cs=200), P(8), P(15, ssi=1))
H("d9 parent 40, child 8, daughter 20 on SSI cs300, ids", P(40, id=1), P(8, id=2, p1=1), P(20, ssi=1, cs=300, id=3, p1=1))
H("d10 same without ids", P(40), P(8), P(20, ssi=1, cs=300))
H("d11 parents 34 and 32, one on SSI with dis300, child 8, marked", P(34, mark=1), P(32, ssi=1, dis=300, mark=1), P(8))
H("d11u same, nobody marked, one return", P(34), P(32, ssi=1, dis=300), P(8))
H("d11i same, ids", P(34, id=1), P(32, ssi=1, dis=300, id=2), P(8, id=3, p1=1, p2=2))
H("d12 parents 34 and 32, one on SSI w500, child 8, ids", P(34, id=1), P(32, ssi=1, w=500, id=2), P(8, id=3, p1=1, p2=2))
H("d13 parent on SSI w500, child 8 sb62", P(40, ssi=1, w=500), P(8, sb=62))
H("d14 parent and child both on SSI", P(35, ssi=1), P(8, ssi=1))
H("d15 parent, child on SSI, no income", P(35), P(8, ssi=1))
H("d16 pregnant wife 24, husband on SSI w500", P(24, preg=1), P(26, ssi=1, w=500), wed=[[0, 1]])
# Relatives
H("e1 grandmother 50, mother 25, child 2, ids", P(50, id=1), P(25, id=2, p1=1), P(2, id=3, p1=2))
H("e2 grandmother w1000", P(50, id=1, w=1000), P(25, id=2, p1=1), P(2, id=3, p1=2))
H("e3 mother on SSI", P(50, id=1), P(25, id=2, p1=1, ssi=1), P(2, id=3, p1=2))
H("e4 mother on SSI, cs100 on her", P(50, id=1), P(25, id=2, p1=1, ssi=1, cs=100), P(2, id=3, p1=2))
H("e5 mother on SSI, cs100 on the child", P(50, id=1), P(25, id=2, p1=1, ssi=1), P(2, id=3, p1=2, cs=100))
H("e6 grandmother 40, mother 17 in school, baby, ids", P(40, id=1), P(17, hs=1, id=2, p1=1), P(1, id=3, p1=2))
H("e7 same, grandmother w1000", P(40, id=1, w=1000), P(17, hs=1, id=2, p1=1), P(1, id=3, p1=2))
H("e8 mother 18 not in school, grandmother w1000", P(40, id=1, w=1000), P(18, noft=1, id=2, p1=1), P(1, id=3, p1=2))
H("e9 parent 40, child 8, son 20 w1000, ids", P(40, id=1), P(8, id=2, p1=1), P(20, id=3, p1=1, w=1000))
H("e10 parent 40, child 8, son 20, ids", P(40, id=1), P(8, id=2, p1=1), P(20, id=3, p1=1))
H("e11 grandmother 45 with child 8, daughter 25, baby, ids", P(45, id=1), P(8, id=2, p1=1), P(25, id=3, p1=1), P(1, id=4, p1=3))
H("e12 e1 without ids", P(50), P(25), P(2))
H("e13 e3 without ids", P(50), P(25, ssi=1), P(2))
H("e14 e2 without ids", P(50, w=1000), P(25), P(2))
# Living alone
H("f1 child of 16 alone", P(16))
H("f2 student of 18 alone", P(18, hs=1))
H("f3 two students of 18 on one return, nobody else", P(18, hs=1), P(18, hs=1))
# Entries that fit two families
H("t1 parent on SSI, child 8, student 19, cs100 on the parent", P(40, ssi=1, cs=100), P(8), P(19, hs=1))
H("t1a support on the child", P(40, ssi=1), P(8, cs=100), P(19, hs=1))
H("t1b half on each, ids", P(40, ssi=1, id=1), P(8, cs=50, id=2, p1=1), P(19, hs=1, cs=50, id=3, p1=1))
H("t2 parent, child 8, student 19, cs200 on the parent", P(40, cs=200), P(8), P(19, hs=1))
H("t2a on the child", P(40), P(8, cs=200), P(19, hs=1))
H("t2b on the student, ids", P(40, id=1), P(8, id=2, p1=1), P(19, hs=1, cs=200, id=3, p1=1))
H("t3 parent 45, child 8, daughter 20 on SSI cs80, no ids", P(45), P(8), P(20, ssi=1, cs=80))
H("t3a ids", P(45, id=1), P(8, id=2, p1=1), P(20, ssi=1, cs=80, id=3, p1=1))
H("t4 parent 40, girl 17 on SSI cs200, child 1", P(40), P(17, ssi=1, cs=200), P(1))
H("t4a on the baby", P(40), P(17, ssi=1), P(1, cs=200))
H("t4b sisters, ids", P(40, id=1), P(17, ssi=1, cs=200, id=2, p1=1), P(1, id=3, p1=1))
H("t5 parent 44, child 9, grown child 21, ids, cs200 on the grown child", P(44, id=1), P(9, id=2, p1=1), P(21, id=3, p1=1, cs=200))
H("t5b own, both entries", P(44, id=1, g=1, u=0), P(9, id=2, p1=1, g=1, u=0), P(21, id=3, p1=1, cs=200, g=0, u=0))
H("t6 grandmother 47, daughter 21 on SSI cs100, child 2, ids", P(47, id=1), P(21, ssi=1, cs=100, id=2, p1=1), P(2, id=3, p1=2))
H("t6b own, both entries", P(47, id=1, g=0, u=0), P(21, ssi=1, cs=100, id=2, p1=1, g=0, u=0), P(2, id=3, p1=2, g=1, u=0))
H("t8 parent 40, child 8, grown 19 not in school, ids, cs124 on the parent", P(40, id=1, cs=124), P(8, id=2, p1=1), P(19, noft=1, id=3, p1=1))
H("t8a on the child", P(40, id=1), P(8, id=2, p1=1, cs=124), P(19, noft=1, id=3, p1=1))
H("t8b on both", P(40, id=1), P(8, id=2, p1=1, cs=62), P(19, noft=1, id=3, p1=1, cs=62))
H("t8c on the grown child, both entries", P(40, id=1, g=1, u=0), P(8, id=2, p1=1, g=1, u=0), P(19, noft=1, id=3, p1=1, cs=124, g=0, u=0))
H("t9 parent 34 on SSI sb100, child 8", P(34, ssi=1, sb=100), P(8))
H("t9a on the child", P(34, ssi=1), P(8, sb=100))
H("t9b own, group entry", P(34, ssi=1, sb=100, g=0), P(8, g=1))
H("t10 parents 34 and 30, child 8, one on SSI sb100", P(34), P(30, ssi=1, sb=100), P(8))
H("t10a on the child", P(34), P(30, ssi=1), P(8, sb=100))
H("t10b own, group entry", P(34, g=1), P(30, ssi=1, sb=100, g=0), P(8, g=1))
H("t11 parent 35 sb240, child 14 on SSI, child 13", P(35, sb=240), P(14, ssi=1), P(13))
H("t11b for the child on SSI", P(35), P(14, ssi=1, sb=240), P(13))
H("t12 adults 37 and 29 sb200, child 6 on SSI", P(37), P(29, sb=200), P(6, ssi=1))
H("t12b group entry, one parent", P(37, g=1), P(29, sb=200, g=0), P(6, ssi=1, g=0))
H("t13 50, 25 on SSI sb100, child 2", P(50), P(25, ssi=1, sb=100), P(2))
H("t13a mother, group entry", P(50, g=0), P(25, ssi=1, sb=100, g=0), P(2, g=1))
H("t13b sister, ids", P(50, id=1), P(25, ssi=1, sb=100, id=2, p1=1), P(2, id=3, p1=1))
H("t15 parent 40 on SSI, student 17 w700, child 2", P(40, ssi=1), P(17, hs=1, w=700), P(2))
H("t15a brother, ids", P(40, ssi=1, id=1), P(17, hs=1, w=700, id=2, p1=1), P(2, id=3, p1=1))
H("t15b father, ids", P(40, ssi=1, id=1), P(17, hs=1, w=700, id=2), P(2, id=3, p1=1, p2=2))
H("t16 45, 25 on SSI, 8 and 1", P(45), P(25, ssi=1), P(8), P(1))
H("t17 24, student 19 w700, child 2 on SSI cs100, one return", P(24), P(19, hs=1, w=700), P(2, ssi=1, cs=100), wed=[])
H("t17a father, marked", P(24, mark=1), P(19, hs=1, w=700, mark=1), P(2, ssi=1, cs=100), wed=[])
H("t17b not the father, group entry", P(24, g=1), P(19, hs=1, w=700, g=0), P(2, ssi=1, cs=100, g=0), wed=[])
H("t18 23, student 18 marked, child 3 on SSI cs100", P(23), P(18, hs=1, mark=1), P(3, ssi=1, cs=100), wed=[])
H("t18a both parents, ids", P(23, id=1), P(18, hs=1, id=2), P(3, ssi=1, cs=100, id=3, p1=1, p2=2), wed=[])
H("t18b sister, group entry", P(23, g=0), P(18, hs=1, mark=1, g=1), P(3, ssi=1, cs=100, g=0), wed=[])
H("t19 parents 24 and 18 marked, child 1, student on SSI sb62", P(24, mark=1), P(18, hs=1, ssi=1, sb=62, mark=1), P(1), wed=[])
H("t20 mother 38 in the ninth month, partner 45, child turns 18 on April 17", P(38, preg=1), P(45), P(17, born=4, day=17), tax=[[0, 2], [1]], wed=[])
H("t21 same, mother on SSI", P(38, preg=1, ssi=1), P(45), P(17, born=4, day=17), tax=[[0, 2], [1]], wed=[])
H("t22 parent on SSI w500 sb62, child 8", P(40, ssi=1, w=500, sb=62), P(8))
H("t22b group entry", P(40, ssi=1, w=500, sb=62, g=0), P(8, g=1))
# Kinds that ended further
H("k1 married 17 until December, spouse 25 on SSI w400", P(17, noft=1, born=12, day=10), P(25, ssi=1, w=400), wed=[[0, 1]])
H("k1s false for both", P(17, noft=1, born=12, day=10, g=0), P(25, ssi=1, w=400, g=0), wed=[[0, 1]])
H("k1m with her mother of 40", P(40), P(17, noft=1), P(25, ssi=1, w=400), tax=[[0], [1, 2]], wed=[[1, 2]])
H("k1n the same couple without wages", P(17, noft=1), P(25, ssi=1), wed=[[0, 1]])
H("k2 children 10 and 8, the one of 8 on SSI cs300", P(10), P(8, ssi=1, cs=300))
H("k2s false for both", P(10, g=0), P(8, ssi=1, cs=300, g=0))
H("k2n the same without support", P(10), P(8, ssi=1))
H("k3 grandmother 45, mother 17 in school cs310, baby on SSI, ids", P(45, id=1), P(17, hs=1, cs=310, id=2, p1=1), P(1, ssi=1, id=3, p1=2))
H("k3s her own, both entries", P(45, id=1, g=1, u=0), P(17, hs=1, cs=310, id=2, p1=1, g=1, u=310), P(1, ssi=1, id=3, p1=2, g=0, u=0))
H("k3b mother 19 in school", P(45, id=1), P(19, hs=1, cs=310, id=2, p1=1), P(1, ssi=1, id=3, p1=2))
H("k4 parent 42, child 8, sibling 20 on SSI collects cs200, ids", P(42, id=1), P(8, id=2, p1=1), P(20, ssi=1, cs=200, id=3, p1=1))
H("k4s on the child", P(42, id=1), P(8, id=2, p1=1, cs=200), P(20, ssi=1, id=3, p1=1))
H("k5 parent 42 cs124, child 8, child 19 on SSI, ids", P(42, id=1, cs=124), P(8, id=2, p1=1), P(19, noft=1, ssi=1, id=3, p1=1))
H("k5s on the grown child", P(42, id=1), P(8, id=2, p1=1), P(19, noft=1, ssi=1, cs=124, id=3, p1=1))
H("k6 parent 40, partner 28 w332, child 4 on SSI", P(40), P(28, w=332), P(4, ssi=1))
H("k6s group entry", P(40, g=1), P(28, w=332, g=0), P(4, ssi=1, g=0))
H("k6b no wages, cs61 on the child", P(40), P(28), P(4, ssi=1, cs=61))
H("k6bs group entry", P(40, g=1), P(28, g=0), P(4, ssi=1, cs=61, g=0))
H("k7 adult 24, student parent 18 marked w360 cs190, child 3 on SSI, child 1", P(24), P(18, hs=1, w=360, cs=190, mark=2), P(3, ssi=1), P(1), wed=[])
H("k7s both entries", P(24, g=1, u=0), P(18, hs=1, w=360, cs=190, mark=2, g=1, u=0), P(3, ssi=1, g=0, u=0), P(1, g=1, u=0), wed=[])
H("k7b adult marked too", P(24, mark=2), P(18, hs=1, w=360, cs=190, mark=2), P(3, ssi=1), P(1), wed=[])
H("k8 child turns 18 on March 1, day left out", P(40), P(17, born=3))
H("k8s day entered", P(40), P(17, born=3, day=1))
H("k9 adult 31, student parent 18 marked, child 3 on SSI cs100", P(31), P(18, hs=1, mark=1), P(3, ssi=1, cs=100), wed=[])
H("k9s sister, group entry", P(31, g=0), P(18, hs=1, mark=1, g=1), P(3, ssi=1, cs=100, g=0), wed=[])
H("k9b adult 23, cs61", P(23), P(18, hs=1, mark=1), P(3, ssi=1, cs=61), wed=[])
H("k11 grandmother 45 w290 sb255, daughter 18, children 4 and 2, ids", P(45, id=1, w=290, sb=255), P(18, noft=1, id=2, p1=1), P(4, id=3, p1=2), P(2, id=4, p1=2))
H("k11s benefit on the daughter", P(45, id=1, w=290), P(18, noft=1, id=2, p1=1, sb=255), P(4, id=3, p1=2), P(2, id=4, p1=2))
H("k12 parent 45 on a return alone, two students 18 on one return", P(45), P(18, hs=1), P(18, hs=1), tax=[[0], [1, 2]])
H("k12s marital units", P(45), P(18, hs=1), P(18, hs=1), tax=[[0], [1, 2]], wed=[])
H("k12o all on one return", P(45), P(18, hs=1), P(18, hs=1))
H("k13 parent 17 out of school, child 1 on SSI cs300", P(17, noft=1), P(1, ssi=1, cs=300))
H("k13n without support", P(17, noft=1), P(1, ssi=1))
H("k14 grandmother 45 on SSI w250, mother 17 in school, baby, ids", P(45, ssi=1, w=250, id=1), P(17, hs=1, id=2, p1=1), P(1, id=3, p1=2))
H("k14b grandmother on SSI w332", P(45, ssi=1, w=332, id=1), P(17, hs=1, id=2, p1=1), P(1, id=3, p1=2))
# A child in an SPM unit without an adult
H("s1 parent on SSI and child 5 on SSI | child 8, rent with the parent", P(36, ssi=1), P(5, ssi=1), P(8), spm=[[0, 1], [2]])
H("s1r rent with the child of 8", P(36, ssi=1), P(5, ssi=1), P(8), spm=[[0, 1], [2]], rent=2)
H("s1o everybody in one SPM unit", P(36, ssi=1), P(5, ssi=1), P(8))
H("s2 parent and child 5 on SSI | child 8", P(36), P(5, ssi=1), P(8), spm=[[0, 1], [2]])
H("s2o one SPM unit", P(36), P(5, ssi=1), P(8))
H("s3 parent on SSI and child 5 | child 8", P(36, ssi=1), P(5), P(8), spm=[[0, 1], [2]])
H("s4 parent, child 5, grown child 20 with ids | child 8", P(42, id=1), P(5, id=2, p1=1), P(20, id=3, p1=1), P(8, id=4, p1=1), spm=[[0, 1, 2], [3]])
H("s4o one SPM unit", P(42, id=1), P(5, id=2, p1=1), P(20, id=3, p1=1), P(8, id=4, p1=1))
H("s5 grandmother 40 on SSI and mother 17 | baby, ids", P(40, ssi=1, id=1), P(17, hs=1, id=2, p1=1), P(1, id=3, p1=2), spm=[[0, 1], [2]])
H("s6 parent | child 8 on SSI and child 10, rent with the children", P(36), P(8, ssi=1), P(10), spm=[[0], [1, 2]], rent=1)
H("s7 parent | both children on SSI", P(36), P(8, ssi=1), P(10, ssi=1), spm=[[0], [1, 2]], rent=1)
H("s8 parent | child 8 on SSI, no rent", P(36), P(8, ssi=1), spm=[[0], [1]], rent=None)
H("s9 parent on SSI | child 8, no rent", P(36, ssi=1), P(8), spm=[[0], [1]], rent=None)
H("s10 parent on SSI | child 8 on SSI, no rent", P(36, ssi=1), P(8, ssi=1), spm=[[0], [1]], rent=None)
H("s11 parent on SSI and child 5 on SSI | child 8, ids", P(36, ssi=1, id=1), P(5, ssi=1, id=2, p1=1), P(8, id=3, p1=1), spm=[[0, 1], [2]])
# Open on both sides
H("o1 undocumented parent, citizen child 8", P(32, un=1), P(8))
H("o2 wife turns 18 on April 17, not in school, husband 20", P(20), P(17, noft=1, born=4, day=17), wed=[[0, 1]])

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
