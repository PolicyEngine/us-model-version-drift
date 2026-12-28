"""Massachusetts child care aid (CCFA): made-up families, a state of the code against amounts worked out here from the state's printed charts.
count.py STATE works one state out; count.py compare compares MAIN and NOW. The rules below use no amount of the package."""
import calendar, json, random, sys, time
from collections import Counter, defaultdict

SEED, TRUTHS, BIRTHS = 11453, 900, 300
YEARS, COUNTED = (2022, 2023, 2024, 2025, 2026, 2027), (2023, 2024, 2025, 2026)
W, N, M = "BERKSHIRE_COUNTY_MA", "ESSEX_COUNTY_MA", "SUFFOLK_COUNTY_MA"
CENTER, FAMILY, INFORMAL, HEAD = "CENTER_BASED_CARE", "FAMILY_CHILD_CARE", "INFORMAL_CHILD_CARE", "HEAD_START_PARTNER_AND_KINDERGARTEN"
PREV, BAND = "ma_ccfa_center_based_days_in_previous_age_group", "ma_ccfa_child_age_category"

# Printed daily rates by state fiscal year (July to June): infant, toddler, preschool, school age full day.
CENTERS = {
    2024: {W: (97.18, 75.48, 57.23, 48.96), N: (102.07, 84.70, 57.99, 50.62), M: (119.52, 108.46, 80.13, 52.03)},
    2025: {W: (105.00, 82.50, 58.09, 49.69), N: (110.25, 85.97, 59.09, 51.38), M: (121.31, 110.09, 81.33, 52.81)},
    2026: {W: (105.53, 82.91, 58.78, 49.94), N: (110.80, 86.96, 62.38, 51.64), M: (121.92, 110.64, 81.74, 53.07)},
}
FAMILIES = {   # under 2, 2 and over
    2024: {W: (58.45, 48.90), N: (58.45, 46.50), M: (87.66, 54.33)},
    2025: {W: (59.03, 49.39), N: (59.03, 49.15), M: (88.54, 56.16)},
    2026: {W: (59.33, 49.64), N: (59.94, 50.01), M: (88.98, 57.43)},
}
INFORMALS = {   # relative's home part day, full day; child's home part day, full day
    2024: (14.60, 24.33, 10.30, 17.16), 2025: (14.74, 24.57, 10.40, 17.33), 2026: (14.74, 24.57, 10.40, 17.33), 2027: (16.68, 27.80, 16.68, 27.80),
}
STARTS = (0, 15, 33, 60)   # months at which infant, toddler, preschool and school age begin


def fiscal(year, month):
    f = year + (month >= 7)
    return f if f >= 2024 else None   # no chart before July 2023


def band(months):
    return sum(months >= s for s in STARTS) - 1


def part_day(kid, year, month):
    limit = 6 if (year, month) < (2024, 7) else 5
    return kid["h"] is not None and 0 < kid["h"] <= limit


def cap_by_law(kid, county, year, month, reading=None):
    """The most the state pays for one child in a month. reading: (months of age at the month's end, paid days in the old placement)."""
    f, d = fiscal(year, month), kid["d"] or 0
    if f is None:
        return None
    months = round(kid["age"] * 12, 4)
    old_days = (kid.get("prev") or {}).get(month, 0)
    if reading:
        months, old_days = reading[month - 1]
    share = 0.6 if part_day(kid, year, month) else 1
    if kid["type"] == INFORMAL:
        r = INFORMALS[min(f, 2027)]
        return (r[0 if part_day(kid, year, month) else 1] if kid["relative"] else r[2 if part_day(kid, year, month) else 3]) * d
    g = min(f, 2026)   # the chart of July 8, 2026 repeats these rates
    if kid["type"] == FAMILY:
        return FAMILIES[g][county][int(months >= 24)] * share * d
    if kid["type"] == HEAD:
        return CENTERS[g][county][2] * share * d
    b, old = band(months), 0
    if b in (1, 2):
        old = min(max(old_days, 0), d)
    return share * ((d - old) * CENTERS[g][county][b] + old * CENTERS[g][county][b - 1 if old else b])


def child(age, type=CENTER, d=20, h=8, relative=False, prev=None, disabled=False, bands=None):
    return dict(kid=True, age=age, type=type, d=d, h=h, relative=relative, prev=prev, disabled=disabled, bands=bands)


def adult(age=35, wages=0, hours=0, student=False, **more):
    return dict(kid=False, age=age, wages=wages, hours=hours, student=student, **more)


def home(label, adults, kids, county=W, expenses=60000, tanf=False, enrolled=True, filers=None, couples=(), own=None, **more):
    people = adults + kids
    k = len(adults)
    filers = filers or [list(range(len(people)))]
    return dict(label=label, people=people, kids=list(range(k, len(people))), county=county, expenses=expenses, tanf=tanf, enrolled=enrolled, filers=filers, couples=[list(c) for c in couples], own=own or {}, **more)


def drawn():
    r = random.Random(SEED)
    homes = []
    for t in range(TRUTHS):
        whole_years = t % 3 == 0
        two = t % 3 == 1
        adults = []
        for _ in range(2 if two else 1):
            x = r.random()
            if x < 0.75:
                adults.append(adult(r.randint(20, 50), wages=r.randint(8000, 85000), hours=r.choice([20, 30, 40, 40])))
            elif x < 0.9:
                adults.append(adult(r.randint(18, 40), student=True))
            else:
                adults.append(adult(r.randint(20, 50)))
        kids = []
        for _ in range(r.choice([1, 1, 2, 2, 3])):
            months = r.randint(0, 59) if r.random() < 0.75 else r.randint(60, 155)
            x = r.random()
            type = CENTER if x < 0.5 else FAMILY if x < 0.7 else INFORMAL if x < 0.92 else HEAD
            kids.append(child(months // 12 if whole_years else months / 12, type, r.choice([4, 8, 10, 13, 18, 20, 21, 22, 22, None]), r.choice([3, 4, 5, 5.5, 6, 8, 9, 10, None]), r.random() < 0.5, disabled=r.random() < 0.08))
        common = dict(county=r.choice([W, N, M]), expenses=r.randint(1500, 26000) * len(kids), tanf=r.random() < 0.12, enrolled=r.random() < 0.5, truth=t)
        everybody = list(range(len(adults) + len(kids)))
        label = f"drawn {t}"
        if not two:
            homes.append(home(label, adults, kids, **common))
        elif r.random() < 0.5:
            homes.append(home(label + ", married", adults, kids, couples=[(0, 1)], **common))
        else:   # one true family, entered three ways
            two_returns = [[0, *everybody[2:]], [1]]
            homes.append(home(label + ", unmarried, one return", adults, kids, **common))
            homes.append(home(label + ", unmarried, two returns", adults, kids, filers=two_returns, **common))
            homes.append(home(label + ", unmarried, two returns, both counts", adults, kids, filers=two_returns, own={0: len(kids), 1: len(kids)}, **common))
    return homes


def births():
    """One child in a center who reaches 15 or 33 months on a drawn date of the year; the yearly age entered is the one reached."""
    r = random.Random(SEED + 1)
    out = []
    for n in range(BIRTHS):
        old = r.choice([0, 1])
        month = r.randint(1, 12)
        day_share = r.random()
        reading = []
        for m in range(1, 13):
            start = STARTS[old + 1] + (m - month)
            reading.append((max(start, 0), 0))
        d = r.choice([8, 13, 18, 20, 22])
        paid = max(1, min(d, round(d * day_share)))
        reading[month - 1] = (STARTS[old + 1], paid)
        # months before the age-up month hold the old band, months after it the new one
        bands = [("INFANT", "TODDLER", "PRESCHOOL")[old + (m >= month)] for m in range(1, 13)]
        for way in ("nothing more entered", "days entered", "days and band by month entered"):
            kid = child(STARTS[old + 1] / 12, d=d, prev={month: paid} if way != "nothing more entered" else None, bands=bands if way.endswith("by month entered") else None)
            out.append(home(f"birth date {n}", [adult(30, student=True)], [kid], county=r.choice([W, N, M]) if way == "nothing more entered" else out[-1]["county"], tanf=True, reading=reading, way=way, month=month))
    return out


def named():
    S = dict(student=True)
    T, P = 15 / 12, 33 / 12
    lone = lambda label, *kids, **k: home(label, [adult(30, **S)], list(kids), **k)
    out = []
    # the standing list
    out += [
        home("single person of 35, wages 30,000", [adult(35, 30000, 40)], [], expenses=0),
        home("couple, one earner, child of 15 months in a center", [adult(35, 45000, 40), adult(34)], [child(T)], couples=[(0, 1)]),
        home("couple, one earner and one student, child of 15 months in a center", [adult(35, 45000, 40), adult(34, **S)], [child(T)], couples=[(0, 1)]),
        home("couple, two earners, child of 33 months in a center", [adult(35, 30000, 40), adult(34, 25000, 30)], [child(P)], couples=[(0, 1)]),
        home("lone parent, wages 30,000, children of 15 months and 8 years in a center", [adult(35, 30000, 40)], [child(T), child(8)]),
        home("person of 70 with Social Security", [adult(70, retirement=18000)], [], expenses=0),
        home("person of 70 with Social Security, spouse of 60", [adult(70, retirement=18000), adult(60)], [], couples=[(0, 1)], expenses=0),
        home("disabled person without income (SSI)", [adult(40, ssi=True)], [], expenses=0),
        home("disabled parent without income (SSI), child of 33 months in a center", [adult(40, ssi=True, disabled=True)], [child(P)]),
        home("widow of 62 with a survivor's pension", [adult(62, survivors=15000)], [], expenses=0),
        home("widow of 62 with a survivor's pension, student, child of 4 with a relative part day", [adult(62, survivors=15000, student=True)], [child(4, INFORMAL, h=5, relative=True)]),
        home("lone parent, wages 24,000 this year and 36,000 the year before, child of 15 months in a center", [adult(35, 24000, 40, before=36000)], [child(T)]),
        home("parent, child of 33 months, grown child of 20 with an own return", [adult(45, 30000, 40), adult(20, 15000, 30)], [child(P)], filers=[[0, 2], [1]]),
        home("grandmother of 60 with wages of 30,000 and a grandchild of 15 months", [adult(60, 30000, 40)], [child(T)]),
    ]
    # the age limits, three regions
    for months in (0, 12, 14, 14.988, 15, 15.012, 16, 24, 32, 32.988, 33, 33.012, 34, 36, 59, 60):
        out.append(lone(f"center, {months} months", child(months / 12)))
    for county in (N, M):
        out += [lone(f"center, 15 months, {county}", child(T), county=county), lone(f"center, 33 months, {county}", child(P), county=county)]
    out += [lone("center, 15 months, part day (5 hours)", child(T, h=5)), lone("center, 33 months, part day (5 hours)", child(P, h=5)), lone("center, 15 months, hours left out", child(T, h=None)), lone("center, 15 months, days left out", child(T, d=None))]
    out += [lone(f"{t}, {m} months", child(m / 12, t)) for t in (FAMILY, HEAD, INFORMAL) for m in (15, 33)]
    out += [lone("center, 15 months, child with a disability", child(T, disabled=True))]
    # days in the previous placement
    each = lambda n: {m: n for m in range(1, 13)}
    for label, age in (("15", T), ("33", P)):
        out += [lone(f"center, {label} months, {n} of 20 days in the old placement, every month", child(age, prev=each(n))) for n in (0, 1, 10, 19, 20, 25, -3)]
        out += [lone(f"center, {label} months, 7 of 20 days in the old placement in March", child(age, prev={3: 7}))]
        out += [lone(f"center, {label} months, part day, 10 of 20 days in the old placement, every month", child(age, h=5, prev=each(10)))]
    out += [lone("center, 14 months, 10 days in the old placement", child(14 / 12, prev=each(10))), lone("center, 60 months, 10 days in the old placement", child(5, prev=each(10))), lone("family care, 15 months, 10 days in the old placement", child(T, FAMILY, prev=each(10))), lone("center, 15 months, no paid day, 10 in the old placement", child(T, d=None, prev=each(10)))]
    # informal care
    for rel in (False, True):
        for h in (None, 3, 5, 5.01, 6, 6.01, 8):
            out.append(lone(f"informal, {'relative' if rel else 'child'}'s home, {h} hours, 20 days", child(4, INFORMAL, h=h, relative=rel)))
        out.append(lone(f"informal, {'relative' if rel else 'child'}'s home, 5 hours, no paid day", child(4, INFORMAL, h=5, d=None, relative=rel)))
    out += [lone("informal, both homes, 5 hours, 22 days", child(2, INFORMAL, h=5, d=22), child(4, INFORMAL, h=5, d=22, relative=True)), lone("center, 4 years, relative's home entered by mistake, 5 hours", child(4, h=5, relative=True))]
    # price of care around the cap of 2026: 20 days of a toddler in Berkshire are 1,658.20 a month
    out += [lone(f"center, 15 months, care costs {c} a year", child(T), expenses=c) for c in (12000, 19898.28, 19898.40, 19898.52, 23000)]
    # who belongs to the family: unmarried parents of a child of 15 months, wages 30,000 and 20,000; a home share; a grandmother
    pair = lambda: [adult(30, 30000, 40), adult(31, 20000, 30)]
    apart = [[0, 2], [1]]
    out += [
        home("unmarried parents, one return", pair(), [child(T)]),
        home("unmarried parents, two returns, nothing more", pair(), [child(T)], filers=apart),
        home("unmarried parents, two returns, both with a child count", pair(), [child(T)], filers=apart, own={0: 1, 1: 1}),
        home("unmarried parents, two returns, one child count", pair(), [child(T)], filers=apart, own={0: 1}),
        home("parent and roommate, two returns, the parent's child count", pair(), [child(T)], filers=apart, own={0: 1}),
        home("parent and roommate, child with a relative part day, the parent's child count", pair(), [child(4, INFORMAL, h=5, relative=True)], filers=apart, own={0: 1}),
        home("parent 48,000 and grandmother of 70, two returns, the parent's child count", [adult(35, 48000, 40), adult(70, retirement=18000)], [child(P)], filers=apart, own={0: 1}),
    ]
    return out


def situation(homes, year, with_new_input, extra_social):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for n, h in enumerate(homes):
        names = [f"h{n}p{i}" for i in range(len(h["people"]))]
        for i, p in enumerate(h["people"]):
            e = {"age": {year: p["age"]}, "is_disabled": {year: bool(p.get("disabled"))}}
            if p["kid"]:
                e["is_full_time_student"] = {year: p["age"] >= 5}
                e["ma_ccfa_care_provider_type"] = {year: p["type"]}
                e["ma_ccfa_is_in_relatives_home_care"] = {year: p["relative"]}
                if p["d"] is not None:
                    e["childcare_attending_days_per_month"] = {year: p["d"]}
                if p["h"] is not None:
                    e["childcare_hours_per_day"] = {year: p["h"]}
                if p["prev"] and with_new_input:
                    e[PREV] = {f"{year}-{m:02d}": v for m, v in p["prev"].items()}
                if p["bands"]:
                    e[BAND] = {f"{year}-{m + 1:02d}": v for m, v in enumerate(p["bands"])}
            else:
                e["is_full_time_student"] = {year: p["student"]}
                e["employment_income_before_lsr"] = {year: p["wages"]}
                if p.get("before"):
                    e["employment_income_before_lsr"][year - 1] = p["before"]
                e["weekly_hours_worked_before_lsr"] = {year: p["hours"]}
                if p.get("ssi"):
                    e["meets_ssi_disability_criteria"] = {year: True}
                if i in h["own"]:
                    e["own_children_in_household"] = {year: h["own"][i]}
            if extra_social:
                e["social_security_retirement"] = {year: p.get("retirement", 0)}
                e["social_security_survivors"] = {year: p.get("survivors", 0)}
            s["people"][names[i]] = e
        s["families"][f"h{n}f"] = {"members": names}
        for j, t in enumerate(h["filers"]):
            s["tax_units"][f"h{n}t{j}"] = {"members": [names[i] for i in t]}
        paired = [i for c in h["couples"] for i in c]
        for j, c in enumerate([*h["couples"], *[[i] for i in range(len(names)) if i not in paired]]):
            s["marital_units"][f"h{n}m{j}"] = {"members": [names[i] for i in c]}
        s["spm_units"][f"h{n}s"] = {"members": names, "receives_tanf": {year: h["tanf"]}, "ma_ccfa_enrolled": {year: h["enrolled"]}, "spm_unit_pre_subsidy_childcare_expenses": {year: h["expenses"]}}
        s["households"][f"h{n}h"] = {"members": names, "state_code": {year: "MA"}, "county_str": {year: h["county"]}}
    return s


OTHER = ["ma_ccfa", "childcare_expenses", "cdcc", "income_tax", "state_income_tax", "snap", "ma_tafdc", "wic", "ssi", "medicaid", "chip", "aca_ptc", "free_school_meals", "ma_liheap", "household_tax", "household_benefits", "household_net_income"]


def amounts(homes, year, now, social, wide):
    from policyengine_us import Simulation

    s = Simulation(situation=situation(homes, year, now, social))
    months = [f"{year}-{m:02d}" for m in range(1, 13)]
    get = lambda v: [[round(float(x), 4) for x in s.calculate(v, m)] for m in months]
    caps, paid, copay, base, ok = (get(v) for v in ("ma_ccfa_maximum_reimbursement", "ma_ccfa", "ma_ccfa_total_copay", "ma_ccfa_base_copay", "ma_ccfa_eligible"))
    other = {}
    if wide:
        for v in OTHER:
            try:
                other[v] = [round(float(x), 2) for x in s.calculate(v, year, map_to="household")]
            except Exception as problem:
                print("  not worked out:", v, type(problem).__name__, str(problem)[:120])
    rows, at = [], 0
    for n, h in enumerate(homes):
        k = len(h["people"])
        rows.append(dict(caps=[[caps[m][at + i] for i in h["kids"]] for m in range(12)], paid=[paid[m][n] for m in range(12)], copay=[copay[m][n] for m in range(12)], base=[base[m][n] for m in range(12)], ok=[bool(ok[m][n]) for m in range(12)], other={v: x[n] for v, x in other.items()}))
        at += k
    return rows


def fill(system, s, year):
    """Every plain entry that a home leaves out gets its default for the year, as the web service does."""
    from enum import Enum

    n = 0
    for v in system.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable() or "_data_year" in v.name:
            continue
        default = v.default_value.name if v.value_type is Enum else v.default_value
        if not isinstance(default, (int, float, bool, str)):
            continue
        for x in s.get(v.entity.plural, {}).values():
            if v.name not in x:
                x[v.name] = {year: default}
                n += 1
    return n


def work(state):
    from policyengine_us import CountryTaxBenefitSystem, Simulation

    now = state == "NOW"
    out = {"drawn": {}, "named": {}, "births": {}}
    for year in YEARS:
        t = time.time()
        out["drawn"][year] = amounts(drawn(), year, now, False, True)
        out["named"][year] = amounts(named(), year, now, True, True)
        print(state, year, "worked out in", round(time.time() - t), "s", flush=True)
    for year in (2024, 2025, 2026):
        b = births()
        plain, banded = [h for h in b if not h["way"].endswith("by month entered")], [h for h in b if h["way"].endswith("by month entered")]
        out["births"][year] = [amounts(plain, year, now, False, False), amounts(banded, year, now, False, False)]
    # years far off, for a calculation that stops
    for year in (2016, 2020, 2035):
        try:
            print(state, year, "caps in January and December:", [amounts([h], year, now, False, False)[0]["caps"][m] for h in named() if h["label"] in ("center, 15 months", "informal, relative's home, 5 hours, 20 days") for m in (0, 11)], flush=True)
        except Exception as problem:
            print(state, year, "stops:", type(problem).__name__, str(problem)[:200], flush=True)
    # blanks at their defaults, as on the website
    system = CountryTaxBenefitSystem()
    picks = ["center, 15 months", "center, 33 months", "center, 4 years, relative's home entered by mistake, 5 hours", "informal, both homes, 5 hours, 22 days", "unmarried parents, two returns, nothing more", "lone parent, wages 30,000, children of 15 months and 8 years in a center"]
    for h in [x for x in named() if x["label"] in picks]:
        row = []
        for filled in (False, True):
            s = situation([h], 2026, now, False)
            count = fill(system, s, 2026) if filled else 0
            sim = Simulation(situation=s)
            row.append((round(sum(float(sim.calculate("ma_ccfa", f"2026-{m:02d}")[0]) for m in range(1, 13)), 2), count))
        print(state, "BLANKS", h["label"], "| as entered", row[0][0], "| with", row[1][1], "defaults filled", row[1][0], flush=True)
    if now:   # the new entry given once for the whole year
        for days in (5, 12, 24):
            s = situation([h for h in named() if h["label"] == "center, 15 months"], 2026, now, False)
            s["people"]["h0p1"][PREV] = {2026: days}
            sim = Simulation(situation=s)
            print("YEARLY ENTRY of", days, "days: in January the model holds", sim.calculate(PREV, "2026-01").tolist(), "and the cap is", round(float(sim.calculate("ma_ccfa_maximum_reimbursement", "2026-01")[1]), 2), flush=True)
    json.dump(out, open(f"/tmp/count-{state}.json", "w"))


def benefit(h, row, caps, m):
    """The month's benefit with these caps: the package's own eligibility and base fee, everything else by the printed rules."""
    if not row["ok"][m]:
        return 0
    order = sorted((i for i, k in enumerate(h["kids"]) if h["people"][k]["d"] and h["people"][k]["age"] < (16 if h["people"][k]["disabled"] else 13)), key=lambda i: h["people"][h["kids"][i]]["age"])
    fee = 0
    for rank, i in enumerate(order):
        kid = h["people"][h["kids"][i]]
        fee += min(row["base"][m] * (1, 0.5, 0.25)[min(rank, 2)] * (0.5 if part_day(kid, h["year"], m + 1) else 1), caps[i])
    if h["tanf"]:
        fee = 0
    return max(min(h["expenses"] / 12, sum(caps)) - fee, 0)


def compare():
    states = {s: json.load(open(f"/tmp/count-{s}.json")) for s in ("MAIN", "NOW")}
    print("replica of the fee and the benefit, largest gap to the package:", end=" ")
    gap = 0
    for s in states:
        for group, homes in (("drawn", drawn()), ("named", named())):
            for year in YEARS:
                for h, row in zip(homes, states[s][group][str(year)]):
                    h["year"] = year
                    for m in range(12):
                        gap = max(gap, abs(benefit(h, row, row["caps"][m], m) - row["paid"][m]))
    print(round(gap, 4))

    def judge(h, year, main, now, reading=None):
        h["year"] = year
        first = 6 if year == 2023 else 0
        by_law = 0
        for m in range(first, 12):
            caps = [cap_by_law(h["people"][k], h["county"], year, m + 1, reading) for k in h["kids"]]
            by_law += benefit(h, now, caps, m)
        return sum(main["paid"][first:]), sum(now["paid"][first:]), by_law

    def cause(h):
        c = set()
        for k in h["kids"]:
            p = h["people"][k]
            months = round(p["age"] * 12, 4)
            if p["type"] == CENTER and months in (15, 33) and p["d"]:
                c.add(("days in the old placement entered, " if p["prev"] else "") + ("a child with a disability of " if p["disabled"] else "") + f"{months:g} months in a center")
            if p["type"] == INFORMAL and p["h"] and p["h"] <= 6 and p["d"]:
                c.add("informal part-day care")
        return " + ".join(sorted(c)) or "NO KNOWN CAUSE"

    everything = {}
    for group, homes in (("named", named()), ("drawn", drawn())):
        print("\n=====", group, len(homes), "homes as entered")
        kinds, totals, moved_other = defaultdict(list), Counter(), defaultdict(list)
        for year in YEARS:
            by_truth = defaultdict(list)
            for n, (h, main, now) in enumerate(zip(homes, states["MAIN"][group][str(year)], states["NOW"][group][str(year)])):
                if main["ok"] != now["ok"] or main["base"] != now["base"]:
                    print("ELIGIBILITY OR BASE FEE MOVED", year, h["label"])
                for v in now["other"]:
                    if abs(now["other"][v] - main["other"][v]) > 0.011:
                        moved_other[v].append((now["other"][v] - main["other"][v], year, h["label"]))
                a, b, c = judge(h, year, main, now) if year != 2022 else (sum(main["paid"]), sum(now["paid"]), None)
                by_truth[h.get("truth", f"n{n}")].append((h, a, b, c))
            for truth, ways in by_truth.items():
                if year not in COUNTED:
                    if any(abs(b - a) > 0.005 for _, a, b, _ in ways):
                        totals[f"{year}: moved, no chart to compare with"] += 1
                    continue
                totals[f"{year}: run"] += 1
                scored = [(abs(b - c) - abs(a - c), h, a, b, c) for h, a, b, c in ways if abs(b - a) > 0.005]
                if not scored:
                    totals[f"{year}: same"] += 1
                    continue
                g, h, a, b, c = max(scored, key=lambda x: x[0])
                why = cause(h)
                if why == "informal part-day care" and abs(b - a) <= 1:
                    totals["ONLY ROUNDING, " + ("nearer" if g < -1e-6 else "further" if g > 1e-6 else "same distance")] += 1
                    kinds["ONLY ROUNDING " + why].append((g, year, h, a, b, c))
                    continue
                verdict = "NEARER" if g < -0.005 else "FURTHER" if g > 0.005 else "SAME DISTANCE"
                totals[verdict] += 1
                kinds[verdict + " " + why].append((g, year, h, a, b, c))
        for k in sorted(totals):
            print("COUNT", group, "|", k, "|", totals[k])
        for k, rows in sorted(kinds.items()):
            rows.sort(key=lambda x: x[0])
            print("KIND", group, "|", k, "|", len(rows), "| by year", dict(Counter(x[1] for x in rows)), "| largest step nearer", round(-rows[0][0], 2), "| largest step further", round(max(rows[-1][0], 0), 2), "| right now", sum(abs(x[4] - x[5]) < 0.05 for x in rows))
            for g, year, h, a, b, c in (rows[:2] if not k.startswith("FURTHER") else rows[:100]):
                print("   ", year, h["label"], "|", h["county"], "| care", h["expenses"], "| tanf", h["tanf"], "| kids", json.dumps([{x: y for x, y in h["people"][i].items() if x not in ("kid", "bands") and y is not None} for i in h["kids"]])[:420], "| main", round(a, 2), "now", round(b, 2), "law", round(c, 2))
        print("OTHER PROGRAMS that move,", group)
        for v, rows in moved_other.items():
            rows.sort()
            print("   ", v, "|", len(rows), "yearly results | from", round(rows[0][0], 2), rows[0][1], rows[0][2], "| to", round(rows[-1][0], 2), rows[-1][1], rows[-1][2])
        everything[group] = totals

    print("\n===== every named home: the year 2026 in dollars, main / now / by law")
    for h, main, now in zip(named(), states["MAIN"]["named"]["2026"], states["NOW"]["named"]["2026"]):
        a, b, c = judge(h, 2026, main, now)
        print("NAMED", h["label"], "|", round(a, 2), "|", round(b, 2), "|", round(c, 2), "| net income", main["other"].get("household_net_income"), now["other"].get("household_net_income"), "" if abs(b - c) < 0.05 else "| NOT THE LAW'S")
    print("\n===== monthly caps at the dates")
    for n, h in enumerate(named()):
        if h["label"].startswith("informal") and any(x in h["label"] for x in (" 5 hours, 20", " 5.01", " 6 hours", " 6.01", "no paid")) or h["label"] in ("center, 15 months", "center, 33 months", "center, 15 months, 7 of 20 days in the old placement in March"):
            line = []
            for y, m in ((2022, 12), (2023, 6), (2023, 7), (2024, 3), (2024, 6), (2024, 7), (2025, 6), (2025, 7), (2026, 3), (2026, 6), (2026, 7), (2027, 7)):
                a, b = (states[s]["named"][str(y)][n]["caps"][m - 1][0] for s in ("MAIN", "NOW"))
                c = cap_by_law(h["people"][1], h["county"], y, m)
                line.append(f"{y}-{m:02d} {a:.2f}/{b:.2f}/{'none' if c is None else format(c, '.2f')}")
            print("DATES", h["label"], "|", "; ".join(line))

    print("\n===== one true family, several entries: does the cap of a drawn family depend on the way it is entered?")
    different = 0
    for year in YEARS:
        seen = {}
        for h, row in zip(drawn(), states["NOW"]["drawn"][str(year)]):
            different += seen.setdefault(h["truth"], row["caps"]) != row["caps"]
    print("different caps:", different)

    print("\n===== children who reach 15 or 33 months on a drawn date of the year")
    for way in ("nothing more entered", "days entered", "days and band by month entered"):
        c, far, months, right = Counter(), [0, 0], Counter(), 0
        total = [0, 0]
        for year in (2024, 2025, 2026):
            homes = [h for h in births() if h["way"].endswith("by month entered")] if way.endswith("by month entered") else [h for h in births() if not h["way"].endswith("by month entered")]
            i = int(way.endswith("by month entered"))
            for h, main, now in zip(homes, states["MAIN"]["births"][str(year)][i], states["NOW"]["births"][str(year)][i]):
                if h["way"] != way:
                    continue
                a, b, law = judge(h, year, main, now, h["reading"])
                g = abs(b - law) - abs(a - law)
                c["same" if abs(a - b) < 0.005 else "nearer" if g < -0.005 else "further" if g > 0.005 else "same distance"] += 1
                far = [max(far[0], -g), max(far[1], g)]
                total = [total[0] + abs(a - law), total[1] + abs(b - law)]
                right += abs(b - law) < 0.05
                m = h["month"] - 1
                x = cap_by_law(h["people"][1], h["county"], year, m + 1, h["reading"])
                p, q = main["caps"][m][0], now["caps"][m][0]
                months["the age-up month: " + ("same" if abs(p - q) < 0.005 else "nearer" if abs(q - x) < abs(p - x) - 0.005 else "further" if abs(q - x) > abs(p - x) + 0.005 else "same distance")] += 1
        print("BIRTHS", way, "|", dict(c), "| right now", right, "| largest nearer", round(far[0], 2), "| largest further", round(far[1], 2), "| sum of errors", round(total[0]), "->", round(total[1]), "|", dict(months))


compare() if sys.argv[1] == "compare" else work(sys.argv[1])
