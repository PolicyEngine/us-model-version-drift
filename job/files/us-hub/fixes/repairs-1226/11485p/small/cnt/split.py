"""split.py: invented homes for steps 1 and 2, with the amounts of main, the commit before, the new commit (plain copy) and the rules (by hand).
Step 1: a child in an SPM unit of its own. Step 2: a pregnant student of 19 with a parent and a younger child. April 2026."""
import sys; sys.dont_write_bytecode = True; sys.path.insert(0, ".")
import collections, json, pathlib, random
STD = {1: {1: 180, 2: 241, 3: 303}, 3: {1: 95, 2: 158, 3: 198}}
R = random.Random(20261226); MONEY = [50, 80, 100, 150, 200, 231, 240, 290, 300, 310]; WAGE = [150, 200, 250, 300, 420, 510, 700]
may = lambda x: R.random() < x
def pay(size, tier, wages, unearned):
    """Florida's grant: $90 for each worker, $200 and half of the rest if what is left is below the standard, whole dollars, at least $10."""
    if not size: return 0
    s = STD[tier][size]; after = [max(w - 90, 0) for w in wages]
    if round(sum(after) + unearned - s, 2) < 0: after = [max(a - 110, 0) / 2 for a in after]
    left = s - sum(after) - unearned; left = int(left + 1e-6) if left > 0 else 0
    return left if left >= 10 else 0
def split_home():
    a = R.randint(24, 52); c = R.randint(0, min(a - 16, 17)); ssi = may(.5)
    return dict(kind="split", age=a, child=c, ssi=ssi, child_ssi=may(.12), wages=R.choice(WAGE) if may(.25) else 0, benefits=R.choice(MONEY) if may(.25) else 0,
                support=R.choice(MONEY) if may(.35) else 0, rent="none" if may(.4) else "child" if may(.4) else "parent", link=R.choices(["id", "no id"], [75, 25])[0])
def split_amounts(h):
    t = 1 if h["rent"] == "child" else 3
    main = pay(1, t, [], h["support"])
    alive = not h["child_ssi"]
    new = pay(1, t, [], h["support"]) if h["link"] == "id" and alive else 0
    group = [x for x, on_ssi in (("parent", h["ssi"]), ("child", h["child_ssi"])) if not on_ssi]
    law = pay(len(group), 1 if h["rent"] != "none" else 3, [h["wages"]] if "parent" in group else [], (h["benefits"] if "parent" in group else 0) + (h["support"] if "child" in group else 0))
    return main, 0, new, law
def pregnant_home():
    return dict(kind="pregnant", age=R.randint(38, 52), child=R.randint(0, 12), month=R.choice([1, 3, 5, 6, 7, 7, 8, 8, 9, 9, 9, 9, 9, 9]), order=may(.35), turns=R.choice([None, 1, 1, 13]),
                wages=R.choice(WAGE) if may(.25) else 0, benefits=R.choice(MONEY) if may(.3) else 0, her_wages=R.choice(WAGE) if may(.15) else 0, her_benefits=R.choice(MONEY) if may(.25) else 0,
                support=R.choice(MONEY) if may(.25) else 0, entry=R.choice(["ids", "ids", "return", "nothing"]))
def pregnant_amounts(h):
    q = h["month"] >= (7 if h["order"] else 9)
    young = h["turns"] == 13  # turns 19 on April 13: a child through April
    both = pay(3, 1, [h["wages"]], h["benefits"] + h["her_benefits"] + h["support"]); alone = pay(2, 1, [h["wages"]], h["benefits"] + h["support"])
    main = both  # main leaves nobody out and leaves out her wages
    shown = h["entry"] == "ids" or h["entry"] == "return" and 19 - h["child"] >= 0 and 19 - h["child"] < 13 and h["age"] - 19 >= 18
    yearly = 18 if h["turns"] else 19
    if h["entry"] == "return": shown = yearly - h["child"] < 13 and h["age"] - yearly >= 18
    before = both if young or not shown else alone
    new = both if young or not shown or q else alone
    if young: law = both
    elif q: law = pay(3, 1, [h["wages"], h["her_wages"]], h["benefits"] + h["her_benefits"] + h["support"])  # she is in the group for herself, so her wages count
    else: law = alone
    return main, before, new, law
def homes():
    out = [split_home() for _ in range(1300)] + [pregnant_home() for _ in range(1300)]
    return [dict(h, amounts=list(map(float, (split_amounts if h["kind"] == "split" else pregnant_amounts)(h)))) for h in out]
def yml(H, col, months=("2026-04",)):
    text = []
    for kind in ("split", "pregnant"):
        people, tax, spm, house, want = [], [], [], [], []
        for k, h in enumerate(H):
            if h["kind"] != kind: continue
            g = f"{kind[0]}{k}"; money = lambda **v: "".join(f", {n}: {{2026: {x * 12}}}" for n, x in v.items() if x)
            if kind == "split":
                ids = [", person_id: {2026: 1}", ", person_id: {2026: 2}" + (", parent_1_id: {2026: 1}" if h["link"] == "id" else "")]
                people += [f"      {g}p: {{age: {{2026: {h['age']}}}{ids[0]}" + (", ssi: 400" if h["ssi"] else "") + (", pre_subsidy_rent: {2026: 9_600}" if h["rent"] == "parent" else "") + money(employment_income_before_lsr=h["wages"], survivor_benefits=h["benefits"]) + "}",
                           f"      {g}c: {{age: {{2026: {h['child']}}}{ids[1]}" + (", ssi: 400" if h["child_ssi"] else "") + (", pre_subsidy_rent: {2026: 9_600}" if h["rent"] == "child" else "") + money(child_support_received=h["support"]) + "}"]
                tax.append(f"      {g}: {{members: [{g}p, {g}c]}}"); house.append(f"      {g}: {{members: [{g}p, {g}c], state_code: {{2026: FL}}}}")
                spm += [f"      {g}p: {{members: [{g}p]}}", f"      {g}c: {{members: [{g}c]}}"]; want += [0, h["amounts"][col]]
            else:
                ids = [f", person_id: {{2026: {i}}}" + (", parent_1_id: {2026: 1}" if i > 1 else "") if h["entry"] == "ids" else "" for i in (1, 2, 3)]
                age = "age: {2026: 19}" if not h["turns"] else f"age: {{2026: 18}}, monthly_age: {{2026-03: 18, 2026-04: 19}}, social_security_birth_day: {{2026: {h['turns']}}}"
                dep = [f", is_tax_unit_dependent: {{2026: {x}}}" if h["entry"] == "return" else "" for x in ("false", "true", "true")]
                people += [f"      {g}p: {{age: {{2026: {h['age']}}}{ids[0]}{dep[0]}, pre_subsidy_rent: {{2026: 9_600}}" + money(employment_income_before_lsr=h["wages"], survivor_benefits=h["benefits"], child_support_received=h["support"] if h["entry"] == "nothing!" else 0) + "}",
                           f"      {g}c: {{age: {{2026: {h['child']}}}{ids[1]}{dep[1]}" + money(child_support_received=h["support"]) + "}",
                           f"      {g}s: {{{age}{ids[2]}{dep[2]}, is_in_secondary_school: {{2026: true}}, is_full_time_student: {{2026: true}}, is_pregnant: {{2026: true}}, current_pregnancy_month: {{2026-04: {h['month']}}}" + (", fl_tca_has_verified_pregnancy_work_restriction: {2026-04: true}" if h["order"] else "") + money(employment_income_before_lsr=h["her_wages"], survivor_benefits=h["her_benefits"]) + "}"]
                if h["entry"] == "nothing": tax += [f"      {g}: {{members: [{g}p, {g}c]}}", f"      {g}s: {{members: [{g}s]}}"]
                else: tax.append(f"      {g}: {{members: [{g}p, {g}c, {g}s]}}")
                m = f"members: [{g}p, {g}c, {g}s]"; spm.append(f"      {g}: {{{m}}}"); house.append(f"      {g}: {{{m}, state_code: {{2026: FL}}}}"); want.append(h["amounts"][col])
        text.append("\n".join([f"- name: Invented homes, {kind}", "  period: 2026-04", "  input:", "    people:", *people, "    tax_units:", *tax, "    spm_units:", *spm, "    households:", *house, "  output:", f"    fl_tca: [{', '.join(f'{w:g}' for w in want)}]", ""]))
    return "\n".join(text)
def table(H):
    for title, pick in (("split, parent id", lambda h: h["kind"] == "split" and h["link"] == "id"), ("split, no parent id", lambda h: h["kind"] == "split" and h["link"] != "id"),
                        ("pregnant, qualifies this month", lambda h: h["kind"] == "pregnant" and h["month"] >= (7 if h["order"] else 9)), ("pregnant, doesn't qualify yet", lambda h: h["kind"] == "pregnant" and h["month"] < (7 if h["order"] else 9))):
        rows = [h for h in H if pick(h)]; print("==", title, len(rows))
        for name, i in (("commit before", 1), ("new", 2)):
            T = collections.Counter(); far = []
            for h in rows:
                a, x, l = h["amounts"][0], h["amounts"][i], h["amounts"][3]
                T["both" if a == x == l else "only main" if a == l else "only now" if x == l else "neither"] += 1
                if abs(x - l) > abs(a - l): T["further than main"] += 1; far.append((abs(x - l) - abs(a - l), h))
            print("  ", name, dict(T), "largest a year further", round(max((f[0] for f in far), default=0) * 12)); 
            if name == "new" and far: print("      example", max(far, key=lambda f: f[0])[1])
if __name__ == "__main__":
    H = homes(); table(H); json.dump(H, open("split.json", "w")); pathlib.Path("split-new.yaml").write_text(yml(H, 2)); pathlib.Path("split-main.yaml").write_text(yml(H, 0)); pathlib.Path("split-before.yaml").write_text(yml(H, 1))
