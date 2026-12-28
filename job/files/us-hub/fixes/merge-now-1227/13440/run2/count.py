"""Made-up households: employee deferrals to 401(k) and 403(b) plans and the deduction for a self-employed person's own plan, on two states of the code, against amounts worked out here from the rules.
count.py STATE works out one state; count.py compare compares MAIN and NOW. The rules below use nothing of the package."""
import json, os, random, sys, traceback
from collections import Counter, defaultdict
from fractions import Fraction as Fr

SEED, HOMES = 13440, 700
OUT = "/tmp/homes"
# Published amounts: IRS notices (regular limit, catch-up from 50, catch-up from 60 to 63, all additions to a plan, Roth wage threshold), Social Security base.
LIMITS = {2004: (13000, 3000, 3000, None, None, 87900), 2008: (15500, 5000, 5000, None, None, 102000), 2009: (16500, 5500, 5500, None, None, 106800), 2010: (16500, 5500, 5500, None, None, 106800),
          2024: (23000, 7500, 7500, 69000, None, 168600), 2025: (23500, 7500, 11250, 70000, None, 176100), 2026: (24500, 8000, 11250, 72000, 150000, 184500), 2027: (25500, 8500, 11750, 75000, 155000, 192300)}
FULL = (2025, 2026, 2027, 2028)
PLANS = ("t401", "t403", "r401", "r403")
NAMES = {"t401": "traditional_401k_contributions", "t403": "traditional_403b_contributions", "r401": "roth_401k_contributions", "r403": "roth_403b_contributions"}
OWN = "self_employed_pension_contributions"
OTHERS = ["self_employed_pension_contribution_limit", "adjusted_gross_income", "taxable_income", "income_tax", "eitc", "ctc", "savers_credit", "self_employment_tax", "employee_payroll_tax",
          "state_income_tax", "snap", "ssi", "tanf", "wic", "medicaid", "aca_ptc", "household_benefits", "household_tax", "household_net_income"]


def cents(x):
    return Fr(round(Fr(str(x)) * 100), 100)


def law(p, year, reading):
    """reading A: requests above the limits are cut in proportion, and the 15-year allowance counts if the 403(b) share then reaches the regular limit.
    reading B: the entries are what the person really deferred, and the allowance counts if they reach the regular limit; the excess is cut in proportion.
    26 CFR 1.403(b)-4(c)(3)(i) and (iv), 1.414(v)-2(a)(2) and (b)(4), 26 USC 402(g), IRS Pub. 560 worksheet."""
    regular, from50, from60, additions, threshold, base = LIMITS[year]
    age = p["age"]
    catch = 0 if age < 50 else from60 if 60 <= age <= 63 else from50
    ask = {k: cents(p.get(k, 0)) for k in PLANS}
    allowance = cents(p.get("true_allowance", p.get("allowance", 0)))
    high = lambda wages: bool(threshold) and catch > 0 and wages > threshold
    roth401 = high(cents(p.get("true_w401", p.get("true_w", p.get("w", 0)))))
    roth403 = high(cents(p.get("true_w403", p.get("true_w", p.get("w", 0)))))

    def cut(extra):
        whole = sum(ask.values())
        a401, a403 = ask["t401"] + ask["r401"], ask["t403"] + ask["r403"]
        share = min(Fr(1), Fr(regular + catch + extra) / whole if whole else 1, Fr(regular + catch) / a401 if a401 else 1)
        pre401, pre403 = ask["t401"] if roth401 else 0, ask["t403"] if roth403 else 0
        pretax = min(share, Fr(regular + (extra if roth403 else 0)) / (pre401 + pre403) if pre401 + pre403 else share, Fr(regular) / pre401 if pre401 else share)
        got = {"t401": ask["t401"] * (pretax if roth401 else share), "t403": ask["t403"] * (pretax if roth403 else share)}
        roth = share
        if pretax < share and ask["r401"] + ask["r403"]:
            room = max(regular + catch + extra - got["t401"] - got["t403"], 0)
            roth = min(Fr(1), Fr(room) / (ask["r401"] + ask["r403"]), Fr(max(regular + catch - got["t401"], 0)) / ask["r401"] if ask["r401"] else 1)
        got.update(r401=ask["r401"] * roth, r403=ask["r403"] * roth)
        return got

    got = cut(allowance)
    reaches = (got["t403"] + got["r403"] if reading == "A" else ask["t403"] + ask["r403"]) >= regular
    used = allowance if reaches else Fr(0)
    if not reaches:
        got = cut(Fr(0))
    pretax, roth = got["t401"] + got["t403"], got["r401"] + got["r403"]
    own = Fr(0)
    if p.get("own") and additions:   # before 2017 neither state can work out the own plan
        profit, wages = cents(p.get("profit", 0)), cents(p.get("wages", 0))
        net = profit * Fr(9235, 10000)
        if net < 400:
            net = Fr(0)
        earned = max(Fr(0), profit - (Fr(124, 1000) * min(net, max(base - wages, 0)) + Fr(29, 1000) * net) / 2)
        others = pretax + roth
        long = min(used, got["t403"] + got["r403"], max(others - regular, 0))
        room = max(Fr(0), regular + catch - (others - long))
        extra = min(room, catch)
        rest = room - extra
        if high(cents(p.get("true_own_w", 0))):
            extra = Fr(0)   # must be Roth, so not deductible

        def line19(d):
            s13 = min(earned / 5, additions - d, (earned - d) / 2)
            s14 = earned - s13
            s15 = min(d, s14)
            return s13 + s15 + min(s14 - s15, extra)

        best = Fr(0)
        for d in [Fr(0), rest, additions - earned / 5, earned * 3 / 5, 2 * additions - earned]:
            best = max(best, line19(min(max(d, Fr(0)), rest, earned)))
        own = min(best, cents(p["own"]))
    return pretax, roth, own


# --- the households -------------------------------------------------------
A3 = {"allowance": 3000}
HIGH = {"wages": 200000, "w": 200000}


def named(year):
    """name -> people. Amounts are set from the year's own limits."""
    known = LIMITS[min(year, 2027)]
    L, C, S, AA, T, _ = known
    T = T or 145000
    h = {}
    one = lambda name, *people, **kw: h.update({name: dict(people=list(people), **kw)})
    W = {"wages": 90000}
    one("49, regular limit + 3,000 asked in each plan, traditional", {"age": 49, **W, **A3, "t401": L + 3000, "t403": L + 3000})
    one("49, regular limit + 3,000 asked in each plan, Roth", {"age": 49, **W, **A3, "r401": L + 3000, "r403": L + 3000})
    one("49, both plans at the regular limit, really deferred at two employers", {"age": 49, **W, **A3, "t401": L, "t403": L})
    one("55, whole limit in the 401(k), 3,000 in the 403(b)", {"age": 55, **W, **A3, "t401": L + C, "t403": 3000})
    one("55, whole limit in the 401(k), 3,000 Roth in the 403(b)", {"age": 55, **W, **A3, "t401": L + C, "r403": 3000})
    one("61, whole limit in the 401(k), 3,000 in the 403(b)", {"age": 61, **W, **A3, "t401": L + S, "t403": 3000})
    one("49, 403(b) one cent below the regular limit, rest in the 401(k)", {"age": 49, **W, **A3, "t401": 3000.01, "t403": L - .01})
    one("49, 403(b) at the regular limit, 3,000 in the 401(k)", {"age": 49, **W, **A3, "t401": 3000, "t403": L})
    one("49, 403(b) one cent above the regular limit, rest in the 401(k)", {"age": 49, **W, **A3, "t401": 2999.99, "t403": L + .01})
    one("49, regular limit + 3,000 in the 403(b) alone", {"age": 49, **W, **A3, "t403": L + 3000})
    one("49, 403(b) alone one cent below the regular limit", {"age": 49, **W, **A3, "t403": L - .01})
    one("49, 15,000 in each plan", {"age": 49, **W, **A3, "t401": 15000, "t403": 15000})
    one("49, 15,000 Roth in the 401(k), 15,000 in the 403(b)", {"age": 49, **W, **A3, "r401": 15000, "t403": 15000})
    one("49, 10,000 in the 403(b), a cent above the limit in all", {"age": 49, **W, **A3, "t401": L - 10000 + .01, "t403": 10000})
    one("49, 10,000 in the 403(b), the limit exactly in all", {"age": 49, **W, **A3, "t401": L - 10000, "t403": 10000})
    one("49, 26,000 in the 403(b), 5,000 in the 401(k)", {"age": 49, **W, **A3, "t401": 5000, "t403": 26000})
    one("49, regular limit + 3,000 in the 403(b), 1,000 in the 401(k)", {"age": 49, **W, **A3, "t401": 1000, "t403": L + 3000})
    one("49, allowance of 0, 15,000 in each plan", {"age": 49, **W, "allowance": 0, "t401": 15000, "t403": 15000})
    one("49, no allowance entered though there is one, 403(b) at the regular limit + 3,000", {"age": 49, **W, "true_allowance": 3000, "t403": L + 3000})
    one("55, high wages, 10,000 in the 401(k), 30,000 in the 403(b)", {"age": 55, **HIGH, **A3, "t401": 10000, "t403": 30000})
    one("55, high wages, 57,000 in the 401(k), 18,000 Roth in the 403(b)", {"age": 55, **HIGH, **A3, "t401": 57000, "r403": 18000})
    one("55, high wages, 41,000 in the 403(b), allowance 1,400", {"age": 55, **HIGH, "allowance": 1400, "t403": 41000})
    one("55, high wages, 20,000 and 12,000", {"age": 55, **HIGH, **A3, "t401": 20000, "t403": 12000})
    one("couple, both with 15,000 in each plan", {"age": 49, **W, **A3, "t401": 15000, "t403": 15000}, {"age": 47, **W, **A3, "t401": 15000, "t403": 15000}, married=True)
    one("couple, one with 15,000 in each plan, the other with 10,000", {"age": 49, **W, **A3, "t401": 15000, "t403": 15000}, {"age": 47, **W, "t401": 10000}, married=True)
    one("unmarried parents, one with 15,000 in each plan, the other 26,000 in the 403(b)", {"age": 49, **W, **A3, "t401": 15000, "t403": 15000}, {"age": 47, **W, **A3, "t403": 26000}, {"age": 5})
    one("50, 15,000 in each plan", {"age": 50, **W, **A3, "t401": 15000, "t403": 15000})
    one("50, 20,000 in each plan", {"age": 50, **W, **A3, "t401": 20000, "t403": 20000})
    one("59, 20,000 in each plan", {"age": 59, **W, **A3, "t401": 20000, "t403": 20000})
    one("60, 20,000 in each plan", {"age": 60, **W, **A3, "t401": 20000, "t403": 20000})
    one("63, 20,000 in each plan", {"age": 63, **W, **A3, "t401": 20000, "t403": 20000})
    one("64, 20,000 in each plan", {"age": 64, **W, **A3, "t401": 20000, "t403": 20000})
    if year < 2017:
        return h
    J = {"age": 55, "wages": 70000, "w": 160000, "t401": L, "profit": 100000, "own": 100000}
    one("own plan at 55, 24,500 (2027: 25,500) in the 401(k), 3,000 in the 403(b)", {"age": 55, "wages": 165000, "w": 90000, "own_w": 0, **A3, "t401": L, "t403": 3000, "profit": 100000, "own": 100000})
    one("own plan at 55, 403(b) at the regular limit + 3,000", {"age": 55, "wages": 165000, "w": 90000, "own_w": 0, **A3, "t403": L + 3000, "profit": 100000, "own": 100000})
    one("own unrelated business at 55, high employer wages, own entry blank", dict(J))
    one("SAME ENTRIES: new partner in the firm at 55, own entry blank", dict(J, true_own_w=160000))
    one("own unrelated business at 61, high employer wages, own entry blank", dict(J, age=61))
    one("SAME ENTRIES: new partner in the firm at 61, own entry blank", dict(J, age=61, true_own_w=160000))
    one("own unrelated business at 55, own entry 0", dict(J, own_w=0))
    one("new partner in the firm at 55, own entry 160,000", dict(J, own_w=160000, true_own_w=160000))
    one("new partner at 55, no wages entered at all", {k: v for k, v in dict(J, true_own_w=160000, true_w=160000).items() if k != "w"})
    one("own unrelated business at 49, high employer wages", dict(J, age=49))
    one("own unrelated business at 50, high employer wages", dict(J, age=50))
    one("own unrelated business at 55, employer wages at the threshold", dict(J, w=T))
    one("own unrelated business at 55, employer wages one dollar above the threshold", dict(J, w=T + 1))
    one("partner at 55, own entry at the threshold", dict(J, own_w=T, true_own_w=T))
    one("partner at 55, own entry one dollar above the threshold", dict(J, own_w=T + 1, true_own_w=T + 1))
    one("own unrelated business at 55, small profit of 20,000, high employer wages", dict(J, profit=20000))
    one("own unrelated business at 55, asks for 15,000 only", dict(J, own=15000))
    for age in (40, 49, 50, 55, 61, 64):
        one(f"own plan at {age}, profit of 600,000", {"age": age, "profit": 600000, "own": 120000})
    one("own plan at 40, profit of 255,000", {"age": 40, "profit": 255000, "own": 120000})
    one("own plan at 40, profit of 265,000", {"age": 40, "profit": 265000, "own": 120000})
    one("own plan at 40, profit of 600,000, asks for 72,000", {"age": 40, "profit": 600000, "own": 72000})
    one("own plan at 40, profit of 600,000, asks for 74,500", {"age": 40, "profit": 600000, "own": 74500})
    one("own plan at 40, profit of 600,000, asks for 75,000.01", {"age": 40, "profit": 600000, "own": 75000.01})
    one("couple, each with an own plan and a profit of 400,000", {"age": 52, "profit": 400000, "own": 120000}, {"age": 45, "profit": 400000, "own": 120000}, married=True)
    # Ordinary households that must not move.
    ss = {"social_security_retirement": 18000}
    one("ordinary: single 35, wages", {"age": 35, "wages": 45000, "t401": 3000})
    one("ordinary: couple, one earner", {"age": 40, "wages": 80000, "t401": 8000}, {"age": 38}, married=True)
    one("ordinary: couple, two earners", {"age": 40, "wages": 60000, "t401": 5000}, {"age": 38, "wages": 40000, "t403": 4000}, married=True)
    one("ordinary: lone parent with two children", {"age": 33, "wages": 24000, "t401": 600}, {"age": 4}, {"age": 9})
    one("ordinary: 70 with Social Security", {"age": 70, **ss})
    one("ordinary: 70 with Social Security, spouse of 60", {"age": 70, **ss}, {"age": 60, "wages": 20000, "t401": 1000}, married=True)
    one("ordinary: 45 on SSI", {"age": 45, "is_disabled": True, "is_ssi_disabled": True})
    one("ordinary: parent on SSI with a child", {"age": 45, "is_disabled": True, "is_ssi_disabled": True}, {"age": 8})
    one("ordinary: widow of 62 with a survivor's pension", {"age": 62, "social_security_survivors": 16000})
    one("ordinary: widow of 62 with a survivor's pension and a child", {"age": 62, "social_security_survivors": 16000}, {"age": 15})
    one("ordinary: wages lower than the year before", {"age": 36, "wages": 30000, "before": 60000, "t401": 1500})
    one("ordinary: wages higher than the year before", {"age": 52, "wages": 60000, "before": 30000, "t401": 30000})
    one("ordinary: parents with a child of 20 on an own return", {"age": 50, "wages": 70000, "t401": 7000}, {"age": 48, "wages": 20000}, {"age": 20, "wages": 15000, "alone": True}, married=True)
    one("ordinary: child with a grandmother", {"age": 66, "wages": 22000, "t403": 1000}, {"age": 7})
    one("ordinary: 40, small own business and own plan", {"age": 40, "profit": 60000, "own": 8000})
    one("ordinary: 55, high wages, 401(k) above the regular limit", {"age": 55, **HIGH, "t401": 32500})
    one("ordinary: 55, high wages, Roth 401(k) above the regular limit", {"age": 55, **HIGH, "r401": 32500})
    return h


STATES = ["TX", "CA", "NY", "MA", "IL", "PA", "OH", "GA", "NC", "NJ", "MD", "WA"]


def drawn():
    """The same households for every year; amounts are shares of the year's own limits."""
    r = random.Random(SEED)
    homes = []
    for n in range(HOMES):
        kind = r.choices(["single", "couple", "unmarried"], [45, 40, 15])[0]
        people = []
        for _ in range(1 if kind == "single" else 2):
            p = {"age": r.randint(25, 74)}
            if r.random() < .82:
                p["wages"] = min(600000, round(r.lognormvariate(11.35, .65)))   # half earn more than 85,000
                x = r.random()
                has401, has403 = x < .62 or x >= .88, .62 <= x < .95
                if x >= .95:
                    has401 = has403 = False
                roth = r.random()
                for plan, there in (("401", has401), ("403", has403)):
                    if there:
                        y = r.random()
                        ask = ("max", 1) if y < .3 else ("above", r.choice([30000, 35000, 40000, 45000])) if y < .4 else ("share", r.uniform(.05, 1.1))
                        p["ask" + plan] = (ask, roth < .25, .25 <= roth < .4)
                if has403 and p["age"] >= 38 and r.random() < .4:
                    p["allowance"] = 3000 if r.random() < .7 else r.randint(1, 29) * 100
                before = round(p["wages"] * r.uniform(.85, 1.1))
                p["true_w"] = before
                y = r.random()
                if y < .6:
                    p["w"] = before
                elif y < .7:
                    p["paid_all"], p["before"] = True, before
            if r.random() < .3:
                p["profit"] = min(900000, round(r.lognormvariate(10.8, 1.1)))   # half have more than 49,000
                if r.random() < .6:
                    p["own"] = 130000 if r.random() < .5 else r.randint(1, 60) * 1000
                    if p.get("true_w") and r.random() < .1:   # one in ten: the business is the firm that paid last year's wages
                        p["true_own_w"] = p["true_w"]
                        if r.random() < .5:
                            p["own_w"] = p["true_w"]
                    elif p.get("true_w") and r.random() < .2:
                        p["own_w"] = 0
            people.append(p)
        for _ in range(r.choice([0, 0, 0, 1, 1, 2, 3])):
            people.append({"age": r.randint(0, 17)})
        homes.append(dict(name=f"drawn {n}", people=people, married=kind == "couple", state=r.choice(STATES)))
    return homes


def for_year(home, year):
    """Turn the drawn shares into the year's dollars."""
    L, C, S = LIMITS[min(year, 2027)][:3]
    people = []
    for q in home["people"]:
        p = {k: v for k, v in q.items() if not k.startswith("ask")}
        catch = 0 if p["age"] < 50 else S if 60 <= p["age"] <= 63 else C
        for plan in ("401", "403"):
            if "ask" + plan in q:
                (how, x), allroth, half = q["ask" + plan]
                top = L + catch + (p.get("allowance", 0) if plan == "403" else 0)
                amount = top if how == "max" else x if how == "above" else round(top * x)
                amount = min(amount, p["wages"])   # nobody defers more than the pay
                roth = amount if allroth else amount // 2 if half else 0
                p["t" + plan], p["r" + plan] = amount - roth, roth
        people.append(p)
    return dict(home, people=people)


def situation(homes, year, filled=False):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    last = year - 1
    for n, home in enumerate(homes):
        names = []
        for i, p in enumerate(home["people"]):
            name = f"h{n}p{i}"
            names.append(name)
            wages = p.get("wages", 0)
            e = {"age": {year: p["age"]}, "employment_income": {last: p.get("before", wages), year: wages}, "self_employment_income": {year: p.get("profit", 0)}}
            put = lambda key, variable: e.update({variable: {year: p[key]}}) if key in p else None
            for k in PLANS:
                put(k, NAMES[k] + "_desired")
            put("allowance", "k403b_long_service_catch_up_allowance")
            put("w", "retirement_plan_sponsor_prior_year_fica_wages")
            put("own_w", "self_employed_pension_sponsor_prior_year_fica_wages")
            put("paid_all", "retirement_plan_sponsor_paid_all_prior_year_fica_wages")
            put("own", OWN + "_desired")
            for key in ("social_security_retirement", "social_security_survivors", "is_disabled", "is_ssi_disabled"):
                if key in p and key != "is_ssi_disabled":
                    e[key] = {year: p[key]}
            for key, value in p.get("direct", {}).items():
                e[key] = {year: value}
            if filled:   # as the website stores blanks
                for variable, blank in [("k403b_long_service_catch_up_allowance", 0), ("retirement_plan_sponsor_prior_year_fica_wages", -1), ("k401_sponsor_prior_year_fica_wages", -1), ("k403b_sponsor_prior_year_fica_wages", -1),
                                        ("self_employed_pension_sponsor_prior_year_fica_wages", -1), ("retirement_plan_sponsor_paid_all_prior_year_fica_wages", False), ("roth_catch_up_multiemployer_relief_applies", False),
                                        *[(NAMES[k] + "_desired", 0) for k in PLANS], (OWN + "_desired", 0)]:
                    e.setdefault(variable, {year: blank})
            s["people"][name] = e
        adults = [x for x, p in zip(names, home["people"]) if p["age"] >= 18]
        two = len(adults) >= 2 and not home["people"][1].get("alone")
        alone = [x for x, p in zip(names, home["people"]) if p.get("alone")]
        rest = [x for x in names if x not in alone]
        if home.get("married") and two:
            s["tax_units"][f"h{n}a"] = {"members": rest}
            pairs = [names[:2], *[[x] for x in names[2:]]]
        elif two:
            s["tax_units"].update({f"h{n}a": {"members": [x for x in rest if x != names[1]]}, f"h{n}b": {"members": [names[1]]}})
            pairs = [[x] for x in names]
        else:
            s["tax_units"][f"h{n}a"] = {"members": rest}
            pairs = [[x] for x in names]
        for x in alone:
            s["tax_units"][f"h{n}c"] = {"members": [x]}
        s["marital_units"].update({f"h{n}m{i}": {"members": x} for i, x in enumerate(pairs)})
        s["families"][f"h{n}f"] = {"members": names}
        s["spm_units"][f"h{n}s"] = {"members": names}
        s["households"][f"h{n}h"] = {"members": names, "state_code": {year: home.get("state", "TX")}}
    return s


# Homes in which somebody enters a calculated amount: a run of their own each.
def alone(year):
    L, C = LIMITS[min(year, 2027)][:2]
    base = {"age": 55, "wages": 90000, "profit": 100000, "own": 100000, **A3}
    return {
        "ACTUAL deferrals entered directly: 403(b) at the regular limit + 3,000, own plan": dict(base, t403=L + 3000, direct={"traditional_403b_contributions": L + 3000, "traditional_401k_contributions": 0}),
        "ACTUAL Roth deferrals entered directly: 403(b) at the regular limit + 3,000, own plan": dict(base, r403=L + 3000, direct={"roth_403b_contributions": L + 3000, "roth_401k_contributions": 0}),
        "ACTUAL deferrals entered directly: 401(k) at the regular limit, 403(b) 3,000, own plan": dict(base, t401=L, t403=3000, direct={"traditional_403b_contributions": 3000, "traditional_401k_contributions": L}),
        "SCALE entered as 1: 15,000 in each plan": dict(age=49, wages=90000, **A3, t401=15000, t403=15000, direct={"elective_deferral_contribution_scale": 1}),
    }


YEARS_NAMED = [2004, 2008, 2009, 2024, 2025, 2026, 2027, 2028, 2101]
YEARS_DRAWN = [2004, 2009, 2010, 2025, 2026, 2027, 2028, 2101]


def work(state):
    from policyengine_us import Simulation
    import policyengine_us
    from policyengine_us import CountryTaxBenefitSystem
    done, failed = {}, {}

    def run(label, homes, year, filled=False, people_only=False):
        try:
            sim = Simulation(situation=situation(homes, year, filled))
        except Exception as error:
            failed[label] = repr(error)[:300]
            return
        # households in order, people in order
        counts = [len(h["people"]) for h in homes]
        starts = [sum(counts[:i]) for i in range(len(counts))]
        result = [{} for _ in homes]
        for variable in [*NAMES.values(), OWN]:
            try:
                values = [float(x) for x in sim.calculate(variable, year)]
                for i, (a, c) in enumerate(zip(starts, counts)):
                    result[i][variable] = values[a:a + c]
            except Exception as error:
                failed[f"{label} {variable}"] = repr(error)[:300]
        if year in FULL and not people_only:
            for variable in OTHERS:
                try:
                    values = [float(x) for x in sim.calculate(variable, year, map_to="household")]
                    for i in range(len(homes)):
                        result[i][variable] = values[i]
                except Exception as error:
                    failed[f"{label} {variable}"] = repr(error)[:300]
        done[label] = result
        print("done", label, len(homes), flush=True)

    for year in YEARS_NAMED:
        run(f"named {year}", list(named(year).values()), year)
    homes = drawn()
    for year in YEARS_DRAWN:
        run(f"drawn {year}", [for_year(h, year) for h in homes], year)
    for year in (2026, 2027):
        run(f"filled {year}", [for_year(h, year) for h in homes], year, filled=True, people_only=True)
        for name, person in alone(year).items():
            q = dict(person)
            if "direct" in q and "elective_deferral_contribution_scale" not in q["direct"]:
                for k in PLANS:
                    q.pop(k, None)   # only the actual amounts are entered
            run(f"alone {year} {name}", [dict(people=[q])], year, people_only=True)
    system = CountryTaxBenefitSystem()
    limits = {}
    for year in (2025, 2026, 2027, 2028, 2101):
        p = system.parameters(f"{year}-01-01").gov.irs.gross_income.retirement_contributions
        limits[year] = [float(p.limit.annual_additions), float(getattr(p.limit, "401k"))]
    os.makedirs(OUT, exist_ok=True)
    json.dump(dict(done=done, failed=failed, limits=limits), open(f"{OUT}/{state}.json", "w"))
    import importlib.metadata as meta
    print(state, "package", meta.version("policyengine-core") if "policyengine-core" in {d.metadata["Name"] for d in meta.distributions()} else "?", "limits", limits)
    for k, v in list(failed.items())[:20]:
        print("FAILED", k, v)


# --- the comparison -------------------------------------------------------
def three(result, i):
    x = [result[NAMES[k]][i] for k in PLANS]
    return x[0] + x[1], x[2] + x[3], result.get(OWN, [0] * 99)[i]


def away(result, home, year, reading):
    total = 0.0
    for i, p in enumerate(home["people"]):
        if p["age"] < 18:
            continue
        right = law(p, year, reading)
        got = three(result, i)
        total += sum(abs(g - float(r)) for g, r in zip(got, right))
    return total


def why(home, m, n, year):
    tags = set()
    for i, p in enumerate(home["people"]):
        a, b = three(m, i), three(n, i)
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) > .005:
            tags.add("allowance")
        if abs(a[2] - b[2]) > .005:
            tags.add("own-plan entry" if b[2] > a[2] and p.get("w", 0) > 150000 and p["age"] >= 50 and "own_w" not in p else "2027 dollar limit" if b[2] > a[2] and b[2] > 72000 else "own plan, other")
    return " + ".join(sorted(tags)) or "other output only"


def show(home, year, m, n):
    parts = []
    for i, p in enumerate(home["people"]):
        if p["age"] < 18 and not p.get("wages"):
            parts.append(f"child {p['age']}")
            continue
        f = lambda t: "/".join(f"{x:.2f}" for x in t)
        known = {k: v for k, v in p.items() if k not in ("direct",) and v not in (0, None)}
        parts.append(f"{known} main {f(three(m, i))} now {f(three(n, i))} law A {f(map(float, law(p, year, 'A')))} law B {f(map(float, law(p, year, 'B')))}")
    return " | ".join(parts)


def judge(home, m, n, year):
    """(class, distance main, distance now) for one household in one year."""
    if max(abs(a - b) for i in range(len(home["people"])) for a, b in zip(three(m, i), three(n, i))) < .005:
        return None
    if year > 2027:
        return "PROJECTED", 0, 0
    a = away(m, home, year, "A"), away(n, home, year, "A")
    b = away(m, home, year, "B"), away(n, home, year, "B")
    def side(x):
        d = x[0] - x[1]
        return "ONLY ROUNDING" if max(abs(three(m, i)[j] - three(n, i)[j]) for i in range(len(home["people"])) for j in range(3)) <= 1 else "SAME" if abs(d) <= .02 else "NEARER" if d > 0 else "FURTHER"
    if year < 2009:
        return "UNCLEAR", *a
    if side(a) != side(b):
        return "TWO READINGS", a[0] - a[1], b[0] - b[1]
    return side(a), *a


def compare():
    M, N = (json.load(open(f"{OUT}/{s}.json")) for s in ("MAIN", "NOW"))
    print("limits main", M["limits"], "now", N["limits"])
    print("calculations that stop: main", len(M["failed"]), "now", len(N["failed"]), "only now", [k for k in N["failed"] if k not in M["failed"]][:10])
    print("##### NAMED HOUSEHOLDS: counts by year; the rows with other outputs for 2026 and 2027")
    tally = defaultdict(lambda: [0, 0.0, ""])

    def note(who, cls, amount, name):
        t = tally[who, cls]
        t[0] += 1
        if amount > t[1]:
            t[1], t[2] = amount, name
    everything = Counter()
    for year in YEARS_NAMED:
        homes = named(year)
        ms, ns = M["done"].get(f"named {year}"), N["done"].get(f"named {year}")
        if not ms or not ns:
            print(year, "not calculated"); continue
        still = 0
        for (name, home), m, n in zip(homes.items(), ms, ns):
            got = judge(home, m, n, year)
            changed = [v for v in OTHERS if v in m and v in n and abs(m[v] - n[v]) > .5]
            if not got:
                still += 1
                off = away(n, home, min(year, 2027), "A") if 2009 <= year <= 2027 else 0
                if changed:
                    note("named", "only the limit moves, no amount" if changed == ["self_employed_pension_contribution_limit"] else "OTHER OUTPUTS ONLY", 0, name)
                if off > 1 and False:
                    pass
                continue
            pair = name.startswith("SAME ENTRIES") or name in ("own unrelated business at 55, high employer wages, own entry blank", "own unrelated business at 61, high employer wages, own entry blank")
            cls = "PAIR, SAME ENTRIES" if pair and got[0] in ("NEARER", "FURTHER") else got[0]
            everything[year, cls] += 1
            note("named", cls, max(abs(got[1]), abs(got[2])) if cls == "TWO READINGS" else abs(got[1] - got[2]), f"{year} {name}")
            if year in (2026, 2027):
                print(year, cls, name, "::", {v: [round(m[v], 2), round(n[v], 2)] for v in changed})
        print(year, "named homes that don't move:", still, "of", len(homes))
    print("NAMED totals", dict(everything))
    print("##### HOMES RUN ALONE")
    for year in (2026, 2027):
        for name, person in alone(year).items():
            key = f"alone {year} {name}"
            if key in M["done"] and key in N["done"]:
                print(year, name, "main", [round(x, 2) for x in three(M["done"][key][0], 0)], "now", [round(x, 2) for x in three(N["done"][key][0], 0)], "law A", [round(float(x), 2) for x in law(person, year, "A")], "law B", [round(float(x), 2) for x in law(person, year, "B")])
            else:
                print(year, name, "stopped", M["failed"].get(key), N["failed"].get(key))
    print("##### DRAWN HOUSEHOLDS, seed", SEED, "homes", HOMES)
    base = drawn()
    table = defaultdict(list)
    for year in YEARS_DRAWN:
        ms, ns = M["done"].get(f"drawn {year}"), N["done"].get(f"drawn {year}")
        if not ms or not ns:
            print(year, "not calculated"); continue
        kinds, unmoved, right_main, right_now = Counter(), 0, 0, 0
        for home0, m, n in zip(base, ms, ns):
            home = for_year(home0, year)
            got = judge(home, m, n, year)
            if 2009 <= year <= 2027:
                right_main += away(m, home, year, "A") <= 1; right_now += away(n, home, year, "A") <= 1
            if not got:
                unmoved += 1
                changed = [v for v in OTHERS if v in m and v in n and abs(m[v] - n[v]) > .5]
                if changed:
                    note("drawn", "only the limit moves, no amount" if changed == ["self_employed_pension_contribution_limit"] else "OTHER OUTPUTS ONLY", 0, home["name"])
                continue
            kinds[got[0]] += 1
            note("drawn", got[0], max(abs(got[1]), abs(got[2])) if got[0] == "TWO READINGS" else abs(got[1] - got[2]), f"{year} {home['name']}")
            table[year, got[0], why(home, m, n, year)].append((got, home, m, n))
        print(year, "moved", dict(kinds), "unmoved", unmoved, "within a dollar of reading A: main", right_main, "now", right_now)
    lines = 0
    for (year, cls, kind), rows in sorted(table.items()):
        size = lambda row: abs(row[0][1] - row[0][2]) if row[0][0] not in ("TWO READINGS",) else max(abs(row[0][1]), abs(row[0][2]))
        rows.sort(key=size, reverse=True)
        print(f"KIND {year} {cls} [{kind}] {len(rows)}, largest change of the distance {size(rows[0]):.2f}, sum {sum(map(size, rows)):.2f}")
        for got, home, m, n in rows[:20 if cls in ("FURTHER", "SAME") else 4 if cls == "TWO READINGS" else 2]:
            if year in LIMITS and lines < 170:
                lines += 1
                print("   ", home["name"], home["state"], f"{got[1]:.2f} {got[2]:.2f}", show(home, year, m, n)[:900], {v: [round(m[v], 2), round(n[v], 2)] for v in ("adjusted_gross_income", "income_tax", "household_net_income") if v in m})
    print("##### TALLY over the years with a settled law (2009 to 2027); UNCLEAR is before 2009, PROJECTED after 2027")
    for key, (count, amount, name) in sorted(tally.items()):
        print(*key, "| number", count, "| largest", round(amount, 2), "|", name)
    print("##### BLANKS STORED AT THEIR DEFAULTS, as the website does")
    for year in (2026, 2027):
        for s, data in (("main", M), ("now", N)):
            a, b = data["done"].get(f"drawn {year}"), data["done"].get(f"filled {year}")
            if a and b:
                worst = max(abs(x - y) for p, q in zip(a, b) for i in range(len(p[OWN])) for x, y in zip(three(p, i), three(q, i)))
                print(year, s, "largest difference between blank and filled", round(worst, 4))
            else:
                print(year, s, "not calculated")


if sys.argv[1] == "compare":
    compare()
elif sys.argv[1] == "law":   # a check of the rules above, without the package
    for year in (2026, 2027):
        for name, home in named(year).items():
            print(year, name, *[[round(float(x), 2) for x in law(p, year, r)] for p in home["people"] if p["age"] >= 18 for r in "AB"])
else:
    work(sys.argv[1])
