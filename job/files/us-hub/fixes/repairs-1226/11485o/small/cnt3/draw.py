"""draw.py: the made-up homes of this comparison, with what is true, what is entered and the lawful amounts worked out apart from the model."""
import sys, pathlib, random, json, gzip
sys.dont_write_bytecode = True; HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import families
import make
import cellsb
import split
import list54
import mirror
from families import by_hand, person as p, fam
from kinds import ctx, plausible
R = random.Random(131313); may = lambda x: R.random() < x; pick = R.choice
MONEY = [30, 50, 80, 100, 150, 190, 200, 231, 240, 260, 290, 300, 310, 400]; WAGE = [150, 200, 250, 300, 420, 510, 700, 1000]
FULL, NONE = dict(families.STD), {1: 95, 2: 158, 3: 198, 4: 254, 5: 289, 6: 346, 7: 392, 8: 438}
def law(F):
    families.STD = NONE if F.get("rent") == "" else FULL
    try: return by_hand(F)
    finally: families.STD = FULL
def item(kind, F, dep, mu, hand=None): return dict(set=kind, F=F, dep=dep, mu=mu, hand=[float(x) for x in (hand or law(F))])
def style(): return R.choices(["none", "marks", "ids", "ids1"], [50, 15, 25, 10])[0]
def money_for(P, who, child, ben=.5, sup=.5):
    if may(ben): P[who]["benefits"] = pick(MONEY); P[who]["benefits_for"] = child if may(.5) else None
    if may(sup): P[who]["support"], P[who]["support_for"] = pick(MONEY), [child]
def birthday_home():
    """The only child turns 18, or 19 in high school, in April."""
    st = may(.5); a = R.randint(35, 58); day = R.choices([1, 2, 13, 17, 30], [1, 2, 2, 3, 2])[0]
    P = dict(parent=p(a, ssi=may(.6), wages=pick(WAGE) if may(.15) else 0))
    kid = p(19 if st else 18, student=st, march=18 if st else 17, day=day, parents=["parent"], ssi=may(.12), wages=pick(WAGE) if st and may(.15) else 0)
    kind = R.choices(["alone", "partner", "mate", "gran", "grown", "twin"], [35, 25, 15, 8, 12, 5])[0]
    if kind in ("partner", "mate"):
        P["partner"] = p(R.randint(33, 60) if kind == "partner" else R.randint(19, 60), ssi=may(.3), wages=pick(WAGE) if may(.15) else 0)
        if kind == "partner": kid["parents"] = ["parent", "partner"]
        if may(.35): P["partner"]["benefits"] = pick(MONEY)
    P["child0"] = kid
    if kind == "gran": P["parent"]["parents"] = ["grandmother"]; P = dict(grandmother=p(a + R.randint(16, 28), wages=pick(WAGE) if may(.3) else 0), **P)
    if kind == "grown": P["grown"] = p(R.randint(19, 21) if may(.7) else 22, ssi=may(.6), parents=["parent"], support=pick(MONEY) if may(.3) else 0); P["grown"]["support_for"] = ["grown"] if P["grown"]["support"] else None
    if kind == "twin": P["twin"] = dict(kid, ssi=may(.5))
    money_for(P, "parent", "child0", .45 if P["parent"]["ssi"] else .1, .25)
    if may(.4): P["child0"]["support"], P["child0"]["support_for"] = pick(MONEY), ["child0"]
    n = list(P); other = [x for x in ("partner", "grandmother", "grown") if x in P]
    ret = [n] if may(.5) or not other else [[x for x in n if x != other[0]], [other[0]]]
    return fam("birthday-only:" + kind, P, ret, style())
def teen_home():
    """A student of 16 to 18 who is a parent, with wages, beside the other parent, a sister or the own mother."""
    t = pick([16, 17, 18, 18, 18]); k = R.choices(["partner", "sister", "mother", "alone"], [60, 12, 20, 8])[0]
    S = p(t, student=True, wages=pick(WAGE) if may(.75) else 0, support=0)
    P = dict(student=S, child0=p(R.randint(0, t - 14), parents=["student"], ssi=may(.5), support=pick(MONEY) if may(.4) else 0)); P["child0"]["support_for"] = ["child0"] if P["child0"]["support"] else None
    if k == "partner": P = dict(partner=p(t + R.randint(0, 20) if may(.4) else t + R.randint(1, 10), wages=pick(WAGE) if may(.15) else 0, benefits=pick(MONEY) if may(.15) else 0, ssi=may(.1)), **P); P["child0"]["parents"] = ["partner", "student"]
    if k == "sister": P = dict(sister=p(t + R.randint(4, 11)), **P)
    if k == "mother": P = dict(grandmother=p(t + R.randint(16, 30), wages=pick(WAGE) if may(.2) else 0), **P); S["parents"] = ["grandmother"]
    n = list(P); return fam("teen:" + k, P, [n] if may(.6) or len(n) < 3 else [[n[0], "child0"], ["student"]] if may(.7) else [[n[0]], ["student", "child0"]], pick(["marks", "ids", "none", "ids"]))
def unit_home():
    """One home in several SPM units."""
    a = R.randint(26, 50); P = dict(parent=p(a, ssi=may(.25), wages=pick(WAGE) if may(.25) else 0, benefits=pick(MONEY) if may(.15) else 0))
    two = may(.35); mate = not two and may(.25)
    if two or mate: P["partner"] = p(R.randint(22, 55) if mate else a + R.randint(-4, 8), ssi=may(.15), wages=pick(WAGE) if may(.2) else 0)
    for i in range(1 + may(.3)): P[f"child{i}"] = p(R.randint(0, min(a - 17, 16)), ssi=may(.55), parents=["parent", "partner"] if two else ["parent"], support=pick(MONEY) if may(.25) else 0); P[f"child{i}"]["support_for"] = [f"child{i}"] if P[f"child{i}"]["support"] else None
    if may(.2): P["parent"]["support"], P["parent"]["support_for"] = pick(MONEY), ["child0"]
    F = fam("units", P, [list(P)], pick(["ids", "ids", "none"])); rest = [n for n in P if n != "child0"]
    F["units"] = [["child0"], rest] if may(.6) else [[n] for n in P]
    F["rent"] = R.choices(["parent", "child0", ""], [45, 20, 35])[0]; return F
def split_items():
    for h in split.homes():
        if h["kind"] == "split":
            F = fam("own unit", dict(parent=p(h["age"], ssi=h["ssi"], wages=h["wages"], benefits=h["benefits"]), child=p(h["child"], ssi=h["child_ssi"], support=h["support"], support_for=["child"] if h["support"] else None, parents=["parent"])), [["parent", "child"]], "ids" if h["link"] == "id" else "none")
            F["units"] = [["parent"], ["child"]]; F["rent"] = {"none": "", "child": "child", "parent": "parent"}[h["rent"]]
            yield item("child in own SPM unit, " + ("parent id" if h["link"] == "id" else "no parent id"), F, False, True, [h["amounts"][3]])
        else:
            s = p(19, student=True, parents=["parent"], wages=h["her_wages"], benefits=h["her_benefits"])
            if h["turns"]: s.update(march=18, day=h["turns"])
            F = fam("pregnant", dict(parent=p(h["age"], wages=h["wages"], benefits=h["benefits"]), child=p(h["child"], parents=["parent"], support=h["support"], support_for=["child"] if h["support"] else None), student=s), [["parent", "child", "student"]] if h["entry"] != "nothing" else [["parent", "child"], ["student"]], "ids" if h["entry"] == "ids" else "none")
            F["extra"] = {"student": {"is_pregnant": {"2026": True}, "current_pregnancy_month": {"2026-04": h["month"]}, **({"fl_tca_has_verified_pregnancy_work_restriction": {"2026-04": True}} if h["order"] else {})}}
            yield item("pregnant student of 19, " + ("this month counts" if h["month"] >= (7 if h["order"] else 9) else "doesn't qualify yet"), F, h["entry"] == "return", True, [h["amounts"][3]])
def draw(wide=4000, birthday=3000, teen=1500, units=2500):
    out = []
    for F in json.load(gzip.open(HERE / "families.json.gz", "rt")):
        if "title" not in F and plausible(F): out.append(item("5,194 families", F, *ctx(F), F["hand"]))
    for s in (11485, 2, 3):
        for F, dep, mu in cellsb.gen(s, wide): out.append(item("wider", F, dep, mu))
    for s in (5000, 5001):
        for F, dep, mu in cellsb.gen(s, wide):
            P = F["people"]
            for n, q in P.items():
                kids = [c for c in P if n in P[c]["parents"] and P[c]["age"] < 18]
                if q["benefits"] and not q["benefits_for"] and kids and may(.4): q["benefits_for"] = pick(kids)
            out.append(item("wider, 40% of the parents' benefits for a child", F, dep, mu))
    for name, make_one, n in (("only child's birthday month", birthday_home, birthday), ("student parent of 16 to 18", teen_home, teen), ("several SPM units", unit_home, units)):
        k = 0
        while k < n:
            F = make_one()
            if plausible(F): out.append(item(name, F, may(.4), True)); k += 1
    out += split_items(); return out
def inputs(F, k, dep):
    """The entries of one home, as in families.entries."""
    P = F["people"]; ids = {n: i + 1 for i, n in enumerate(P)}; rent = F["rent"] if "rent" in F else max(P, key=lambda n: P[n]["age"]); out = {}
    for n, q in P.items():
        e = {"age": {"2026": q["age"] if q["march"] is None else q["march"]}}
        if n == rent: e["pre_subsidy_rent"] = {"2026": 9600}
        if q["student"]: e["is_in_secondary_school"] = {"2026": True}; e["is_full_time_student"] = {"2026": True}
        elif q["march"] is not None and q["march"] <= 17: e["is_full_time_student"] = {"2026": False}
        if q["ssi"]: e["ssi"] = {"2026-04": 400}
        for key, var in (("wages", "employment_income_before_lsr"), ("benefits", "survivor_benefits"), ("support", "child_support_received")):
            if q[key]: e[var] = {"2026": round(q[key] * 12, 2)}
        if q["march"] is not None: e["monthly_age"] = {"2026-03": q["march"], "2026-04": q["age"]}; e["social_security_birth_day"] = {"2026": q["day"]}
        if q["disabled"]: e["is_permanently_and_totally_disabled"] = {"2026": True}
        own = sum(n in x["parents"] for x in P.values()); style = F["entry"]
        if own and (style == "marks" or style == "mark:" + n): e["own_children_in_household"] = {"2026": own}
        if style.startswith("ids"):
            only = style[4:].split("+") if ":" in style else None; e["person_id"] = {"2026": ids[n]}
            if only is None or n in only:
                for s, x in enumerate((q["parents"][:1] if style == "ids1" else q["parents"])[:2]): e[f"parent_{s + 1}_id"] = {"2026": ids[x]}
        if dep:
            unit = next(r for r in F["returns"] if n in r); d = F["dep"] if F["dep"] is not None else [m for m in unit[1:] if m != P[unit[0]]["spouse"]]
            e["is_tax_unit_dependent"] = {"2026": n in d}
        e.update(F.get("extra", {}).get(n, {})); out[f"f{k}_{n}"] = e
    return out
def situation(rows, mu, dep):
    people, m, t, s, h = {}, {}, {}, {}, {}
    for k, F in rows:
        name = lambda n: f"f{k}_{n}"; P = F["people"]; people.update(inputs(F, k, dep)); done = set()
        for n in P:
            if n in done: continue
            pair = [n] + ([P[n]["spouse"]] if P[n]["spouse"] else []); done |= set(pair); m[f"m{k}_{n}"] = {"members": [name(x) for x in pair]}
        for j, r in enumerate(F["returns"]): t[f"t{k}_{j}"] = {"members": [name(x) for x in r]}
        for j, r in enumerate(F.get("units") or [list(P)]): s[f"s{k}_{j}"] = {"members": [name(x) for x in r]}
        h[f"h{k}"] = {"members": [name(x) for x in P], "state_code": {"2026": "FL"}}
    return {"people": people, **({"marital_units": m} if mu else {}), "tax_units": t, "spm_units": s, "households": h}
if __name__ == "__main__":
    import collections
    H = draw(40, 40, 40, 40); print(len(H), collections.Counter(x["set"] for x in H))
