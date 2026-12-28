"""Made-up homes for five child care programs in 2026: a true family, what of it is entered, and the amount by law worked out here from the rules, without the model.
homes.py SEED OUT.json OLD|NEW : OLD leaves out the entries that the starting commit doesn't know."""
import json, math, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SEED, OUT, SIDE = int(sys.argv[1]), sys.argv[2], sys.argv[3]
Y = "2026"
NEW = {"ct_c4k_special_needs_supplement_approved", "nm_ccap_placement_type", "oh_ccap_employment_pay_frequency", "wa_wccc_school_start_month"}
MONTHS = [f"2026-{m:02d}" for m in range(1, 13)]


class Sit:
    def __init__(self, state, county=None):
        self.people, self.g, self.state, self.county, self.rows = {}, {k: {} for k in ("tax_units", "spm_units", "households", "marital_units", "families")}, state, county, []

    def add(self, people, returns, unit, law, kind, couples=None):
        n = len(self.rows)
        for name, a in people.items():
            self.people[f"{name}_{n}"] = {k: (v if isinstance(v, dict) else {Y: v}) for k, v in a.items() if SIDE == "NEW" or k not in NEW}
        ids = [f"{x}_{n}" for x in people]
        for j, r in enumerate(returns):
            self.g["tax_units"][f"t{n}_{j}"] = {"members": [f"{x}_{n}" for x in r]}
        for j, r in enumerate(couples or [[x] for x in people]):
            self.g["marital_units"][f"m{n}_{j}"] = {"members": [f"{x}_{n}" for x in r]}
        self.g["spm_units"][f"s{n}"] = {"members": ids, **{k: (v if isinstance(v, dict) else {Y: v}) for k, v in unit.items()}}
        self.g["families"][f"f{n}"] = {"members": ids}
        self.g["households"][f"h{n}"] = {"members": ids, "state_code": {Y: self.state}, **({"county_str": {Y: self.county}} if self.county else {})}
        self.rows.append((kind, law))

    def run(self, variable):
        from policyengine_us import Simulation
        s = Simulation(situation={"people": self.people, **self.g})
        got = [float(x) for x in s.calculate(variable, 2026)]
        assert len(got) == len(self.rows)
        return [dict(kind=k, law=round(l, 2), got=round(g, 2)) for (k, l), g in zip(self.rows, got)]


def ohio(r, n):
    S = Sit("OH", "FRANKLIN_COUNTY_OH")
    mult = {1.05: .07, 1.10: .0735, 1.15: .077, 1.20: .0805, 1.25: .084, 1.30: .0875, 2.05: .09}
    def rate(b):
        b = round(b, 2)
        if b >= 2.95: return .27
        if b >= 2.10: return round(.10 + (b - 2.10) / .05 * .01, 2)
        if b >= 2.05: return .09
        if b >= 1.30: return .0875
        return mult[b]
    ceil = lambda x: math.ceil(x - 1e-6)
    for _ in range(n):
        f = r.choice(["WEEKLY", "WEEKLY", "BIWEEKLY", "SEMIMONTHLY", None])
        checks = {"WEEKLY": 52, "BIWEEKLY": 26, "SEMIMONTHLY": 24, None: 12}[f]
        cents = int(r.uniform(22000, 62000) / checks * 100)
        if r.random() < .5: cents -= cents % 100
        support = r.choice([0, 0, r.randrange(20, 300)])
        enrolled = r.random() < .5
        month = {"WEEKLY": lambda d: d * 43 // 10, "BIWEEKLY": lambda d: d * 215 // 100, "SEMIMONTHLY": lambda d: d * 2, None: lambda d: d}[f](cents // 100) + support
        law = 0
        for m in range(1, 13):
            g = (21150 if m < 10 else 21640) / 12
            if month > ceil(g * (3 if enrolled else 1.45)): continue
            if month <= ceil(g): copay = 0
            else:
                b = next(k * .05 for k in range(21, 61) if month <= ceil(g * k * .05))
                copay = math.floor(ceil(g * b) * rate(b) + .5 + 1e-9)
            law += max(800 - copay, 0)
        told = f is not None and r.random() < .5
        p = {"age": 30, "weekly_hours_worked_before_lsr": 40, "employment_income": cents * checks / 100, "child_support_received": support * 12, "is_tax_unit_dependent": False}
        if told: p["oh_ccap_employment_pay_frequency"] = f
        S.add({"parent": p, "child": {"age": 2, "is_tax_unit_dependent": True, "childcare_hours_per_week": 40, "pre_subsidy_childcare_expenses": 9600}}, [["parent", "child"]], {"oh_ccap_enrolled": enrolled}, law,
              "monthly pay" if f is None else f"{f.lower()}, {'entered' if told else 'left out'}")
    return S.run("oh_child_care_subsidies")


def connecticut(r, n):
    S = Sit("CT", "NEW_LONDON_COUNTY_CT")
    for _ in range(n):
        kind, age, hours, base, bonus = r.choice([("CENTER", 1, 55, 424, .25), ("CENTER", 4, 40, 253, .25), ("FAMILY", 4, 40, 216, .125), ("RELATIVE", 1, 40, 268, 0)])
        disabled = r.random() < .5; approved = disabled and r.random() < .6
        accredited = bonus > 0 and r.random() < .3
        told = disabled and not approved and r.random() < .5; told_acc = accredited and r.random() < .7
        bill = r.randrange(6000, 50000)
        law = 12 * min(base * (1 + .25 * approved) * (1 + bonus * accredited) * 4.3, bill / 12)
        c = {"age": age, "is_tax_unit_dependent": True, "is_disabled": disabled, "childcare_hours_per_week": hours, "ct_c4k_provider_type": kind}
        if told_acc: c["ct_c4k_provider_accredited"] = True
        if told: c["ct_c4k_special_needs_supplement_approved"] = False
        else: c["ct_c4k_special_needs_supplement_approved"] = True
        k = ("no disability" if not disabled else "approved" if approved else "not approved, " + ("entered" if told else "left out")) + ("" if not accredited else ", accredited " + ("entered" if told_acc else "left out"))
        S.add({"parent": {"age": 30, "is_tax_unit_dependent": False}, "child": c}, [["parent", "child"]], {"spm_unit_pre_subsidy_childcare_expenses": bill}, law, k)
    return S.run("ct_child_care_subsidies")


def new_mexico(r, n):
    S = Sit("NM"); J = json.load(open(os.path.join(HERE, "nm_tables.json")))
    ST = ["TWO_STAR", "TWO_PLUS_STAR", "THREE_STAR", "FOUR_STAR", "FIVE_STAR"]
    for _ in range(n):
        kids, cap, kinds = {}, [0, 0], []
        for j in range(r.choice([1, 1, 2])):
            age = r.choice([0, 2, 3, 4, 7, 9]); g = 0 if age < 2 else 1 if age == 2 else 2 if age < 5 else 3
            h = r.choice([r.randrange(1, 46), round(r.uniform(5, 45), 2)]); prov = r.choice(["center", "group_home", "family_home", "registered_home"]); star = 0 if prov == "registered_home" else r.randrange(5)
            head_start = age in (3, 4) and r.random() < .3; prek = age == 4 and not head_start and r.random() < .3
            full = math.floor(h + .5) >= 29
            wrap = not full and h >= 8 and (head_start or prek or (age >= 5 and r.random() < .8))
            col = "full" if full else "wrap" if wrap else "part"
            for q, side in ((0, "A"), (1, "B")): cap[q] += J[side][f"{prov}|{star}"][col][g]
            told = not full and r.random() < .3; told_hs = head_start and r.random() < .6
            c = {"age": age, "is_tax_unit_dependent": True, "childcare_hours_per_week": h, "nm_ccap_provider_type": prov.upper(), "nm_ccap_focus_level": ST[star]}
            if told: c["nm_ccap_placement_type"] = "WRAP_AROUND" if wrap else "PART_TIME"
            if told_hs: c["is_enrolled_in_head_start"] = True
            kids[f"child{j}"] = c
            kinds.append(col + (", placement entered" if told else ", Head Start entered" if told_hs and wrap else "" if full else ", nothing entered") + ("" if full or told or told_hs else f" ({['infant','toddler','preschool','school age'][g]})"))
        bill = r.choice([r.randrange(3000, 40000), 60000])
        law = 9 * min(cap[0], bill / 12) + 3 * min(cap[1], bill / 12)
        S.add({"parent": {"age": 30, "employment_income": 24000, "weekly_hours_worked": 40, "is_tax_unit_dependent": False}, **kids}, [["parent", *kids]], {"spm_unit_pre_subsidy_childcare_expenses": bill}, law, kinds[0] if len(kinds) == 1 else "two children")
    return S.run("nm_child_care_subsidies")


def washington(r, n):
    S = Sit("WA", "ADAMS_COUNTY_WA")
    C = {"PRESCHOOL": [(53.18, 26.59)] * 12, "SCHOOL": [(53.36, 26.68)] * 6 + [(46.59, 23.30)] * 6}; F = {"PRESCHOOL": (51.14, 25.57), "SCHOOL": (60, 30, 45)}
    def copay(income, m, kept):
        if m < 10 or kept:
            x = income * 12 / (139313 * .68); return 0 if x <= .2 + 1e-12 else 65 if x <= .36 else 90 if x <= .5 + 1e-12 else 165 if x <= .6 else 215
        x = income * 12 / (146816 * .68); return 0 if x < .25 else 104 if x < .35 else 160 if x < .45 else 225 if x < .55 else 297
    for _ in range(n):
        first = r.randrange(1000, 4700); later = r.choice([first, first, min(4700, first + r.randrange(100, 1500)), max(900, first - r.randrange(100, 1500))])
        yes = r.random() < .5; told_yes = yes and r.random() < .8
        hours = r.choice([15, 18, 20, 24, 30, 35, 40, 40, 40]); short = hours * 52 / 12 < 110; told_hours = r.random() < .6
        age = r.choice([4, 4, 5, 8]); place = r.choice(["CENTER", "FAMILY_HOME"])
        day = r.choice(["FULL_DAY", "HALF_DAY"] if age < 6 or place == "CENTER" else ["FULL_DAY", "PARTIAL_DAY"])
        days = r.randrange(6, 23); told_days = r.random() < .5
        start = 202609 if age == 5 and r.random() < .5 else None; told_start = start and r.random() < .7; in_school = age > 5 or (age == 5 and not start)
        bill = r.randrange(300, 2000); law = 0; low = 999
        for m in range(1, 13):
            income = first if m < 10 else later; school = in_school or (start and m >= 9); g = "SCHOOL" if school else "PRESCHOOL"
            fee = copay(income, m, yes)
            if yes and m >= 9: low = min(low, fee); fee = low
            if place == "CENTER":
                full, half = C[g][m - 1]
                cap = (full if day == "FULL_DAY" else half) * days if short else (46 * half if school and m in (6, 7, 8) else 23 * full) if day == "FULL_DAY" else 30 * half
            else:
                t = F[g]; rate = t[0] if day == "FULL_DAY" else t[1] if day == "HALF_DAY" else t[2]
                cap = rate * days if short else rate * 22 if day != "PARTIAL_DAY" else (22 * 60 if m in (7, 8) else 17 * 45 + 5 * 60)
            law += max(min(bill - fee, cap), 0)
        inc = {k: (first if i < 9 else later) for i, k in enumerate(MONTHS)}
        p = {"age": 30, "employment_income": first * 12, "is_tax_unit_dependent": False}
        if told_hours: p["weekly_hours_worked_before_lsr"] = hours
        c = {"age": age, "is_tax_unit_dependent": True, "wa_wccc_provider_type": place, "wa_wccc_day_type": day}
        if told_days: c["childcare_attending_days_per_month"] = days
        if told_start: c["wa_wccc_school_start_month"] = 202609
        S.add({"parent": p, "child": c}, [["parent", "child"]], {"spm_unit_pre_subsidy_childcare_expenses": bill * 12, "wa_wccc_countable_income": inc, "wa_wccc_authorized_before_october_2026": {k: told_yes for k in MONTHS}, "snap": 0}, law,
              ("below 110 hours, " + ("" if told_hours else "hours left out") + (("days entered" if told_days else "days left out") if told_hours else "") if short else "110 hours or more") + (", yes" if told_yes else ", yes left out" if yes else "") + (", school from September " + ("entered" if told_start else "left out") if start else ""))
    return S.run("wa_child_care_subsidies")


def dc(r, n):
    S = Sit("DC")
    for _ in range(n):
        kind = r.choice(["couple", "couple", "spouses", "friend", "alone", "grandparent claims", "grandparent beside", "sibling"])
        def activity(told=True):
            a = r.choice(["work", "work", "none", "none", "part-time study", "job and loss", "TANF", "benefits"]); return a
        acts = {"work": {"employment_income": r.randrange(4000, 15000)}, "none": {}, "part-time study": {"is_part_time_college_student": True}, "job and loss": {"employment_income": 3500, "self_employment_income": -4500}, "TANF": {}, "benefits": {"dc_ccsp_receives_unemployment_insurance": {k: i < 3 for i, k in enumerate(MONTHS)}}}
        a1, a2 = r.choice(["work", "work", "job and loss", "part-time study", "TANF", "benefits", "none"]), r.choice(["work", "none", "none", "part-time study"])
        adult = lambda i, age, a, **k: {"age": age, "person_id": i, "is_tax_unit_dependent": False, **acts[a], **k}
        toddler = {"age": 1, "person_id": 3, "is_tax_unit_dependent": True, "childcare_attending_days_per_month": 10, "dc_ccsp_childcare_provider_category": "CHILD_CENTER", "dc_ccsp_schedule_type": "FULL_TIME_TRADITIONAL", "dc_ccsp_child_in_approved_period": {k: 0 < i for i, k in enumerate(MONTHS)}}
        tanf = "TANF" in ((a1, a2) if kind in ("couple", "spouses") else (a1,)); ok = lambda a: a != "none" or tanf
        named = r.choice([0, 1, 1, 2]); counts = r.choice([0, 1, 2, 3]); two = r.random() < .5
        ids = lambda one, both: {} if named == 0 else {"parent_1_id": one} if named == 1 or both is None else {"parent_1_id": one, "parent_2_id": both}
        label = f"{kind}, ids {named}"
        couples = None
        if kind in ("couple", "spouses"):
            p1, p2 = adult(1, 32, a1), adult(2, 30, a2)
            if counts & 1: p1["own_children_in_household"] = 1
            if counts & 2: p2["own_children_in_household"] = 1
            people = {"one": p1, "two": p2, "toddler": {**toddler, **ids(1, 2)}}; ret = [["one", "toddler"], ["two"]] if two else [["one", "two", "toddler"]]
            if kind == "spouses": couples = [["one", "two"], ["toddler"]]
            law = ok(a1) and ok(a2); label += f", {'two returns' if two else 'one return'}" + (", second parent not shown" if kind == "couple" and two and named == 1 and not counts & 2 else "")
        elif kind == "friend":
            people = {"one": adult(1, 32, a1), "friend": adult(2, 45, "none"), "toddler": {**toddler, "parent_1_id": 1}}; ret = [["one", "toddler"], ["friend"]]; law = ok(a1)
        elif kind == "alone":
            people = {"one": adult(1, 32, a1), "toddler": {**toddler, **ids(1, None)}}; ret = [["one", "toddler"]]; law = ok(a1)
        elif kind == "grandparent claims":
            age = r.choice([19, 20, 24]); people = {"grand": {**adult(2, 50, "none"), "employment_income": 16000}, "one": {**adult(1, age, a1), "is_tax_unit_dependent": True}, "toddler": {**toddler, "parent_1_id": 1}}; ret = [["grand", "one", "toddler"]]; law = ok(a1) or age == 19; label += ", parent of 19" if age == 19 else ""
        elif kind == "grandparent beside":
            people = {"grand": {**adult(2, 55, "none"), "own_children_in_household": 1}, "one": {**adult(1, 27, a1), "own_children_in_household": 1}, "toddler": {**toddler, "parent_1_id": 1}}; ret = [["grand"], ["one", "toddler"]]; law = ok(a1)
        else:
            people = {"grand": {**adult(2, 50, "none"), "employment_income": 30000}, "daughter": {**adult(1, 25, "none"), "is_tax_unit_dependent": True}, "child": {**toddler, "age": 8, "parent_1_id": 2}, "infant": {"age": 0, "person_id": 4, "is_tax_unit_dependent": True, "parent_1_id": 1}}; ret = [["grand", "daughter", "child", "infant"]]; law = True
        S.add(people, ret, {"spm_unit_pre_subsidy_childcare_expenses": 36000, "is_tanf_enrolled": {k: tanf for k in MONTHS}}, (4408.8 if kind == "sibling" else 11838) * law, label, couples)
    return S.run("dc_child_care_subsidies")


def examples_washington(r, n):
    S = Sit("WA", "ADAMS_COUNTY_WA")
    def home(label, law, bill, p=None, c=None, pay=None, yes=False):
        inc = {k: (pay[0] if i < 9 else pay[1]) if pay else 1000 for i, k in enumerate(MONTHS)}
        S.add({"parent": {"age": 30, "employment_income": 12000, "is_tax_unit_dependent": False, **(p or {})}, "child": {"age": 4, "is_tax_unit_dependent": True, "wa_wccc_provider_type": "CENTER", **(c or {})}}, [["parent", "child"]],
              {"spm_unit_pre_subsidy_childcare_expenses": bill, "snap": 0, "wa_wccc_countable_income": inc, "wa_wccc_authorized_before_october_2026": {k: yes for k in MONTHS}}, law, label)
    h20 = {"weekly_hours_worked_before_lsr": 20}; half = {"wa_wccc_day_type": "HALF_DAY"}
    home("pay 3,600 to 4,050, yes", 9720, 10800, pay=(3600, 4050), yes=True); home("pay 2,000 to 4,800, yes", 10020, 10800, pay=(2000, 4800), yes=True); home("pay 4,050 to 2,860, yes", 9045, 10800, pay=(4050, 2860), yes=True)
    home("one dollar above 50%", 7158.84, 9318.84, c=half, pay=(47367.42 / 12, 47367.42 / 12))
    home("half days, 20 hours", 7338.84, 60000, h20, half); home("half days, 20 hours, 10 days", 3190.80, 60000, h20, {**half, "childcare_attending_days_per_month": 10})
    home("partial days in a family home, 20 hours", 11880, 60000, h20, {"age": 8, "wa_wccc_provider_type": "FAMILY_HOME", "wa_wccc_day_type": "PARTIAL_DAY"})
    home("kindergarten from September, family home", 14280.64, 60000, c={"age": 5, "wa_wccc_provider_type": "FAMILY_HOME", "wa_wccc_school_start_month": 202609}); home("kindergarten from September, center", 14071.40, 60000, c={"age": 5, "wa_wccc_school_start_month": 202609})
    return S.run("wa_child_care_subsidies")


def examples_washington_edges(r, n):
    S = Sit("WA", "ADAMS_COUNTY_WA")  # yearly wages at and a cent below the edges of October 2026; $1,000 bill a month
    for size, wages, first, later in ((3, 67828.99, 165, 225), (3, 67829.00, 165, 297), (4, 80748.79, 165, 225), (4, 80748.80, 165, 297), (5, 76637.95, 90, 160), (5, 76637.96, 90, 225), (6, 67828.99, 90, 104), (6, 67829.00, 90, 160), (7, 49550.39, 65, 0), (7, 49550.40, 65, 104)):
        more = {f"older{j}": {"age": 14, "is_tax_unit_dependent": True} for j in range(size - 2)}
        S.add({"parent": {"age": 30, "employment_income": wages, "is_tax_unit_dependent": False}, "child": {"age": 4, "is_tax_unit_dependent": True, "wa_wccc_provider_type": "CENTER"}, **more}, [["parent", "child", *more]],
              {"spm_unit_pre_subsidy_childcare_expenses": 12000, "snap": 0}, 9 * (1000 - first) + 3 * (1000 - later), f"family of {size}, {wages:,.2f}")
    return S.run("wa_child_care_subsidies")


def examples_connecticut(r, n):
    S = Sit("CT", "NEW_LONDON_COUNTY_CT")
    def home(label, law, **c):
        S.add({"parent": {"age": 30, "is_tax_unit_dependent": False}, "child": {"is_tax_unit_dependent": True, "is_disabled": False, "childcare_hours_per_week": 40, "ct_c4k_provider_type": "CENTER", "age": 4, "ct_c4k_special_needs_supplement_approved": True, **c}}, [["parent", "child"]], {"spm_unit_pre_subsidy_childcare_expenses": 60000}, law, label)
    infant = {"age": 1, "is_disabled": True, "childcare_hours_per_week": 55}
    home("infant, not approved, entered", 21878.40, **{**infant, "ct_c4k_special_needs_supplement_approved": False}); home("infant, approved", 27348, **infant); home("infant, approved, accredited center", 34185, **infant, ct_c4k_provider_accredited=True)
    home("preschooler, accredited center", 16318.50, ct_c4k_provider_accredited=True); home("preschooler, accredited family home", 12538.80, ct_c4k_provider_type="FAMILY", ct_c4k_provider_accredited=True); home("preschooler, center", 13054.80)
    return S.run("ct_child_care_subsidies")


r = random.Random(SEED); N = 300
json.dump({f.__name__: f(random.Random(SEED + i), N) for i, f in enumerate((washington, connecticut, dc, new_mexico, ohio, examples_washington, examples_washington_edges, examples_connecticut))}, open(OUT, "w"))
