"""A plain-Python copy of the model's nd_tanf formulas for the invented homes, to try rules before a run of the model. Not the source of any count in the texts.
version: "main", "head" (6e563a75b0) or "new" with the switches in RULES."""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("COUNT_STATE", "nd")
from sweep_homes import entries
from law_nd import STANDARD, LIMITS

YEAR = 2026
STEP_SUPPORT = "count"  # support entered on a stepparent: drop (64db2c2acf: 0 with dependents), count, ids or main


def std(month, c, k):
    t = next(v for key, v in STANDARD.items() if key <= month)
    return t[min(c, 2)][min(k, 10)]


class U:
    def __init__(self, home, month):
        self.h, self.m = home, month; e = entries(home); self.p = e["people"]; self.n = len(self.p); self.R = range(self.n)
        self.tax = [None] * self.n; self.mar = [None] * self.n
        for u, ms in enumerate(e["tax_unit"]):
            for i in ms: self.tax[i] = u
        for u, ms in enumerate(e["marital_unit"]):
            for i in ms: self.mar[i] = u
        self.care = e["spm_unit"].get("nd_tanf_work_child_care_expenses", 0)
        p = self.p; self.age = [q["age"] for q in p]; ids = {q["person_id"]: i for i, q in enumerate(p)}
        self.ssi = [q["ssi"] > 0 for q in p]; self.hos = [not q["is_tax_unit_dependent"] for q in p]
        self.preg = [q["is_pregnant"] for q in p]; self.stu = [q["is_in_secondary_school"] for q in p]
        self.qual = [a < (19 if s else 18) or g for a, s, g in zip(self.age, self.stu, self.preg)]
        self.first = [ids.get(q["parent_1_id"], -1) if q["parent_1_id"] else -1 for q in p]
        self.second = [ids.get(q["parent_2_id"], -1) if q["parent_2_id"] else -1 for q in p]
        self.has_ids = [bool(q["parent_1_id"] or q["parent_2_id"]) for q in p]
        self.both_ids = [bool(q["parent_1_id"] and q["parent_2_id"]) for q in p]
        self.is_parent = [q["own_children_in_household"] > 0 or self.linked(i) > 0 for i, q in enumerate(p)]
        self.gross_support = [q["child_support_received"] / 12 for q in p]; self.excl = [q["nd_tanf_excluded_child_support"] for q in p]
        self.other = [(q["pension_income"] + q["alimony_income"] + q["financial_assistance"]) / 12 for q in p]
        self.paid = [(q["child_support_expense"] + q["alimony_expense"]) / 12 for q in p]
        self.wages = [q["employment_income_before_lsr"] / 12 for q in p]; self.premiums = [(x.get("premiums") or 0) for x in home["people"]]
        adult = [a >= 18 for a in self.age]; self.adult = adult
        oldest = max(self.R, key=lambda i: (self.age[i], -i))
        self.minor_parent = [self.age[i] < 18 and (self.is_parent[i] or (i == oldest and not any(adult) and self.n > 1)) for i in self.R]
        for i in self.R:
            if self.hos[i] and self.age[i] < 18 and any(self.tax[j] == self.tax[i] and not self.hos[j] and self.qual[j] for j in self.R): self.minor_parent[i] = True

    def linked(self, i, sel=None):
        return sum((self.first[j] == i or self.second[j] == i) for j in self.R if (sel is None or sel[j]))

    def earned(self, i):
        q = self.p[i]; a = self.age[i]
        if q["nd_tanf_is_full_time_student"] and a < 19 and (a < 18 or q["nd_tanf_expected_to_finish_school_before_19"]) and not self.minor_parent[i]: return 0
        w = self.wages[i]; ex = max(w * .27, 180) if w > 0 else 0; left = max(w - ex, 0)
        m = self.m[1]; share = .5 if m <= 6 else .35 if m <= 9 else .25
        return left - left * share

    def pay(self, standard, income, expenses):
        g = math.floor(round(standard - max(income - expenses, 0), 6)); return g if g >= 10 else 0

    def limit_ok(self, size, assets=0):
        return True

    # -------------------------------------------------------- main
    def main(self):
        R = self.R; child = [self.qual[i] and not self.hos[i] for i in R]
        sole = sum(child) == 1 and any(child[i] and self.ssi[i] and self.age[i] < 18 for i in R)
        if not (any(self.qual[i] and not self.ssi[i] for i in R) or (sole and any(self.hos[i] and not self.ssi[i] for i in R))): return 0
        if all(self.ssi): return 0
        s = std(self.m, sum(self.hos[i] and not self.ssi[i] for i in R), sum(child[i] and not self.ssi[i] for i in R))
        inc = 0; april = self.m >= (2026, 4)
        for i in R:
            if self.ssi[i]: continue
            inc += self.earned(i) + self.other[i] + (max(self.gross_support[i] - self.excl[i], 0) if april else 0)
        if not inc < s - 1e-6: return 0
        return self.pay(s, inc, self.care if april else 0)

    # -------------------------------------------------------- the change
    def facts(self):
        R = self.R; self.only_minors = not any(self.hos[i] or self.adult[i] for i in R)
        self.ct = [self.hos[i] or (self.only_minors and (self.preg[i] if self.n == 1 else self.is_parent[i])) for i in R]
        self.child = [self.qual[i] and not self.ct[i] for i in R]
        self.able = [not (self.p[i]["is_disabled"] or self.age[i] >= 65 or self.ssi[i]) for i in R]


def head(u, rules=()):
    R = u.R; u.facts(); ct, child, ssi, able = u.ct, u.child, u.ssi, u.able; age = u.age
    unit_ct = {t: [i for i in R if ct[i] and u.tax[i] == t] for t in set(u.tax)}
    couple = [sum(able[i] for i in unit_ct[u.tax[j]]) == 2 for j in R]
    young = [any(not ct[i] and u.is_parent[i] and u.tax[i] == u.tax[j] for i in R) for j in R]
    support_tie = [any((u.gross_support[i] > 0 or u.paid[i] > 0) and u.tax[i] == u.tax[j] for i in R) for j in R]
    able_parents = []
    for j in R:
        if u.has_ids[j]: v = u.first[j] >= 0 and u.second[j] >= 0 and able[u.first[j]] and able[u.second[j]]
        else:
            v = couple[j] and not young[j]
            if "support_tie" in rules and support_tie[j]: v = False
        able_parents.append(v)
    dep = [child[j] and not able_parents[j] for j in R]
    own = [u.preg[j] or u.linked(j, dep) > 0 for j in R]
    bad = [child[j] and able_parents[j] for j in R]
    meets = [(not (couple[j] and not (("support_tie" in rules) and support_tie[j] and any(child))) and not u.linked(j, bad) > 0) if ct[j] else dep[j] or (child[j] and own[j]) for j in R]
    lo_child = [child[j] and not meets[j] and any(u.qual[i] and meets[i] for i in R) for j in R]
    # stepparent
    needy = [child[j] and meets[j] for j in R]; inc_ = [needy[j] and not ssi[j] for j in R]; elig = inc_ if any(inc_) else needy
    parent = [ct[i] and u.linked(i, elig) > 0 for i in R]
    step = []
    for i in R:
        near = (u.hos[i] and any(parent[j] and u.hos[j] and u.tax[j] == u.tax[i] for j in R)) or any(parent[j] and u.mar[j] == u.mar[i] for j in R)
        rel = (u.first[i] >= 0 and parent[u.first[i]]) or (u.second[i] >= 0 and parent[u.second[i]]) or u.linked(i, parent) > 0
        without = any(child[j] and not u.has_ids[j] for j in R)
        v = ct[i] and not parent[i] and near and not rel and not without
        if "one_id" in rules and v:
            # the ids show where each child's other parent is: a second id, or a brother or sister with two parents at home
            shown = any(child[j] and u.both_ids[j] for j in R)
            v = shown
        step.append(v)
    u.step = step
    # eligibility
    sole = sum(child) == 1 and any(child[i] and ssi[i] and age[i] < 18 and meets[i] for i in R)
    caret = any(ct[i] and not ssi[i] and not step[i] for i in R)
    yc = [ct[i] and not u.preg[i] and any(child) for i in R]
    demo = any(u.qual[i] and not ssi[i] and not yc[i] and meets[i] for i in R) or (sole and caret)
    if not any(u.qual) or not demo: return 0
    if all(ssi[i] or step[i] or lo_child[i] for i in R): return 0
    minor_ct = [ct[i] and not u.hos[i] for i in R]
    as_child = [("good_cause" in rules) and minor_ct[i] and not u.p[i].get("nd_tanf_good_cause") for i in R]
    inc = [not (ssi[i] or lo_child[i] or step[i]) for i in R]
    s = std(u.m, sum(ct[i] and inc[i] and not as_child[i] for i in R), sum((child[i] or (as_child[i] and u.qual[i])) and inc[i] for i in R))
    # income
    april = u.m >= (2026, 4); total = 0
    outside = [ssi[i] or lo_child[i] or step[i] for i in R]; inside_child = any(child[i] and not outside[i] for i in R)
    for i in R:
        counted = max(u.gross_support[i] - u.excl[i], 0)
        fc = ct[i] and not step[i] and any(child)
        left = (not inside_child) if fc else outside[i]
        if "ssi_support" in rules and fc: left = ssi[i]  # as on main
        if "no_early" in rules and not april: left = True
        total += (0 if outside[i] else u.earned(i) + u.other[i]) + (0 if left else counted)
        if step[i] and not ssi[i]:
            w = u.wages[i]; e = max(w - max(w * .27, 180), 0); d = u.linked(i, [not u.hos[j] for j in R])
            sup = 0 if d > 0 else counted
            if "no_early" in rules and not april: sup = 0
            total += max(e + u.other[i] + sup - std(u.m, 1, d) - u.paid[i], 0)
    if not total < s - 1e-6: return 0
    # support paid
    left_out = []
    ch = [u.qual[i] and not ct[i] and not lo_child[i] for i in R]
    for i in R:
        preg_ct = ct[i] and u.preg[i]; grown = not u.qual[i] or preg_ct
        lwp = u.first[i] >= 0 or u.second[i] >= 0
        unl = [ch[j] and not (u.first[j] >= 0 or u.second[j] >= 0) for j in R]
        isp = u.linked(i, ch) > 0
        others = any(ch) and not any(unl)
        sep = lwp and u.hos[i] and not u.is_parent[i] and not any(unl[j] and u.tax[j] == u.tax[i] for j in R)
        gd = not ct[i] and not u.qual[i]
        own_h = preg_ct and u.adult[i] and sum(ct[j] and not ssi[j] for j in R) == 1 and not any(u.linked(j, ch) > 0 and u.tax[j] == u.tax[i] for j in R)
        left_out.append(ssi[i] or lo_child[i] or step[i] or (grown and not isp and not own_h and (others or sep or gd)))
    paid = sum(0 if left_out[i] else u.paid[i] for i in R)
    return u.pay(s, total, paid + (u.care if april else 0))

def _new(u, allowed=False, month6=False, off=(), enrolled=False, step_shortcut=False, care="step"):
    """The formulas as they are to be written. allowed: the entry that a minor caretaker may live without an adult; month6: the pregnancy's month is entered."""
    R = u.R; u.facts(); ct, child, ssi, able, age = u.ct, u.child, u.ssi, u.able, u.age; april = u.m >= (2026, 4)
    u.T = u.S = u.raw = None; u.open_ids = False; enrolled = enrolled or bool(u.h.get("enrolled"))
    both_kinds = any(q["child_support_expense"] > 0 for q in u.p) and any(q["alimony_expense"] > 0 for q in u.p) and "both" not in off
    left = [0 if ssi[i] else max(u.gross_support[i] - u.excl[i], 0) for i in R]
    open_ = [max(u.gross_support[i] - u.excl[i], 0) for i in R]
    unsettled = sum(open_[i] for i in R if (ct[i] and ssi[i] if april else ct[i] or not ssi[i])); early = sum(open_[i] for i in R if ct[i] or not ssi[i]) if u.m[0] <= 2026 else 0; budgets = (april or u.care <= 0) and unsettled == 0 and early == 0 and not both_kinds  # support that is open until March 2026 holds for the whole year
    same = lambda i, j: u.tax[i] == u.tax[j]
    # A caretaker under 18 beside an adult caretaker (7b35e31bcb).
    if any(ct[i] and age[i] < 18 for i in R) and any(ct[i] and age[i] >= 18 for i in R) and "minor" not in off: budgets = False
    # Support entered on a parent or caretaker on SSI.
    if any(ssi[i] and (ct[i] or u.is_parent[i]) and open_[i] > 0 for i in R) and "ssi_support" not in off: budgets = False
    couple = []
    for j in R:
        pair = sum(able[i] for i in R if ct[i] and same(i, j)) == 2
        free = [i for i in R if child[i] and same(i, j) and not u.has_ids[i]]
        ages = bool(free) and "ages" not in off and any(same(i, j) and (age[i] - max(age[x] for x in free) < 15 if ct[i] else age[i] >= 18 and age[i] - min(age[x] for x in free) >= 15) for i in R)
        unclear = bool(free) and (ages or enrolled or any(child[x] and u.has_ids[x] for x in R) or any((u.gross_support[i] > 0 or u.paid[i] > 0 or (u.p[i]["alimony_income"] > 0 and "alimony" not in off)) and same(i, j) for i in R) or (len(free) > 1 and not any(u.hos[i] and same(i, j) for i in R)))
        couple.append(pair and not unclear)
    young = [any(not ct[i] and u.is_parent[i] and same(i, j) for i in R) for j in R]
    able_parents = [(u.first[j] >= 0 and u.second[j] >= 0 and able[u.first[j]] and able[u.second[j]]) if u.has_ids[j] else (couple[j] and not young[j]) for j in R]
    dep = [child[j] and not able_parents[j] for j in R]; own = [u.preg[j] or u.linked(j, dep) > 0 for j in R]; bad = [child[j] and able_parents[j] for j in R]
    meets = [(not couple[j] and not u.linked(j, bad) > 0) if ct[j] else dep[j] or (child[j] and own[j]) for j in R]
    needy = [child[j] and meets[j] for j in R]; inc_ = [needy[j] and not ssi[j] for j in R]; elig = inc_ if any(inc_) else needy
    parent = [ct[i] and u.linked(i, elig) > 0 for i in R]; step = []
    without = any(child[j] and not u.has_ids[j] and not (ssi[j] and any(inc_)) for j in R)  # one on SSI beside an eligible child doesn't matter
    # Whether an eligible child's empty second id can stand for the person.
    def open_child(i):
        for j in R:
            if not elig[j] or u.both_ids[j] or not u.has_ids[j] or i in (u.first[j], u.second[j]): continue
            p = max(u.first[j], u.second[j])
            if p >= 0 and (i in (u.first[p], u.second[p]) or p in (u.first[i], u.second[i])): continue
            return True
        return False
    u.open_child = open_child
    more_children = lambda i: u.p[i]["own_children_in_household"] > u.linked(i)
    # A grown child at home with a needy child, or pregnant, has a household of her own. The model pays one grant for the unit, so with a second household it is main's.
    grown = [age[i] >= 18 and (u.first[i] >= 0 or u.second[i] >= 0) and (u.linked(i, needy) > 0 or u.preg[i]) for i in R]
    others = any(needy[j] and not grown[j] and not any(grown[i] and i in (u.first[j], u.second[j]) for i in R) for j in R)
    if any(grown[i] and (not ct[i] or others) for i in R) and "second" not in off: budgets = False
    # The model counts a grown dependent's income, as on main, though by law it stays out. With nobody left out the grant is main's.
    if any(not ct[i] and not u.qual[i] and not ssi[i] and u.earned(i) + u.other[i] + left[i] > 0 for i in R) and "grown_income" not in off: budgets = False
    for i in R:
        near = (u.hos[i] and any(parent[j] and u.hos[j] and same(i, j) for j in R)) or any(parent[j] and u.mar[j] == u.mar[i] for j in R)
        rel = (u.first[i] >= 0 and parent[u.first[i]]) or (u.second[i] >= 0 and parent[u.second[i]]) or u.linked(i, parent) > 0
        # One id only: the other parent can be the second adult. That matters where one of the two is incapacitated (then main's grant is right for two parents).
        full = (u.linked(i) > 0 and (step_shortcut or not open_child(i))) or not any(elig[j] and not u.both_ids[j] for j in R)
        mates = [j for j in R if ct[j] and (same(i, j) or u.mar[j] == u.mar[i])]
        open_ids = not full and not ssi[i] and (any(elig[j] and u.first[j] < 0 and u.second[j] < 0 for j in R) or ((any(not able[j] for j in mates) and "sick" not in off) or ((u.paid[i] > 0 or (u.premiums[i] > 0 and "premiums" not in off)) and u.wages[i] > 0 and "pays" not in off)) or ((u.other[i] + u.gross_support[i] > 0 or any(j != i and parent[j] and u.paid[j] > 0 for j in mates) or u.care > 0 or (u.wages[i] > 0 and any(not ct[j] and (ssi[j] or not u.qual[j]) for j in R))) and "pension" not in off))
        spouses = [j for j in mates if j != i and parent[j]]
        # Main's result: the parent gets SSI (manual and code differ); the family got aid before (six months after a marriage); support for the parent while every needy child gets SSI.
        unsure = (any(ssi[j] for j in spouses) and "ssi_parent" not in off) or (enrolled and "enrolled" not in off) or (april and not any(inc_) and any(left[j] > 0 for j in spouses) and "ssi_child_support" not in off)
        elsewhere = any(not u.hos[j] and i in (u.first[j], u.second[j]) and min(u.first[j], u.second[j]) < 0 for j in R)  # a dependent of theirs whose other parent isn't at home
        if STEP_SUPPORT == "main" and april and left[i] > 0 and elsewhere: unsure = True
        base = ct[i] and not parent[i] and near and not rel and not without and not unsure
        u.open_ids = u.open_ids or (base and open_ids); step.append(base and not open_ids)
    # A caretaker who is neither the parent of a needy child nor that parent's spouse isn't in the household.
    own = [ct[i] and u.linked(i, needy) > 0 for i in R]; outside = []
    here = [any(ct[i] and i in (u.first[j], u.second[j]) for i in R) for j in R]; nobody = [u.first[j] < 0 and u.second[j] < 0 for j in R]
    for i in R:
        mates = [j for j in R if j != i and ct[j] and ((u.hos[i] and u.hos[j] and same(i, j)) or u.mar[j] == u.mar[i])]
        kin = lambda j: j in (u.first[i], u.second[i]) or i in (u.first[j], u.second[j])
        full = (u.linked(i) > 0 and ("open" in off or not open_child(i))) or not any(elig[j] and not u.both_ids[j] for j in R)
        full = full and ("own" in off or not more_children(i))
        all_here = all(here[j] for j in R if elig[j]); relatives = all(nobody[j] for j in R if needy[j]) and any(not kin(j) for j in mates)
        outside.append(ct[i] and not u.qual[i] and not own[i] and any(needy) and not without and full and not any(own[j] and not kin(j) for j in mates) and (all_here or relatives) and (any(inc_) or not any(child[j] and not needy[j] for j in R)) and "outside" not in off)
    # Somebody is left out only if every caretaker's place is known. Otherwise the grant is main's. Without ids a caretaker counts as the parent of the children on the return.
    placed = [(ct[i] and u.linked(i, elig) > 0) or step[i] or outside[i] or (u.hos[i] and any(needy[j] and not u.has_ids[j] and same(i, j) for j in R) and not any(child[j] and u.has_ids[j] for j in R)) for i in R]
    applies = budgets and (all(placed[i] for i in R if ct[i]) or "placed" in off)
    # Care costs from April 2026 (03e8693c -> now). care: "old", "step" (the only earner is a stepparent: off that income), "main" (and main's result where somebody else earns too).
    pay_step = [i for i in R if step[i] and u.wages[i] > 0]; pay_other = any(u.wages[i] > 0 for i in R if not step[i] and not outside[i]); u.open_payer = u.care > 0 and bool(pay_step) and (pay_other or len(pay_step) > 1)
    if care == "main" and u.open_payer: applies = False
    step_pays = care != "old" and april and u.care > 0 and applies and len(pay_step) == 1 and (not pay_other or care == "he"); u.step_pays = step_pays
    step = [x and applies for x in step]; outside = [x and applies for x in outside]; u.step, u.outside, u.applies = step, outside, applies
    lo_child = [child[j] and not meets[j] and any(u.qual[i] and meets[i] for i in R) and applies for j in R]
    own_case = [u.preg[j] or u.linked(j, dep) > 0 for j in R]; u.minor_mother_and_left_out = any(lo_child) and any(child[j] and own_case[j] and u.linked(j, dep) > 0 and able_parents[j] for j in R)
    stays = [meets[i] or (child[i] and not lo_child[i] and any(u.qual[j] and meets[j] for j in R)) for i in R]  # a child who fails the test but isn't left out
    kids_in = [child[i] and stays[i] for i in R]
    sole = sum(kids_in) == 1 and any(kids_in[i] and ssi[i] and age[i] < 18 for i in R)
    caret = any(ct[i] and not ssi[i] and not step[i] and not outside[i] for i in R); yc = [ct[i] and not u.preg[i] and any(child) for i in R]
    demo = any(u.qual[i] and not ssi[i] and not yc[i] and stays[i] for i in R) or (sole and caret)
    if not demo or all(ssi[i] or step[i] or lo_child[i] or outside[i] for i in R): return 0
    no_child = not any(child); early_pregnancy = no_child and u.m < (2023, 10) and not month6
    as_child = [ct[i] and not u.hos[i] and (not allowed or early_pregnancy) for i in R]
    inc = [not (ssi[i] or lo_child[i] or step[i] or outside[i]) for i in R]
    s = std(u.m, sum(ct[i] and inc[i] and not as_child[i] for i in R), sum((child[i] or as_child[i]) and inc[i] for i in R))
    total = 0
    for i in R:
        if inc[i]: total += u.earned(i) + u.other[i] + (left[i] if april else 0)
        if step[i] and not ssi[i]:
            w = u.wages[i]; e = max(w - max(w * .27, 180), 0); d = u.linked(i, [not u.hos[j] for j in R])
            hers = 0 if "ssi_child" in off else sum(not u.hos[j] and ssi[j] and i not in (u.first[j], u.second[j]) and ((not u.has_ids[j] and child[j]) or any(parent[x] and x in (u.first[j], u.second[j]) and (same(i, x) or u.mar[x] == u.mar[i]) for x in R)) for j in R)
            if i in pay_step: u.raw = e + u.other[i] + left[i] - std(u.m, 1, d + hers) - u.paid[i] - u.premiums[i]
            total += max(e + u.other[i] + (0 if d > 0 and (STEP_SUPPORT == "drop" or (STEP_SUPPORT == "ids" and any(not u.hos[j] and i in (u.first[j], u.second[j]) and min(u.first[j], u.second[j]) < 0 for j in R))) else left[i]) - std(u.m, 1, d + hers) - u.paid[i] - (0 if "premiums" in off else u.premiums[i]) - (u.care if step_pays and i == pay_step[0] else 0), 0)
    u.T, u.S = total, s
    if not total < s - 1e-6: return 0
    # support paid: only where the entries show whose household the payer belongs to
    kid = [elig[i] and not ((u.is_parent[i] or u.preg[i]) and u.first[i] >= 0 and u.second[i] >= 0) for i in R]
    people = [i for i in R if ct[i] and not (no_child and ssi[i]) and not outside[i]]
    if no_child: clear = (len(people) == 1 or (len(people) == 2 and same(*people))) and not early_pregnancy
    else: asked = [i for i in people if not step[i]]; clear = len(asked) == 1 or (len(people) > 1 and all(u.linked(i, kid) > 0 for i in asked if not ssi[i]) and not any(child[j] and not ssi[j] and not u.has_ids[j] for j in R) and not any(open_child(i) for i in asked if not ssi[i]))  # an empty id can hide a child of both
    clear = clear and not any(as_child) and unsettled == 0 and not both_kinds
    paid = sum(0 if ssi[i] or lo_child[i] or step[i] or outside[i] or (not ct[i] and not u.qual[i]) else u.paid[i] for i in R) if clear else 0
    return u.pay(s, total, paid + (u.care if april and not step_pays else 0))


def matters(u):
    """After new(u, care="step"): whether the grant depends on who pays for care, by the household's income and standard alone (support paid left out)."""
    if not u.open_payer or not u.applies or u.T is None or u.raw is None: return False
    his = max(u.raw, 0); less = u.T - his + max(u.raw - u.care, 0)
    she_pays = u.S - max(u.T - u.care, 0) if u.T < u.S - 1e-6 else 0; he_pays = u.S - less if less < u.S - 1e-6 else 0
    return abs(she_pays - he_pays) > .005


def new(u, care="final", **k):
    """The formulas of the change. "final": where a stepparent and somebody else earn and there is a cost of child care, nobody is left out."""
    return _new(u, care="main" if care == "final" else care, **k)


if __name__ == "__main__":
    D = sys.argv[1]; homes = {str(h["n"]): h for h in json.load(open(f"{D}/homes.json"))}; rows = json.load(open(f"{D}/rows.json")); bad = {"main": [], "head": []}
    for x in rows:
        for k in (0, 3, 7, 11):
            u = U(homes[str(x["n"])], (2026, k + 1))
            for name, v, w in (("main", u.main(), x["main"][k]), ("head", head(u), x["now"][k])):
                if abs(v - w) > .5: bad[name].append((x["n"], k + 1, v, w, homes[str(x["n"])]["kind"]))
    for name, b in bad.items(): print(name, len(b), b[:12])
