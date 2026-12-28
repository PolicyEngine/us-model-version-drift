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


# The kinds of the note and of the two reports with parent ids
SP = [[0, 1], [2]]
H("x1 parent and child 5 on SSI | child 8 with the rent, ids", P(36, ssi=1, id=1), P(5, ssi=1, id=2, p1=1), P(8, id=3, p1=1), spm=SP, rent=2)
H("x2 parent on SSI and child 5 | child 8, ids", P(36, ssi=1, id=1), P(5, id=2, p1=1), P(8, id=3, p1=1), spm=SP)
H("x3 parent and child 5 on SSI | child 8, ids", P(36, id=1), P(5, ssi=1, id=2, p1=1), P(8, id=3, p1=1), spm=SP)
H("x3n the same without ids", P(36), P(5, ssi=1), P(8), spm=SP)
H("x4 parent 42, grown child 20, child 8 | child 5, ids", P(42, id=1), P(20, id=2, p1=1), P(8, id=3, p1=1), P(5, id=4, p1=1), spm=[[0, 1, 2], [3]])
H("x4n without ids", P(42), P(20), P(8), P(5), spm=[[0, 1, 2], [3]])
H("x5 grandmother 40 on SSI, mother 17 | baby, ids", P(40, ssi=1, id=1), P(17, hs=1, id=2, p1=1), P(1, id=3, p1=2), spm=SP)
H("x5n without ids", P(40, ssi=1), P(17, hs=1), P(1), spm=SP)
H("x6 parent 40 | child 8, ids", P(40, id=1), P(8, id=2, p1=1), spm=[[0], [1]])
H("x6w parent 40 w1000 | child 8, ids", P(40, w=1000, id=1), P(8, id=2, p1=1), spm=[[0], [1]])
H("x7 parent 42, partner 43, child 8 | child 5, ids", P(42, id=1), P(43, id=2), P(8, id=3, p1=1), P(5, id=4, p1=1), wed=[], spm=[[0, 1, 2], [3]])
H("x7w partner w1000", P(42, id=1), P(43, w=1000, id=2), P(8, id=3, p1=1), P(5, id=4, p1=1), wed=[], spm=[[0, 1, 2], [3]])
H("x8 undocumented parent, child 5 | child 8, ids", P(36, un=1, id=1), P(5, id=2, p1=1), P(8, id=3, p1=1), spm=SP)
H("x9 grandmother 40, mother 17, brother 8 | baby, ids", P(40, id=1), P(17, hs=1, id=2, p1=1), P(8, id=3, p1=1), P(1, id=4, p1=2), spm=[[0, 1, 2], [3]])
H("x10 grandmother 37 | mother 17 w201 | baby cs250, brother 6, no id for the mother", P(37, id=1), P(17, hs=1, w=201, id=2), P(2, cs=250, id=3, p1=2), P(6, id=4, p1=1), spm=[[0], [1], [2, 3]])
H("x11 grandmother 56 w1000, mother 30 | grandmother's child 10, baby, ids", P(56, w=1000, id=1), P(30, id=2, p1=1), P(10, id=3, p1=1), P(1, id=4, p1=2), spm=[[0, 1], [2, 3]])
H("x12 parent 40 with the rent | child 8 on SSI, no ids", P(40), P(8, ssi=1), spm=[[0], [1]])
H("x12i the same with ids", P(40, id=1), P(8, ssi=1, id=2, p1=1), spm=[[0], [1]])
H("x13 grandmother 37 | mother 17 w201 | baby cs250, brother 6, all ids", P(37, id=1), P(17, hs=1, w=201, id=2, p1=1), P(2, cs=250, id=3, p1=2), P(6, id=4, p1=1), spm=[[0], [1], [2, 3]])
H("x14 parent 36 on SSI and child 5 | child 8 in one SPM unit, ids", P(36, ssi=1, id=1), P(5, id=2, p1=1), P(8, id=3, p1=1))
H("y1 grandmother 40 on SSI, mother 17, baby, one unit, marked", P(40, ssi=1, mark=1), P(17, hs=1, mark=1), P(1))
H("y2 the same, grandmother w250", P(40, ssi=1, w=250, mark=1), P(17, hs=1, mark=1), P(1))
H("y3 the same, nobody marked", P(40, ssi=1, w=250), P(17, hs=1), P(1))
H("y4 sister 31, student parent 18, child 3 on SSI cs100, sister outside by entry", P(31, g=0), P(18, hs=1, mark=1, g=1), P(3, ssi=1, cs=100, g=0), wed=[])
H("y5 sister 23, the same", P(23, g=0), P(18, hs=1, mark=1, g=1), P(3, ssi=1, cs=100, g=0), wed=[])
H("m1 married 17, spouse 20 without SSI", P(17, noft=1), P(20, noft=1), wed=[[0, 1]])
H("m2 with her mother 40", P(17, noft=1), P(20, noft=1), P(40, noft=1), wed=[[0, 1]])
H("m3 with a baby, spouse on SSI w400", P(17, noft=1), P(20, noft=1, ssi=1, w=400), P(0, noft=1), wed=[[0, 1]])
H("m4 mother 40, married 17, spouse 20, child 8", P(40, noft=1), P(17, noft=1), P(20, noft=1), P(8, noft=1), wed=[[1, 2]])
H("z1 website defaults, parent on SSI and child 5 | child 8", *[dict(p, child_support_received=year(0), survivor_benefits=year(0), own_children_in_household=year(0), parent_1_id=year(0), parent_2_id=year(0), person_id=year(0), social_security_birth_day=year(0)) for p in (P(36, ssi=1), P(5), P(8))], spm=SP)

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
