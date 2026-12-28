"""Made-up Idaho families: the yearly child care aid on main and with a change, against amounts worked out here from the rule.
sweep.py STATE works out one state of the code; sweep.py compare compares MAIN and NOW. The rules below use nothing of the package."""
import json, random, sys
from collections import Counter, defaultdict
from fractions import Fraction as Fr

SEED = 11466
SMI = {2025: 97325, 2026: 105243, 2027: 109072}  # four people, by federal fiscal year (October to September)
WAGES, BUSINESS = "employment_income_before_lsr", "self_employment_income_before_lsr"
CLUSTER = {"ADA": 3, "BLAINE": 3, "CANYON": 2, "KOOTENAI": 2, "BONNEVILLE": 2, "TWIN_FALLS": 1, "BANNOCK": 1}
# monthly market rates from July 2025: provider, cluster, full time or part time; ages under 2, 2, 3 to 4, 5 to 12
RATES = {
    ("CENTER", 1, 1): (660, 650, 600, 560), ("CENTER", 1, 0): (580, 545, 511, 492),
    ("CENTER", 2, 1): (899, 875, 800, 749), ("CENTER", 2, 0): (792, 749, 650, 600),
    ("CENTER", 3, 1): (1245, 1209, 1089, 1006), ("CENTER", 3, 0): (985, 963, 882, 784),
    ("FAMILY", 1, 1): (600, 580, 552, 530), ("FAMILY", 1, 0): (433, 439, 425, 409),
    ("FAMILY", 2, 1): (677, 650, 642, 600), ("FAMILY", 2, 0): (593, 550, 535, 535),
    ("FAMILY", 3, 1): (750, 749, 728, 697), ("FAMILY", 3, 0): (621, 612, 600, 549),
}
BANDS = {2: (1764, 1940, 2116), 3: (2222, 2444, 2666), 4: (2681, 2949, 3216), 5: (3139, 3453, 3766), 6: (3597, 3957, 4316), 7: (4056, 4461, 4866), 8: (4513, 4965, 5416)}


def share(size):
    return Fr(52 + 16 * (min(size, 6) - 1) + 3 * max(size - 6, 0), 100)


def limit(year, month, size):
    """85 percent of the median income in force in the month, as a yearly amount; None if no table is out."""
    fiscal = year + (month >= 10)
    return Fr(85, 100) * SMI[fiscal] * share(size) if fiscal in SMI else None


def law(h):
    """Twelve monthly payments for an enrolled family by IDAPA 16.06.12, or None if the family isn't enrolled. A month without a table is None."""
    if not h["enrolled"]:
        return None
    out = []
    members = [p for p in h["people"] if p["in_family"]]
    size = sum(p["counts_in_size"] for p in members)
    for m in range(1, 13):
        top = limit(h["year"], m, size)
        if top is None:   # no table is out for this month yet
            out.append(None)
            continue
        income = Fr(0)   # as a yearly amount
        for p in members:
            if p["age"] >= 18:
                income += Fr(p["months"][m - 1]) * 12 if p.get("months") else Fr(str(p.get("wages", 0)))
                income += Fr(p.get("business", 0), 2)
            income += p.get("support", 0) - p.get("support_paid", 0)
        parents = [p for p in members if p["age"] >= 18]
        busy = all((p["months"][m - 1] if p.get("months") else p.get("wages", 0)) or p.get("business", 0) for p in parents)
        cared = [p for p in members if p["age"] < 13 and p.get("hours", 0) > 0]
        if income > top or not busy or not cared:
            out.append(Fr(0))
            continue
        pay = copay = Fr(0)
        band_income = max(income / 12 - 596 * max(size - 8, 0), 0)
        for c in cared:
            full = c["hours"] >= 25
            rate = RATES[h["provider"], CLUSTER[h["county"]], int(full)][0 if c["age"] < 2 else 1 if c["age"] < 3 else 2 if c["age"] < 5 else 3]
            pay += min(h["bill"], rate)
            step = sum(band_income >= x for x in BANDS[min(max(size, 2), 8)])
            copay += ((20, 25, 50, 75) if full else (10, 10, 25, 35))[step]
        out.append(max(pay - copay, Fr(0)))
    return out


def adult(age, **k):
    return {"age": age, "in_family": True, "counts_in_size": True, **k}


def draw(r, year, n):
    kind = r.choices(["lone", "married", "partners, common child", "partner without a common child", "grandparent", "grown child of 20", "parent without lawful status", "no child"], [28, 28, 12, 5, 4, 6, 4, 13])[0]
    h = dict(n=n, year=year, kind=kind, enrolled=r.random() < 0.6, county=r.choice(list(CLUSTER)), provider=r.choices(["CENTER", "FAMILY"], [7, 3])[0], bill=r.choice([300, 450, 600, 750, 900, 1100, 1400]), returns=1, own="both", ids="none", married=kind == "married")
    adults = [adult(r.randint(20, 50))]
    if kind in ("married", "partners, common child", "partner without a common child"):
        adults.append(adult(r.randint(20, 50)))
    if kind == "parent without lawful status":
        adults.append(adult(r.randint(20, 50)))
        h["married"] = True
        adults[r.randrange(2)].update(counts_in_size=False, status="UNDOCUMENTED")
    if kind == "grandparent":
        adults[0]["age"] = r.randint(55, 64)
    if kind == "partner without a common child":
        adults[1]["in_family"] = False
    if kind == "grown child of 20":
        adults[0]["age"] = r.randint(40, 55)
        adults.append(adult(20, in_family=False, grown=True))
    if kind.startswith("partner"):
        h.update(returns=r.choice([1, 2]), own=r.choice(["nobody", "one", "both"] if "common child" in kind and "without" not in kind else ["nobody", "one"]), ids=r.choice(["none", "one", "both"] if "without" not in kind else ["none", "one"]))
    children = [] if kind == "no child" else [adult(r.randint(0, 14)) for _ in range(r.choices([1, 2, 3, 4], [40, 35, 18, 7])[0])]
    for c in children:
        if c["age"] < 13:
            c["hours"] = r.choice([20, 40, 40, 45])
    size = len(adults) + len(children)
    total = r.uniform(0.10, 1.10) * SMI[2026] * float(share(size))
    workers = adults if len(adults) == 1 or r.random() < 0.85 else adults[:1]
    cut = r.uniform(0.3, 0.7)
    for i, p in enumerate(workers):
        amount = int(total if len(workers) == 1 else total * (cut if i == 0 else 1 - cut))
        x = r.random()
        if x < 0.06:
            p["business"] = 2 * (amount // 2) * 2   # half of it counts
        elif x < 0.16 and p["in_family"]:   # pay that changes once in the year; the entry is the year's sum
            start, change = r.randint(2, 12), r.choice([-1, 1]) * r.uniform(0.05, 0.25)
            first = max(amount // 12, 1)
            p["months"] = [first if m < start else int(first * (1 + change)) for m in range(1, 13)]
            p["wages"] = sum(p["months"])
        else:
            p["wages"] = amount
    if r.random() < 0.08:
        adults[0]["support"] = 12 * r.randint(100, 500)
    if r.random() < 0.04:
        adults[-1 if adults[-1]["in_family"] else 0]["support_paid"] = 12 * r.randint(100, 400)
    h["people"] = adults + children
    h["changing pay"] = any(p.get("months") for p in h["people"])
    return h


def lone(n, year, size, wages, label, **k):
    kids = [adult(min(1 + i, 14), **({"hours": 40} if 1 + i < 13 else {})) for i in range(size - 1)]
    return dict(n=n, year=year, kind=label, enrolled=True, county="ADA", provider="CENTER", bill=1000, returns=1, own="both", ids="none", married=False, people=[adult(35, wages=wages), *kids], **k)


def edges(year):
    out = []
    for size in range(2, 13):
        for fiscal in (2026, 2027):
            cents = Fr(85, 100) * SMI[fiscal] * share(size) * 100
            low = cents.numerator // cents.denominator
            exact = low * cents.denominator == cents.numerator
            for label, c in (("a cent below", low - 1 if exact else low), ("exactly at", low if exact else None), ("a cent above", low + 1)):
                if c is not None:
                    out.append(lone(len(out), year, size, f"{c / 100:.2f}", f"size {size}, {label} the limit of fiscal {fiscal}"))
        mid = int(Fr(85, 100) * share(size) * (SMI[2026] + SMI[2027]) / 2)
        out.append(lone(len(out), year, size, mid, f"size {size}, between the two limits"))
    return out


def named(year=2026):
    kid, four, nine = adult(3, hours=40), adult(4, hours=40), adult(9, hours=20)
    base = dict(year=year, enrolled=True, county="ADA", provider="CENTER", bill=1000, returns=1, own="both", ids="none", married=False)
    H = []
    add = lambda kind, people, **k: H.append({**base, "n": len(H), "kind": kind, "people": [dict(p) for p in people], **k})
    add("single, 35, wages 45,000", [adult(35, wages=45000)])
    add("couple, one earner 76,500, child 3", [adult(35, wages=76500), adult(35), kid], married=True)
    add("couple, two earners 40,000 and 36,500, child 3", [adult(35, wages=40000), adult(35, wages=36500), kid], married=True)
    add("lone parent, 76,500, children 4 and 9", [adult(35, wages=76500), four, nine])
    add("lone parent, 60,000, children 4 and 9", [adult(35, wages=60000), four, nine])
    add("lone parent, 80,000, children 4 and 9", [adult(35, wages=80000), four, nine])
    add("lone parent, 76,500, children 4 and 9, applying", [adult(35, wages=76500), four, nine], enrolled=False)
    add("lone parent, 40,000, children 4 and 9, applying", [adult(35, wages=40000), four, nine], enrolled=False)
    add("lone parent, pay 6,000 to September, 7,000 from October", [adult(35, wages=75000, months=[6000] * 9 + [7000] * 3), four, nine])
    add("the same entries: steady pay of 75,000", [adult(35, wages=75000), four, nine])
    add("lone parent, pay 6,200 to September, 6,900 from October", [adult(35, wages=76500, months=[6200] * 9 + [6900] * 3), four, nine])
    add("lone parent, pay 7,000 to June, 5,700 from July", [adult(35, wages=76200, months=[7000] * 6 + [5700] * 6), four, nine])
    add("lone parent, pay changes every month", [adult(35, wages=76500, months=[6000, 6750] * 6), four, nine])
    add("lone parent, 76,500 now, 90,000 the year before", [adult(35, wages=76500), four, nine], last=90000)
    add("lone parent, 91,000, children 4 and 9, grown child of 20 with 0, own return", [adult(45, wages=91000), four, nine, adult(20, in_family=False, grown=True)])
    add("lone parent, 71,000, children 4 and 9, grown child of 20 with 20,000, own return", [adult(45, wages=71000), four, nine, adult(20, wages=20000, in_family=False, grown=True)])
    add("lone parent, 85,000, children 4 and 9, grown child of 20 with 6,000, own return", [adult(45, wages=85000), four, nine, adult(20, wages=6000, in_family=False, grown=True)])
    add("grandmother of 60, 62,000, grandchild 4", [adult(60, wages=62000), four])
    add("aunt of 40, 62,000, nephew 4", [adult(40, wages=62000), four])
    add("unmarried parents, 40,000 and 36,500, common child 3, two returns", [adult(30, wages=40000), adult(30, wages=36500), kid], returns=2)
    add("unmarried parents, 40,000 and 36,500, common child 3, one return", [adult(30, wages=40000), adult(30, wages=36500), kid], returns=1)
    add("mother 40,000, partner 36,500 who isn't the father, child 3, two returns", [adult(30, wages=40000), adult(30, wages=36500, in_family=False), kid], returns=2, own="one")
    add("mother 70,000, partner 6,500 who isn't the father, child 3, two returns", [adult(30, wages=70000), adult(30, wages=6500, in_family=False), kid], returns=2, own="one")
    add("couple, 40,000 and 36,500, one without lawful status, child 3", [adult(30, wages=40000), adult(30, wages=36500, counts_in_size=False, status="UNDOCUMENTED"), kid], married=True)
    add("lone parent, own business of 153,000, children 4 and 9", [adult(35, business=153000), four, nine])
    add("lone parent, 73,500 and child support of 3,000, children 4 and 9", [adult(35, wages=73500, support=3000), four, nine])
    add("lone parent, 76,500, children 4 and 9, care of 600 each", [adult(35, wages=76500), four, nine], bill=600)
    add("lone parent, 76,500, children 4 and 9, no care bill", [adult(35, wages=76500), four, nine], bill=0)
    add("lone parent, 76,500, children 4 and 9, in Utah", [adult(35, wages=76500), four, nine], state="UT")
    add("couple, 63,000 each, six children, three in care", [adult(38, wages=63000), adult(38, wages=63000), kid, four, nine, adult(13), adult(14), adult(15)], married=True)
    return H


def benefits(year=2026):
    """Homes with Social Security or SSI entered; each kind in a run of its own."""
    base = dict(year=year, enrolled=True, county="ADA", provider="CENTER", bill=1000, returns=1, own="both", ids="none", married=False)
    kid = adult(9, hours=40)
    ss = [("70, Social Security 24,000", [adult(70, raw={"social_security_retirement": 24000})], {}),
          ("70 with Social Security 24,000, spouse of 60 with 30,000", [adult(70, raw={"social_security_retirement": 24000}), adult(60, wages=30000)], {"married": True}),
          ("widow of 62, survivor's pension 20,000", [adult(62, raw={"social_security_survivors": 20000})], {}),
          ("widow of 45, wages 44,000 and survivor's pension 18,000, child 9", [adult(45, wages=44000, raw={"social_security_survivors": 18000}), kid], {}),
          ("widow of 45, wages 30,000 and survivor's pension 18,000, child 9", [adult(45, wages=30000, raw={"social_security_survivors": 18000}), kid], {})]
    ssi = [("SSI 11,000, alone", [adult(40, raw={"ssi": 11000})], {}),
           ("parent on SSI 6,000 with wages 9,000, child 9", [adult(40, wages=9000, raw={"ssi": 6000}), kid], {})]
    return [[{**base, **k, "n": i, "kind": label, "people": people} for i, (label, people, k) in enumerate(group)] for group in (ss, ssi)]


def situation(homes, by_hand=False):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for h in homes:
        n, year, names = h["n"], str(h["year"]), []
        months = [f"{year}-{m:02d}" for m in range(1, 13)]
        grown_ups = [i for i, p in enumerate(h["people"]) if p["age"] >= 18 and not p.get("grown")]
        for i, p in enumerate(h["people"]):
            name = f"h{n}p{i}"
            names.append(name)
            e = {"age": {year: p["age"]}}
            for key, value in ((WAGES, p.get("wages")), (BUSINESS, p.get("business")), ("child_support_received", p.get("support")), ("child_support_expense", p.get("support_paid")), *p.get("raw", {}).items()):
                if value:
                    e[key] = {year: float(value)}
            if p.get("status"):
                e["immigration_status_str"] = {year: p["status"]}
            if h.get("last") and i == 0:
                e["employment_income_last_year"] = {year: h["last"]}
            if p.get("hours"):
                e["childcare_hours_per_day"], e["childcare_days_per_week"] = {year: p["hours"] / 5}, {year: 5}
                if h["provider"] != "CENTER":
                    e["id_iccp_provider_type"] = {m: h["provider"] for m in months}
            s["people"][name] = e
        kids = [names[i] for i, p in enumerate(h["people"]) if p["age"] < 18]
        mine = {"nobody": 0, "one": 1, "both": 2}[h["own"]]
        for i in grown_ups[:mine]:
            if kids:
                s["people"][names[i]]["own_children_in_household"] = {year: len(kids)}
        links = {"none": 0, "one": 1, "both": 2}[h["ids"]]
        for i, x in enumerate(names):
            s["people"][x]["person_id"] = {year: 100 * n + i + 1}
        if links:
            for x in kids:
                for j, i in enumerate(grown_ups[:links]):
                    s["people"][x][f"parent_{j + 1}_id"] = {year: 100 * n + i + 1}
        away = [names[i] for i, p in enumerate(h["people"]) if p.get("grown")]
        if h["returns"] == 2:
            away.append(names[1])
        s["tax_units"][f"h{n}t"] = {"members": [x for x in names if x not in away]}
        s["tax_units"].update({f"t{x}": {"members": [x]} for x in away})
        pairs = [names[:2], *[[x] for x in names[2:]]] if h["married"] else [[x] for x in names]
        s["marital_units"].update({f"h{n}m{i}": {"members": x} for i, x in enumerate(pairs)})
        s["families"][f"h{n}f"] = {"members": names}
        cared = sum(1 for p in h["people"] if p.get("hours"))
        unit = {"members": names, "id_iccp_enrolled": {m: h["enrolled"] for m in months}, "spm_unit_pre_subsidy_childcare_expenses": {year: 12 * h["bill"] * cared}}
        if by_hand:   # the family's size and countable income by the rule, entered by hand
            family = [p for p in h["people"] if p["in_family"]]
            unit["spm_unit_size"] = {year: sum(p["counts_in_size"] for p in family)}
            unit["id_iccp_countable_income"] = {f"{year}-{m:02d}": float(sum((Fr(p["months"][m - 1]) if p.get("months") else Fr(str(p.get("wages", 0))) / 12) + Fr(p.get("business", 0), 24) + Fr(p.get("support", 0) - p.get("support_paid", 0), 12) for p in family)) for m in range(1, 13)}
        s["spm_units"][f"h{n}s"] = unit
        s["households"][f"h{n}h"] = {"members": names, "state_code": {year: h.get("state", "ID")}, "county_str": {year: h["county"] + "_COUNTY_ID"}}
    return s


COUNTS = {2025: 600, 2026: 12000, 2027: 800, 2028: 800, 2035: 300}
FULL = 1500   # for so many random homes of 2026 all other programs are compared too


def random_homes(year):
    r = random.Random(f"{SEED}-{year}")
    return [draw(r, year, n) for n in range(COUNTS[year])]


def ways():
    """150 unmarried couples with a common child, each entered in 18 ways."""
    r, out = random.Random(SEED + 1), []
    family = 0
    while family < 150:
        h = draw(r, 2026, 0)
        if h["kind"] != "partners, common child" or h["changing pay"]:
            continue
        h["enrolled"] = True
        if family < 100:   # two thirds with an income between the two limits
            for p in h["people"]:
                for key in ("business", "support", "support_paid", "wages"):
                    p.pop(key, None)
            size = len(h["people"])
            total = int(r.uniform(SMI[2026] + 1, SMI[2027]) * 0.85 * float(share(size)))
            h["people"][0]["wages"] = total // 2
            h["people"][1]["wages"] = total - total // 2
        for returns in (1, 2):
            for own in ("nobody", "one", "both"):
                for ids in ("none", "one", "both"):
                    out.append({**h, "n": len(out), "returns": returns, "own": own, "ids": ids, "family": family})
        family += 1
    return out


OTHERS = """household_net_income household_benefits household_tax_before_refundable_credits household_refundable_tax_credits income_tax state_income_tax payroll_tax
id_iccp child_care_subsidies snap tanf ssi eitc ctc refundable_ctc cdcc id_income_tax id_grocery_credit wic free_school_meals reduced_price_school_meals medicaid chip aca_ptc
premium_tax_credit liheap id_liheap lifeline acp ebb housing_assistance spm_unit_net_income spm_unit_spm_expenses childcare_expenses per_capita_chip medicaid_cost""".split()


def fill(system, home, year):
    """Every plain entry that a home leaves out gets its default for the year, as the web service does."""
    from enum import Enum

    n = 0
    for v in system.variables.values():
        if v.definition_period not in ("year", "month", "eternity") or not v.is_input_variable() or "_data_year" in v.name:
            continue
        default = v.default_value.name if v.value_type is Enum else v.default_value
        if not isinstance(default, (int, float, bool, str)):
            continue
        for x in home.get(v.entity.plural, {}).values():
            if v.name not in x:
                x[v.name] = {year: default}
                n += 1
    return n


def work(state):
    import time

    import numpy as np
    from policyengine_us import CountryTaxBenefitSystem, Simulation

    began, system, out = time.time(), CountryTaxBenefitSystem(), {}
    where = lambda label: print(state, label, round(time.time() - began), "s", flush=True)

    def aid(s, year):
        return [[round(float(x), 4) for x in s.calculate("id_iccp", f"{year}-{m:02d}")] for m in (range(10, 13) if year == 2025 else range(1, 13))]

    def others(s, year):
        got = {}
        for name in OTHERS:
            if name not in system.variables:
                continue
            v = system.variables[name]
            try:
                x = s.calculate(name, year) if v.definition_period == "year" else sum(s.calculate(name, f"{year}-{m:02d}") for m in range(1, 13))
            except Exception as error:
                print("STOPS", state, name, type(error).__name__, str(error)[:200], flush=True)
                continue
            if v.entity.key != "household":
                x = s.map_result(x, v.entity.key, "household") if hasattr(s, "map_result") else x
            got[name] = [round(float(y), 2) for y in x]
        return got

    p = system.parameters
    dates = ["2025-10-01", "2026-01-01", "2026-09-30", "2026-10-01", "2027-01-01", "2027-09-30", "2027-10-01", "2027-12-31", "2028-01-01", "2028-10-01", "2029-01-01"]
    out["dates"] = {d: [round(float(p(d).gov.hhs.smi.amount["ID"]), 2), str(getattr(p(d).gov.states.id.dhw.iccp.income, "use_benefit_month_smi", None)) if state == "NOW" else None] for d in dates}
    for label, homes in (("named", named()), ("social security", benefits()[0]), ("ssi", benefits()[1])):
        s = Simulation(situation=situation(homes))
        out[label] = {"aid": aid(s, 2026), "others": others(s, 2026)}
        where(label)
    chosen = random_homes(2026)
    s = Simulation(situation=situation(chosen[:FULL]))
    first = aid(s, 2026)
    out["others 2026"] = others(s, 2026)
    where("random 2026 with other programs")
    s = Simulation(situation=situation(chosen[FULL:]))
    out["random 2026"] = [a + b for a, b in zip(first, aid(s, 2026))]
    where("random 2026")
    odd = [h for h in chosen if h["kind"] in ("partner without a common child", "grown child of 20", "parent without lawful status") or h["changing pay"]]
    s = Simulation(situation=situation(odd, by_hand=True))
    out["by hand"] = aid(s, 2026)
    where("the rule's size and income entered by hand")
    for year in COUNTS:
        if year != 2026:
            try:
                out[f"random {year}"] = aid(Simulation(situation=situation(random_homes(year))), year)
            except Exception as error:
                out[f"random {year}"] = f"{type(error).__name__}: {str(error)[:200]}"
            where(f"random {year}")
    for year in (2026, 2027):
        out[f"edges {year}"] = aid(Simulation(situation=situation(edges(year))), year)
    out["ways"] = aid(Simulation(situation=situation(ways())), 2026)
    where("limits and ways of entry")
    filled = []
    for h in [named()[i] for i in (3, 5, 6, 20, 21)]:
        home = situation([h])
        number = fill(system, home, "2026")
        filled.append([h["kind"], number, [x[0] for x in aid(Simulation(situation=home), 2026)]])
    out["filled"] = filled
    codes = [x.name for x in system.variables["state_code"].possible_values]
    homes = [{**lone(i, 2026, 2, 62000, code), "state": code} for i, code in enumerate(codes)]
    s = Simulation(situation=situation(homes))
    out["states"] = {m: {c: bool(x) for c, x in zip(codes, s.calculate("id_iccp_income_eligible", m)) if x} for m in ("2026-09", "2026-10")}
    out["number of states"] = len(codes)
    where("every state")
    json.dump(out, open(f"/tmp/sweep-{state}.json", "w"))


def short(h):
    keep = ("age", "wages", "business", "months", "support", "support_paid", "status", "hours", "in_family")
    return json.dumps({"kind": h["kind"], "enrolled": h["enrolled"], "county": h["county"], "provider": h["provider"], "bill": h["bill"], "returns": h["returns"], "own": h["own"], "ids": h["ids"],
                       "people": [{k: p[k] for k in keep if p.get(k) not in (None, 0) and not (k == "in_family" and p[k])} for p in h["people"]]})


def verdict(main, now, right):
    if abs(main - now) <= 0.01:
        return "same amount"
    if abs(main - now) <= 1:
        return "only rounding"
    a, b = abs(main - right), abs(now - right)
    return "nearer" if b < a - 0.01 else "further" if b > a + 0.01 else "same distance"


def compare():
    A, B = (json.load(open(f"/tmp/sweep-{s}.json")) for s in ("MAIN", "NOW"))
    print("PARAMETERS (Idaho's median income, the switch):", {d: (A["dates"][d][0], *B["dates"][d]) for d in A["dates"]})
    total = lambda x, i: sum(m[i] for m in x)
    for label, homes in (("named", named()), ("social security", benefits()[0]), ("ssi", benefits()[1])):
        for i, h in enumerate(homes):
            by = law(h) if h.get("state", "ID") == "ID" and label == "named" else None
            m, n = total(A[label]["aid"], i), total(B[label]["aid"], i)
            moved = {k: (A[label]["others"][k][i], B[label]["others"][k][i]) for k in A[label]["others"] if abs(A[label]["others"][k][i] - B[label]["others"][k][i]) > 0.01}
            q = [[round(x[a][i], 2) for a in (8, 9)] for x in (A[label]["aid"], B[label]["aid"])]
            print("HOME", h["kind"], "| law", None if by is None else round(float(sum(by)), 2), "| main", round(m, 2), "| now", round(n, 2), "|", "-" if by is None else verdict(m, n, float(sum(by))), "| Sep, Oct main", q[0], "now", q[1], "law", None if by is None else [float(by[8]), float(by[9])], "| others", {k: v for k, v in moved.items() if k not in ("id_iccp",)}, flush=True)
    homes = random_homes(2026)
    odd = [h["n"] for h in homes if h["kind"] in ("partner without a common child", "grown child of 20", "parent without lawful status") or h["changing pay"]]
    hand = {n: total(B["by hand"], i) for i, n in enumerate(odd)}
    tally, most, kinds, right_both, losers = Counter(), defaultdict(float), Counter(), Counter(), []
    for i, h in enumerate(homes):
        m, n = total(A["random 2026"], i), total(B["random 2026"], i)
        by = law(h)
        if by is None:
            tally["not enrolled, " + ("same amount" if abs(m - n) < 0.01 else "MOVED")] += 1
            continue
        by = float(sum(by))
        v = verdict(m, n, by)
        tally[v] += 1
        ok = lambda x: abs(x - by) < 0.5
        right_both["right on both" if ok(m) and ok(n) else "only now" if ok(n) else "only on main" if ok(m) else "on neither"] += 1
        gap = abs(abs(m - by) - abs(n - by))
        if v != "same amount":
            cause = h["kind"] + (", pay changes in the year" if h["changing pay"] else "")
            kinds[cause, v] += 1
            most[v] = max(most[v], gap)
            most[cause, v] = max(most[cause, v], gap)
            if v == "further":
                losers.append((gap, h, m, n, by, hand.get(h["n"])))
            if any(abs(A["random 2026"][k][i] - B["random 2026"][k][i]) > 0.01 for k in range(9)):
                tally["moved before October"] += 1
    print("RANDOM 2026", len(homes), "homes, seed", SEED, dict(tally), "| largest", {str(k): round(v, 2) for k, v in most.items() if isinstance(k, str)})
    print("RANDOM 2026 enrolled:", dict(right_both))
    for (cause, v), c in sorted(kinds.items(), key=lambda x: (x[0][1], -x[1])):
        print("  KIND", v, c, cause, "| largest", round(most[cause, v], 2))
    for gap, h, m, n, by, fixed in sorted(losers, key=lambda x: -x[0])[:60]:
        print("LOSER", round(gap, 2), "main", round(m, 2), "now", round(n, 2), "law", round(by, 2), "now with the rule's size and income entered", None if fixed is None else round(fixed, 2), short(h))
    print("among the losers, right once the rule's size and income are entered:", sum(f is not None and abs(f - by) < 0.5 for _, _, _, _, by, f in losers), "of", len(losers))
    print("programs compared:", len(A["others 2026"]), sorted(A["others 2026"]) == sorted(B["others 2026"]))
    moved = Counter()
    top = defaultdict(float)
    for k in A["others 2026"]:
        for i in range(FULL):
            d = B["others 2026"][k][i] - A["others 2026"][k][i]
            if abs(d) > 0.01:
                moved[k + (" up" if d > 0 else " down")] += 1
                top[k + (" up" if d > 0 else " down")] = max(top[k + (" up" if d > 0 else " down")], abs(d))
                if total(A["random 2026"], i) == total(B["random 2026"], i):
                    moved["ANOTHER PROGRAM MOVED WITHOUT THE AID: " + k] += 1
    print("OTHER PROGRAMS, the first", FULL, "homes:", {k: (c, round(top[k], 2)) for k, c in moved.items()})
    for year in COUNTS:
        if year != 2026:
            a, b = A[f"random {year}"], B[f"random {year}"]
            if isinstance(a, str) or isinstance(b, str):
                print("RANDOM", year, "main:", a if isinstance(a, str) else "ran", "| now:", b if isinstance(b, str) else "ran")
                continue
            n = len(a[0])
            print("RANDOM", year, n, "homes, moved:", sum(abs(total(a, i) - total(b, i)) > 0.01 for i in range(n)), "| paid on main:", sum(total(a, i) > 0 for i in range(n)))
            if year == 2025:
                hs, late = random_homes(2025), []
                for i, h in enumerate(hs):
                    by = law(h)
                    if by and h["kind"] in ("lone", "married") and not h["changing pay"]:
                        late.append((round(float(sum(by[9:]))), round(total(a, i)), round(total(b, i))))
                print("  October to December 2025, ordinary enrolled families:", len(late), "| aid by the rule but none on main nor now:", sum(x[0] > 0 and x[1] == 0 and x[2] == 0 for x in late))
    for year in (2026, 2027):
        c = Counter()
        for i, h in enumerate(edges(year)):
            by = law(h)
            for k in range(12):
                m, n = A[f"edges {year}"][k][i], B[f"edges {year}"][k][i]
                if by[k] is None:
                    c["no table yet: " + ("moved" if abs(m - n) > 0.01 else "same amount")] += 1
                    if abs(m - n) > 0.01 and k == 9:
                        print("  EDGE", year, k + 1, h["kind"], "main", m, "now", n)
                    continue
                right = float(by[k])
                v = verdict(m, n, right)
                c[v, "Jan-Sep" if k < 9 else "Oct-Dec"] += 1
                if k in (0, 8, 9) and (v == "further" or abs(n - right) > 0.5):
                    print("  EDGE", year, k + 1, h["kind"], "wages", h["people"][0]["wages"], "law", right, "main", m, "now", n, v)
        print("LIMITS", year, {str(k): x for k, x in c.items()})
    groups = defaultdict(list)
    for i, h in enumerate(ways()):
        groups[h["family"]].append((round(total(A["ways"], i), 2), round(total(B["ways"], i), 2), round(float(sum(law(h))), 2), h["returns"], h["own"], h["ids"]))
    print("WAYS of entry: families", len(groups), "| more than one amount on main:", sum(len({x[0] for x in g}) > 1 for g in groups.values()), "| now:", sum(len({x[1] for x in g}) > 1 for g in groups.values()),
          "| nearer", sum(verdict(g[0][0], g[0][1], g[0][2]) == "nearer" for g in groups.values()), "further", sum(verdict(x[0], x[1], x[2]) == "further" for g in groups.values() for x in g), "| all ways right now:", sum(all(abs(x[1] - x[2]) < 0.5 for x in g) for g in groups.values()))
    for a, b in zip(A["filled"], B["filled"]):
        print("BLANKS FILLED", a[0], a[1], "entries | main", round(sum(a[2]), 2), "now", round(sum(b[2]), 2), "| Sep, Oct main", a[2][8:10], "now", b[2][8:10])
    print("STATES", A["number of states"], "| income eligible, main:", A["states"], "now:", B["states"])


if __name__ == "__main__":
    compare() if sys.argv[1] == "compare" else work(sys.argv[1])
