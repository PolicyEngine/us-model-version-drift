"""Second check of Maine cash aid: small homes with their entries, and the lawful amount worked out here by hand, apart from the first count.

ALONE: homes whose result must be the same alone and beside any other homes. families(): drawn homes with a pupil of 19 to 21, facts first, then entries.
"""
import datetime
import random

D = datetime.date
MOST = {0: (0, 0), 1: (436, 448), 2: (686, 705), 3: (917, 943), 4: (1155, 1187), 5: (1386, 1425)}  # Rule 125A to September 2026, Rule 127A from October
CHILD_ONLY = {1: (260, 267), 2: (495, 509), 3: (730, 750)}


def year_of(chart, size):
    return 9 * chart[size][0] + 3 * chart[size][1]


def pregnancy(due, year=2026):
    """One-person grant for each month whose first day is 0 to 90 days before the due date (22 M.R.S. 3762(3)(B)(5))."""
    return sum(MOST[1][m >= 10] for m in range(1, 13) if 0 <= (due - D(year, m, 1)).days <= 90)


def each(values, year=2026):
    return {f"{year}-{m:02d}": v for m, v in enumerate(values, 1)}


def one(**entries):
    return {"people": {"a": {"age": 32, "is_pregnant": True, **entries}}, "returns": [["a"]], "spm": {}}


M, E = "current_pregnancy_month", "me_tanf_expected_delivery_date"
APRIL = "2026-04-01"
ALONE = {
    "month 6 for February": one(**{M: {"2026-02": 6}}),
    "month 7 for the year": one(**{M: {"2026": 7}}),
    "month 7 for January": one(**{M: {"2026-01": 7}}),
    "month 7 for March": one(**{M: {"2026-03": 7}}),
    "month 3 for April": one(**{M: {"2026-04": 3}}),
    "month 8 for January, 9 for February": one(**{M: {"2026-01": 8, "2026-02": 9}}),
    "months 8, 9, 9": one(**{M: {"2026-01": 8, "2026-02": 9, "2026-03": 9}}),
    "months 8, 9, 9, then 0": one(**{M: each([8, 9, 9] + [0] * 9)}),
    "months 6, 6, 7 from February": one(**{M: {"2026-02": 6, "2026-03": 6, "2026-04": 7}}),
    "months 7, 8, then 0 for March": one(**{M: {"2026-01": 7, "2026-02": 8, "2026-03": 0}}),
    "a month for each month": one(**{M: each([1, 2, 3, 4, 5, 6, 7, 8, 9, 0, 0, 0])}),
    "month 7 for 2025": one(**{M: {"2025": 7}}),
    "month 8 for December 2025": one(**{M: {"2025-12": 8}}),
    "month 7 for 2025 and for 2026": one(**{M: {"2025": 7, "2026": 7}}),
    "month 7 for December 2025 and January 2026": one(**{M: {"2025-12": 7, "2026-01": 7}}),
    "month 7 for December": one(**{M: {"2026-12": 7}}),
    "month 6 for November, 8 for January 2027": one(**{M: {"2026-11": 6, "2027-01": 8}}),
    "month 9 for January, 7 for October": one(**{M: {"2026-01": 9, "2026-10": 7}}),
    "month 0 for the year": one(**{M: {"2026": 0}}),
    "month 10 for the year": one(**{M: {"2026": 10}}),
    "nothing but pregnant": one(),
    "due April 1 for the year": one(**{E: {"2026": APRIL}}),
    "due April 1 for January": one(**{E: {"2026-01": APRIL}}),
    "due May 20 for March": one(**{E: {"2026-03": "2026-05-20"}}),
    "due March 15 for December 2025": one(**{E: {"2025-12": "2026-03-15"}}),
    "due November 12 for January": one(**{E: {"2026-01": "2026-11-12"}}),
    "due April 2 for January, month 8 for the year": one(**{E: {"2026-01": "2026-04-02"}, M: {"2026": 8}}),
    "due April 2 for the year, received January 2": {**one(**{E: {"2026": "2026-04-02"}}), "spm": {"me_tanf_benefit_receipt_date": {"2026-01": "2026-01-02"}}},
    "parent and child of 8": {"people": {"a": {"age": 30}, "b": {"age": 8}}, "returns": [["a", "b"]], "spm": {}},
    "parent with one child entered, pupil of 20, separate returns": {"people": {"a": {"age": 45, "own_children_in_household": 1}, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True}}, "returns": [["a"], ["b"]], "spm": {}},
    "parent of 45, pregnant pupil of 20, separate returns": {"people": {"a": {"age": 45}, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True, "is_pregnant": True}}, "returns": [["a"], ["b"]], "spm": {}},
    "parent id, pupil of 20, separate returns": {"people": {"a": {"age": 45, "person_id": 1}, "b": {"age": 20, "person_id": 2, "parent_1_id": 1, "is_in_secondary_school": True, "is_full_time_student": True}}, "returns": [["a"], ["b"]], "spm": {}},
    "spouse of 32, pregnant pupil of 20, one return": {"people": {"a": {"age": 32}, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True, "is_pregnant": True, E: {"2026": APRIL}}}, "returns": [["a", "b"]], "spm": {}, "adults": ["a", "b"]},
    "spouse of 24, pregnant pupil of 20, one return": {"people": {"a": {"age": 24}, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True, "is_pregnant": True, E: {"2026": APRIL}}}, "returns": [["a", "b"]], "spm": {}, "adults": ["a", "b"]},
    "parent of 45 with one child entered, the parent's partner of 30, pupil of 20, three returns": {"people": {"a": {"age": 45, "own_children_in_household": 1}, "c": {"age": 30}, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True}}, "returns": [["a"], ["c"], ["b"]], "spm": {}},
    "landlord with a child, unrelated pupil of 20": {"people": {"a": {"age": 45, "own_children_in_household": 1}, "b": {"age": 20, "is_in_secondary_school": True, "is_full_time_student": True, "is_related_to_head_or_spouse": False}}, "returns": [["a", "b"]], "spm": {}},
}
# by hand: what each home gets by law where the entries say enough, and by the month of pregnancy where that is all there is
EXPECT = {
    "month 6 for February": 1308, "month 7 for the year": 1308, "month 7 for January": 1308, "month 7 for March": 1308, "month 3 for April": 1320,
    "month 8 for January, 9 for February": 872, "months 8, 9, 9": 872, "months 8, 9, 9, then 0": 872, "months 6, 6, 7 from February": 1308, "months 7, 8, then 0 for March": 1308,
    "a month for each month": 1308, "month 7 for 2025": 0, "month 8 for December 2025": 436, "month 7 for 2025 and for 2026": 1308, "month 7 for December 2025 and January 2026": 1308,
    "month 7 for December": 448, "month 6 for November, 8 for January 2027": 448, "month 9 for January, 7 for October": 436 + 3 * 448, "month 0 for the year": 0, "month 10 for the year": 436,
    "nothing but pregnant": 0, "due April 1 for the year": pregnancy(D(2026, 4, 1)), "due April 1 for January": pregnancy(D(2026, 4, 1)), "due May 20 for March": pregnancy(D(2026, 5, 20)),
    "due March 15 for December 2025": pregnancy(D(2026, 3, 15)), "due November 12 for January": pregnancy(D(2026, 11, 12)), "due April 2 for January, month 8 for the year": pregnancy(D(2026, 4, 2)),
    "due April 2 for the year, received January 2": 436 + pregnancy(D(2026, 4, 2)), "parent and child of 8": year_of(MOST, 2), "parent with one child entered, pupil of 20, separate returns": year_of(MOST, 2),
    "parent of 45, pregnant pupil of 20, separate returns": year_of(MOST, 2), "parent id, pupil of 20, separate returns": year_of(MOST, 2), "landlord with a child, unrelated pupil of 20": 0,
    # these two are known limits: by law 1,744 (a spouse isn't a parent) and 8,289 (the pupil is the entered child)
    "spouse of 32, pregnant pupil of 20, one return": 8289, "parent of 45 with one child entered, the parent's partner of 30, pupil of 20, three returns": 0,
    "spouse of 24, pregnant pupil of 20, one return": pregnancy(D(2026, 4, 1)),
}


def families(count, seed):
    """Homes with a pupil of 19 to 21. Facts: who the others are, legal status, attendance, pregnancy. Entries: what a careful or a hurried person would fill in."""
    r = random.Random(seed)
    out = []
    for n in range(count):
        people, ids, paid, law_child_only = {}, r.random() < 0.15, 0, 0
        age = r.randrange(19, 22)
        full = r.random() < 0.85
        legal = r.random() < 0.95
        due = D(2026, 1, 1) + datetime.timedelta(days=r.randrange(0, 400)) if r.random() < 0.3 else None
        dated = due is not None and r.random() < 0.5
        pupil = {"age": age, "is_in_secondary_school": True, "is_full_time_student": full}
        if due:
            pupil["is_pregnant"] = True
        if dated:
            pupil[E] = {"2026": due.isoformat()}
        if not legal:
            pupil["immigration_status"] = "UNDOCUMENTED"
        where = r.choices(("parent", "two parents", "parent and brother or sister", "parent and grown child", "grandparent", "partner", "partner and the partner's child", "alone", "landlord", "claims parent"), (30, 12, 14, 6, 5, 12, 4, 6, 4, 7))[0]
        one_return = r.random() < (0.75 if "parent" in where and "partner" not in where else 0.1)
        says = r.random() < 0.6  # the parent's own children are entered, or the ids
        parent_legal = r.random() < 0.9
        others, small, kin = [], 0, []
        if where in ("parent", "two parents", "parent and brother or sister", "parent and grown child", "claims parent"):
            mine = 1
            others.append(("p", {"age": age + r.randrange(16, 40)}, parent_legal))
            if where == "two parents":
                others.append(("q", {"age": age + r.randrange(16, 40)}, r.random() < 0.9))
            if where == "parent and brother or sister":
                others.append(("s", {"age": r.randrange(1, 18)}, True))
                small, mine = 1, 2
            if where == "parent and grown child":
                others.append(("g", {"age": r.randrange(age + 1, age + 5)}, True))
                mine = 2
            kin = [o for o in others if o[0] in "pq"]
            if where == "claims parent":
                one_return = True
                others[0][1].update(is_tax_unit_dependent=True, is_parent_of_filer_or_spouse=True)
                pupil["is_tax_unit_dependent"] = False
            elif ids and says:
                for i, (_, o, _) in enumerate(others):
                    o["person_id"] = i + 2
                pupil.update(person_id=1, parent_1_id=2)
                if small or mine == 2:
                    others[1][1]["parent_1_id"] = 2
            elif says:
                for o in kin:
                    o[1]["own_children_in_household"] = mine
        elif where == "grandparent":
            others.append(("p", {"age": r.randrange(58, 80)}, parent_legal))
            kin, one_return = list(others), True
        elif where.startswith("partner"):
            others.append(("p", {"age": r.randrange(19, 46)}, parent_legal))
            one_return = False
            if where != "partner":
                others[0][1]["age"] = r.randrange(28, 46)
                others[0][1]["own_children_in_household"] = 1
                others.append(("s", {"age": r.randrange(1, 10)}, True))
        elif where == "landlord":
            others.append(("p", {"age": r.randrange(30, 60)}, True))
            one_return = True
            pupil["is_related_to_head_or_spouse"] = False
            if r.random() < 0.5:
                others[0][1]["own_children_in_household"] = 1
        for name, o, ok in others:
            if not ok:
                o["immigration_status"] = "UNDOCUMENTED"
            people[name] = o
        people["k"] = pupil
        counts = full and legal and bool(kin)
        adults = sum(ok for name, _, ok in kin)
        kids = counts + small
        if where == "partner and the partner's child":  # the partner's own family is paid, the pupil isn't in it
            adults, kids = int(others[0][2]), 1
        if kids and adults:
            law = year_of(MOST, adults + kids)
        elif kids:
            law = year_of(CHILD_ONLY, kids)
        else:
            law = pregnancy(due) if due and legal else 0
        if one_return:
            returns = [list(people)] if where != "claims parent" else [["k", "p"]]
        else:
            returns = [[p for p in people if p != "k" and people[p]["age"] < 19 or p == "p"] + (["q"] if "q" in people else []), *[[p] for p in people if p == "k" or p == "g"]]
        note = where + (", one return" if one_return else ", separate returns") + (", pregnant" if due else "")
        out.append({"id": n, "note": note, "people": people, "returns": returns, "spm": {}, "law": law, "says": says, "adults": [name for name, _, _ in kin if name in "pq"] if where != "claims parent" else ["p"]})
    return out
