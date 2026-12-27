"""On a GitHub runner: draw Kentucky couples, work out the lawful payment from the rules, and compare three trees of policyengine-us.
main = the main commit, now = main plus the change (tree proved), old = the last released version. Prints counts and at most 200 rows."""
import copy, json, os, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent
OLD = "adf8e54a8676db7c5f2c46bf21fdad6284bba4dd"
ONE, TWO = 994.0, 1491.0
STD = {"PCH": 1610.0, "FCH": 1166.0, "CIS": 1514.0, "CARETAKER": 1056.0}
HOMES, CARE = {"PCH", "FCH"}, {"PCH", "FCH", "CIS"}
NEAR = 0.02


# ---------------------------------------------------------------- the law, apart from the model
def federal(earned, unearned):
    """Countable income for SSI: $20, then $65 and half of the rest of earnings."""
    left = max(20 - unearned, 0)
    return max(unearned - 20, 0) + max(earned - left - 65, 0) / 2


def kentucky(earned, unearned):
    """Section 8(8) and MS 2000 C: no $20, but $65 and half of the rest of earnings."""
    return unearned + max(earned - 65, 0) / 2


def one_household(where_):
    """20 CFR 416.1801(c), 416.1132(a), 416.201: spouses share one unless somebody lives in a care home; a family care home isn't an institution."""
    return not (set(where_) & HOMES) or list(where_) == ["FCH", "FCH"]


def law_ssi(c, together):
    e, u = c["wages"], [a + b for a, b in zip(c["ss"], c["pension"])]
    gets = [t and s for t, s in zip(c["take"], c["status"])]
    alone = [max(ONE - federal(e[i], u[i]), 0.0) for i in (0, 1)]
    out = [0.0, 0.0]
    for i in (0, 1):
        o = 1 - i
        if not gets[i]:
            continue
        if not together:
            out[i] = alone[i]
        elif gets[o]:
            out[i] = max(TWO - federal(sum(e), sum(u)), 0.0) / 2
        else:  # 20 CFR 416.1163(b), (d), (e)(2)
            for_children = sum(max(TWO - ONE - k, 0) for k in c["kids"])
            unearned = max(u[o] - for_children, 0)
            earned = max(e[o] - max(for_children - u[o], 0), 0)
            deemed = alone[i]
            if unearned + earned > TWO - ONE:
                deemed = min(alone[i], TWO - federal(e[i] + earned, u[i] + unearned))
            out[i] = max(deemed, 0.0)
    return out


def law_payment(c, ssi, two_homes=False, part_e=False):
    cat, before, e, u = c["cat"], c["before"], c["wages"], [a + b for a, b in zip(c["ss"], c["pension"])]
    joint = kentucky(sum(e), sum(u)) + sum(ssi)
    own = [kentucky(e[i], u[i]) + ssi[i] for i in (0, 1)]
    if cat == ["CARETAKER", "CARETAKER"]:  # section 9(1)(c)3, 9(2), MS 2400 A
        return [max(1606 - joint, 0) / 2] * 2
    same = cat[0] == cat[1] and cat[0] in CARE and not two_homes
    out = [0.0, 0.0]
    for i in (0, 1):
        o = 1 - i
        if cat[i] == "CARETAKER":
            if part_e and cat[o] in CARE:
                first = not (set(before) & HOMES) if cat[o] in HOMES else before[o] != "CIS"
                out[i] = 1056 - (joint / 2 if first else own[i])
            else:  # section 9(1)(c)2, MS 2400 A
                out[i] = 1552 - joint
        elif cat[i] in CARE:
            if two_homes:
                first = False
            elif same:  # C.2
                first = not (before[0] in CARE and before[1] in CARE)
            elif cat[i] in HOMES:  # D.1, E
                first = not (set(before) & HOMES)
            else:  # G.1
                first = before[i] != "CIS"
            out[i] = STD[cat[i]] - (joint / 2 if first else own[i])
    if same and min(out) <= 0:  # C.5, section 8(7)
        out = [STD[cat[0]] - joint / 2] * 2
    return [max(x, 0.0) for x in out]


def single_law(c):
    ssi = max(ONE - federal(c["wages"][0], c["ss"][0] + c["pension"][0]), 0.0) if c["take"][0] else 0.0
    return [ssi], [max(STD[c["cat"][0]] - kentucky(c["wages"][0], c["ss"][0] + c["pension"][0]) - ssi, 0.0)]


# ---------------------------------------------------------------- made-up households
def couple(cat, before=None, ss=(0, 0), pension=(0, 0), wages=(0, 0), take=(True, True), status=(True, True), kids=(), young=False):
    return dict(cat=list(cat), before=list(before or cat), ss=list(ss), pension=list(pension), wages=list(wages), take=list(take), status=list(status), kids=list(kids), young=young)


def draw(rng, cat, before=None, take=0.12, **more):
    def ss():
        return 0 if rng.random() < 0.2 else rng.choice([rng.randrange(1, 1100), rng.randrange(700, 1800), rng.randrange(1500, 3200), rng.choice([20, 497, 517, 994, 1014, 1056, 1166, 1511, 1514, 1552, 1606, 1610])])
    def wage():
        return 0 if rng.random() < 0.72 else rng.choice([rng.randrange(1, 90), rng.randrange(50, 4000), rng.randrange(1500, 4200)])
    pension = lambda: rng.randrange(1, 900) if rng.random() < 0.12 else 0
    return couple(cat, before, (ss(), ss()), (pension(), pension()), (wage(), wage()), (rng.random() >= take, rng.random() >= take), **more)


def groups(seed=132271227):
    rng = random.Random(seed)
    kinds = ["PCH", "FCH", "CIS", "CARETAKER", "NONE"]
    pairs = [[a, b] for a in kinds for b in kinds if (a, b) != ("NONE", "NONE")]
    care = [p for p in pairs if set(p) & CARE]
    other = [p for p in care if not (p[0] == p[1] and p[0] in ("PCH", "CIS"))]
    home_before = [["NONE", "NONE"], ["CARETAKER", "NONE"], ["CARETAKER", "CARETAKER"]]
    out = {}
    # mode: how the category is entered; ssi: which SSI is entered
    def put(name, homes, mode="year", entry=None, facts=("as drawn",)):
        out[name] = dict(homes=homes, mode=mode, entry=entry, facts=list(facts))
    singles = [draw(rng, [rng.choice(kinds[:4]), "NONE"]) for _ in range(1000)]
    put("T1 single residents", singles, "single", facts=["single"])
    put("T2 couples, same arrangement all year", [draw(rng, rng.choice(pairs)) for _ in range(3000)])
    put("T3 couples, October entered, November paid", [draw(rng, rng.choice(pairs), [rng.choice(kinds), rng.choice(kinds)]) for _ in range(3000)], "moved")
    jan = [draw(rng, rng.choice(pairs), rng.choice(home_before) if rng.random() < 0.6 else [rng.choice(kinds), rng.choice(kinds)]) for _ in range(2000)]
    put("T4 couples in January, December entered for everyone", jan, "december")
    kids = []
    for _ in range(2000):
        a = rng.choice(["CARETAKER", "CIS"])
        c = draw(rng, [a, rng.choice(["NONE", "NONE", "CIS", "CARETAKER"])], take=0)
        if c["cat"] == ["CARETAKER", "CARETAKER"]:
            c["cat"][1] = "NONE"
            c["before"] = list(c["cat"])
        c["take"] = [True, False]
        c["kids"] = [rng.choice([0, 0, 0, rng.randrange(20, 600)]) for _ in range(rng.choice([1, 1, 2, 3]))]
        kids.append(c)
    put("T5 children beside a spouse who doesn't take up SSI", kids)
    put("T6 couples, SSI entered for both", [draw(rng, rng.choice(pairs)) for _ in range(1500)], "year", "both")
    arrive = [draw(rng, rng.choice(care), rng.choice(home_before)) for _ in range(2000)]
    put("K1 January, nobody in the run enters December", arrive, "bare january", facts=["arrives", "was there"])
    put("K2 January, only another household enters December", arrive, "other january", facts=["arrives", "was there"])
    put("K3 November, nobody in the run enters October", arrive, "bare november", facts=["arrives", "was there"])
    put("K4 November, only another household enters October", arrive, "other november", facts=["arrives", "was there"])
    def could_both(cats, n):
        got = []
        while len(got) < n:
            c = draw(rng, rng.choice(cats), take=0)
            x = law_ssi(c, one_household(c["before"]))
            if min(x) > 0:
                got.append(c)
        return got
    same = could_both([["PCH", "PCH"], ["CIS", "CIS"]], 2000)
    put("K5a same personal care home or both in community integration, SSI entered for one, the other gets none", [dict(c, take=[True, False]) for c in same], "year", "first")
    put("K5b the same couples, the other's SSI is left out", same, "year", "first")
    rest = could_both([p for p in other if p[0] != "NONE" and p[1] != "NONE"] + [["CARETAKER", "CARETAKER"]] + [["FCH", "FCH"]] * 4, 2000)
    put("K6a other couples with two arrangements, SSI entered for one, the other gets none", [dict(c, take=[True, False]) for c in rest], "year", "first")
    put("K6b the same couples, the other's SSI is left out", rest, "year", "first")
    for k in ("PCH", "FCH"):
        put(f"K7 {k} for both spouses in one household entry", [draw(rng, [k, k], take=0.05) for _ in range(2000)], facts=["as drawn", "two homes"])
    put("K8 caretaker services beside a spouse in care", [draw(rng, ["CARETAKER", rng.choice(["PCH", "FCH", "CIS"])]) for _ in range(2000)], facts=["as drawn", "part E"])
    high = [couple(["PCH", "PCH"], ss=(rng.randrange(1611, 3230), rng.randrange(0, 1010))) for _ in range(1000)]
    put("N1 same personal care home, one spouse above the standard, the other with SSI", high, facts=["as drawn", "living apart"])
    put("N2 spouse at home without lawful status", [draw(rng, [rng.choice(["PCH", "FCH", "CIS"]), "NONE"], take=0, status=[True, False]) for _ in range(1000)])
    put("N3 younger spouse at home who isn't disabled", [draw(rng, [rng.choice(kinds[:4]), "NONE"], young=True) for _ in range(500)], facts=["none"])
    put("N4 two caretaker spouses, only one takes up SSI", [dict(draw(rng, ["CARETAKER", "CARETAKER"], take=0), take=[True, False]) for _ in range(1000)])
    return out


def law(c, fact, entry):
    if fact == "single":
        return single_law(c)
    c = dict(c)
    if fact == "was there":
        c["before"] = list(c["cat"])
    apart = fact in ("two homes", "living apart")
    ssi = law_ssi(c, False if apart else one_household(c["before"]))
    return ssi, law_payment(c, ssi, two_homes=apart, part_e=fact == "part E")


# ---------------------------------------------------------------- the model
MONTH = {"year": "2026-06", "single": "2026-06", "moved": "2026-11", "december": "2026-01", "bare january": "2026-01", "other january": "2026-01", "bare november": "2026-11", "other november": "2026-11"}


def situation(homes, mode, entry):
    month = MONTH[mode]
    prior = {"moved": "2026-10", "other november": "2026-10", "december": "2025-12", "other january": "2025-12"}.get(mode)
    s = {k: {} for k in ("people", "households", "marital_units", "tax_units", "spm_units", "families")}
    def unit(n, names):
        s["households"][f"h{n}"] = {"members": names, "state_code": {"2025": "KY", "2026": "KY"}}
        for k in ("tax_units", "spm_units", "families"):
            s[k][f"u{n}"] = {"members": names}
    for n, c in enumerate(homes):
        names = []
        amounts = law_ssi(c, one_household(c["before"])) if entry else None
        for i in (0,) if mode == "single" else (0, 1):
            p = {"age": {"2025": 70, "2026": 50 if c["young"] and i else 70}, "social_security_retirement": {"2026": round(12 * c["ss"][i], 2)}, "taxable_pension_income": {"2026": round(12 * c["pension"][i], 2)},
                 "employment_income": {"2026": round(12 * c["wages"][i], 2)}}
            hidden = entry == "first" and i == 1
            if not c["take"][i] and not hidden:
                p["takes_up_ssi_if_eligible"] = {"2026": False}
            if not c["status"][i]:
                p["immigration_status"] = {"2026": "UNDOCUMENTED"}
            if mode in ("year", "single"):
                p["ky_ssp_category"] = {f"2026-{m:02d}": c["cat"][i] for m in range(1, 13)}
            else:
                p["ky_ssp_category"] = {month: c["cat"][i]}
                if mode in ("moved", "december"):
                    p["ky_ssp_category"][prior] = c["before"][i]
            if entry == "both" or (entry == "first" and i == 0):
                p["ssi"] = {month: round(amounts[i], 2)}
            names.append(f"p{n}_{i}")
            s["people"][names[-1]] = p
        s["marital_units"][f"m{n}"] = {"members": list(names)}
        for k, income in enumerate(c["kids"]):
            s["people"][f"k{n}_{k}"] = {"age": {"2025": 9, "2026": 10}, "social_security_survivors": {"2026": 12 * income}}
            s["marital_units"][f"mk{n}_{k}"] = {"members": [f"k{n}_{k}"]}
            names.append(f"k{n}_{k}")
        unit(n, names)
    if mode.startswith("other"):
        s["people"]["else"] = {"age": {"2025": 70, "2026": 70}, "ky_ssp_category": {prior: "FCH", month: "FCH"}}
        s["marital_units"]["melse"] = {"members": ["else"]}
        unit("else", ["else"])
    return s


def model(homes, mode, entry):
    from policyengine_us import Simulation
    month = MONTH[mode]
    sim = Simulation(situation=situation(homes, mode, entry))
    values = {v: [float(x) for x in sim.calculate(v, month)] for v in ("ssi", "ky_ssp", "ky_ssp_eligible")}
    rows, at = [], 0
    for c in homes:
        size = 1 if mode == "single" else 2
        rows.append({v: values[v][at:at + size] for v in values})
        at += size + len(c["kids"])
    return rows


def T(*a, **k):
    return couple(*a, **k)


CT, NO = "CARETAKER", "NONE"
# label, couple, mode, entry, facts, Kentucky's payment by hand (None: from the calculator only)
TABLE = [
    ("Two caretaker spouses, no income", T([CT, CT]), "year", None, "as drawn", [57.5, 57.5]),
    ("Two caretaker spouses, SS $1,457 and $0", T([CT, CT], ss=(1457, 0)), "year", None, "as drawn", [47.5, 47.5]),
    ("Two caretaker spouses, SS $1,550 and $0", T([CT, CT], ss=(1550, 0)), "year", None, "as drawn", [28, 28]),
    ("Two caretaker spouses, SS $700 each", T([CT, CT], ss=(700, 700)), "year", None, "as drawn", [47.5, 47.5]),
    ("Two caretaker spouses, no income, only the first takes up SSI", T([CT, CT], take=(True, False)), "year", None, "as drawn", [306, 306]),
    ("Caretaker, spouse at home, no income", T([CT, NO]), "year", None, "as drawn", [61, 0]),
    ("Caretaker, spouse at home SS $1,000", T([CT, NO], ss=(0, 1000)), "year", None, "as drawn", [41, 0]),
    ("Caretaker, spouse at home doesn't take up SSI", T([CT, NO], take=(True, False)), "year", None, "as drawn", [558, 0]),
    ("Caretaker, spouse at home SS $900 without SSI, one child", T([CT, NO], ss=(0, 900), take=(True, False), kids=(0,)), "year", None, "as drawn", [0, 0]),
    ("PCH from November, spouse at home SS $3,100: November", T(["PCH", NO], [NO, NO], ss=(0, 3100)), "moved", None, "as drawn", [60, 0]),
    ("The same in December", T(["PCH", NO], ss=(0, 3100)), "moved", None, "as drawn", [616, 0]),
    ("Same PCH from November, SS $1,500 and $300: November", T(["PCH", "PCH"], [NO, NO], ss=(1500, 300)), "moved", None, "as drawn", [710, 710]),
    ("The same in December", T(["PCH", "PCH"], ss=(1500, 300)), "moved", None, "as drawn", [110, 596]),
    ("PCH, spouse at home, no income", T(["PCH", NO]), "year", None, "as drawn", [616, 0]),
    ("PCH, spouse at home SS $1,988", T(["PCH", NO], ss=(0, 1988)), "year", None, "as drawn", [616, 0]),
    ("PCH SS $1,014, spouse at home", T(["PCH", NO], ss=(1014, 0)), "year", None, "as drawn", [596, 0]),
    ("PCH SS $1,500, spouse at home", T(["PCH", NO], ss=(1500, 0)), "year", None, "as drawn", [110, 0]),
    ("PCH, spouse at home without lawful status SS $1,000", T(["PCH", NO], ss=(0, 1000), status=(True, False)), "year", None, "as drawn", [616, 0]),
    ("PCH and FCH, no income", T(["PCH", "FCH"]), "year", None, "as drawn", [616, 172]),
    ("PCH and FCH, SS $800 each", T(["PCH", "FCH"], ss=(800, 800)), "year", None, "as drawn", [596, 152]),
    ("PCH SS $1,500, FCH SS $1,050", T(["PCH", "FCH"], ss=(1500, 1050)), "year", None, "as drawn", [110, 116]),
    ("PCH wages $2,000, FCH wages $1,000", T(["PCH", "FCH"], wages=(2000, 1000)), "year", None, "as drawn", [606, 162]),
    ("FCH SS $843.96, PCH no income", T(["FCH", "PCH"], ss=(843.96, 0)), "year", None, "as drawn", [152, 616]),
    ("CIS and FCH, SS $800 each", T(["CIS", "FCH"], ss=(800, 800)), "year", None, "as drawn", [500, 152]),
    ("CIS and caretaker, SS $800 each", T(["CIS", CT], ss=(800, 800)), "year", None, "as drawn", [714, 0]),
    ("CIS and caretaker, no income", T(["CIS", CT]), "year", None, "as drawn", [768.5, 61]),
    ("PCH and caretaker, no income", T(["PCH", CT]), "year", None, "as drawn", [616, 0]),
    ("Caretaker without SSI, FCH no income", T([CT, "FCH"], take=(False, True)), "year", None, "as drawn", [558, 172]),
    ("The same by part E", T([CT, "FCH"], take=(False, True)), "year", None, "part E", [1056, 172]),
    ("CIS from June, SS $600, spouse at home $1,800: first month", T(["CIS", NO], [NO, NO], ss=(600, 1800)), "moved", None, "as drawn", [314, 0]),
    ("The same in the next month", T(["CIS", NO], ss=(600, 1800)), "moved", None, "as drawn", [914, 0]),
    ("CIS, spouse at home SS $1,000 without SSI, one child", T(["CIS", NO], ss=(0, 1000), take=(True, False), kids=(0,)), "year", None, "as drawn", None),
    ("CIS, spouse at home SS $1,252.50 without SSI, one child", T(["CIS", NO], ss=(0, 1252.5), take=(True, False), kids=(0,)), "year", None, "as drawn", [758.5, 0]),
    ("CIS, spouse at home SS $1,988 without SSI, three children", T(["CIS", NO], ss=(0, 1988), take=(True, False), kids=(0, 0, 0)), "year", None, "as drawn", [520, 0]),
    ("Same PCH, no income", T(["PCH", "PCH"]), "year", None, "as drawn", [616, 616]),
    ("Same PCH, SS $1,000 and $600", T(["PCH", "PCH"], ss=(1000, 600)), "year", None, "as drawn", [596, 596]),
    ("Same PCH, SS $900 and $1,128", T(["PCH", "PCH"], ss=(900, 1128)), "year", None, "as drawn", [596, 482]),
    ("Same PCH, wages $2,000 and $1,000", T(["PCH", "PCH"], wages=(2000, 1000)), "year", None, "as drawn", [606, 606]),
    ("Same PCH, SS $2,604 and $0", T(["PCH", "PCH"], ss=(2604, 0)), "year", None, "as drawn", [0, 0]),
    ("Same PCH, SS $2,300 and $600", T(["PCH", "PCH"], ss=(2300, 600)), "year", None, "as drawn", [0, 0]),
    ("Same PCH, SS $2,000 and $1,100", T(["PCH", "PCH"], ss=(2000, 1100)), "year", None, "as drawn", [60, 60]),
    ("Same FCH, SS $600 and $300", T(["FCH", "FCH"], ss=(600, 300)), "year", None, "as drawn", [260.5, 560.5]),
    ("Same FCH, no income and SS $900 without SSI", T(["FCH", "FCH"], ss=(0, 900), take=(True, False)), "year", None, "as drawn", [555, 266]),
    ("Two PCH in one entry, SS $1,700 and $1,000", T(["PCH", "PCH"], ss=(1700, 1000)), "year", None, "two homes", [0, 596]),
    ("Two FCH in one entry, SS $900 and $100", T(["FCH", "FCH"], ss=(900, 100)), "year", None, "two homes", [152, 152]),
    ("Same FCH, SSI $431 entered for the first, SS $1,080 for the second, who gets no SSI", T(["FCH", "FCH"], ss=(0, 1080), take=(True, False)), "year", "first", "as drawn", [735, 86]),
    ("The same, takes_up false entered (both amounts)", T(["FCH", "FCH"], ss=(0, 1080), take=(True, False)), "year", "both", "as drawn", [735, 86]),
    ("Same FCH, SSI $215.50 entered for the first only, SS $1,080 for the second", T(["FCH", "FCH"], ss=(0, 1080)), "year", "first", "as drawn", [410.5, 410.5]),
    ("Same PCH, SSI $994 entered for the first only, SS $500 for the second", T(["PCH", "PCH"], ss=(0, 500)), "year", "first", "as drawn", [616, 596]),
    ("PCH in January, December not entered, spouse at home SS $3,100, arrives", T(["PCH", NO], [NO, NO], ss=(0, 3100)), "bare january", None, "as drawn", [60, 0]),
    ("The same, was there before", T(["PCH", NO], [NO, NO], ss=(0, 3100)), "bare january", None, "was there", [616, 0]),
    ("The same, another household enters December, arrives", T(["PCH", NO], [NO, NO], ss=(0, 3100)), "other january", None, "as drawn", [60, 0]),
    ("The same, another household enters December, was there", T(["PCH", NO], [NO, NO], ss=(0, 3100)), "other january", None, "was there", [616, 0]),
    ("Same PCH, SS $1,700 and $0", T(["PCH", "PCH"], ss=(1700, 0)), "year", None, "as drawn", [263, 263]),
    ("PCH and FCH in November, only another household enters October, SS $2,000 and $0, arrives", T(["PCH", "FCH"], [NO, NO], ss=(2000, 0)), "other november", None, "as drawn", [610, 166]),
    ("The same, was there before", T(["PCH", "FCH"], [NO, NO], ss=(2000, 0)), "other november", None, "was there", [0, 172]),
    ("PCH without SSI, spouse at home, only another household enters December, arrives", T(["PCH", NO], [NO, NO], take=(False, True)), "other january", None, "as drawn", [1113, 0]),
    ("The same, was there before", T(["PCH", NO], [NO, NO], take=(False, True)), "other january", None, "was there", [1610, 0]),
    ("PCH in January, December not entered, takes up no SSI, spouse at home SS $3,220, arrives", T(["PCH", NO], [NO, NO], ss=(0, 3220), take=(False, True)), "bare january", None, "as drawn", [0, 0]),
    ("CIS, spouse at home without lawful status, no income", T(["CIS", NO], status=(True, False)), "year", None, "as drawn", [520, 0]),
    ("Same CIS, SSI $745.50 entered for the first only, no income", T(["CIS", "CIS"]), "year", "first", "as drawn", [768.5, 768.5]),
    ("Both CIS, SS $700 each", T(["CIS", "CIS"], ss=(700, 700)), "year", None, "as drawn", [758.5, 758.5]),
    ("Same PCH, SS $700 each and wages of $100 each", T(["PCH", "PCH"], ss=(700, 700), wages=(100, 100)), "year", None, "as drawn", None),
]

if len(sys.argv) > 1 and sys.argv[1] == "work":
    _, _, wanted, target = sys.argv
    wanted = json.loads(pathlib.Path(wanted).read_text())
    result = {}
    for name, g in wanted.items():
        began = time.time()
        if name == "TABLE":
            result[name] = [model([c], mode, entry)[0] for _, c, mode, entry, _, _ in g]
        elif name == "ALONE":
            result[name] = {k: [model([c], x["mode"], x["entry"])[0]["ky_ssp"] for c in x["homes"]] for k, x in g.items()}
        else:
            result[name] = model(g["homes"], g["mode"], g["entry"])
        print("  ", name[:70], round(time.time() - began), "s", flush=True)
    if "TABLE" in wanted:
        two = [couple(["PCH", NO], [NO, NO], ss=(0, 3100)), couple(["PCH", "PCH"], [NO, NO], ss=(1500, 300))]
        for label, homes in (("first alone", two[:1]), ("second alone", two[1:]), ("both in one run", two)):
            print("EXAMPLE January, December entered as NONE for all:", label, [x["ky_ssp"] for x in model(homes, "december", None)], flush=True)
        s = couple(["PCH", NO], wages=(39419.99 / 12, 0))
        t = situation([s], "single", None)
        t["people"]["p0_0"]["employment_income"] = {"2026": 39419.99}
        from policyengine_us import Simulation
        sim = Simulation(situation=t)
        print("EXAMPLE single PCH, wages $39,419.99 a year: eligible", sim.calculate("ky_ssp_eligible", "2026-06"), "payment", sim.calculate("ky_ssp", "2026-06"), "needs allowance", sim.calculate("ky_ssp_personal_needs_allowance", "2026-06"), flush=True)
    pathlib.Path(target).write_text(json.dumps(result))
    sys.exit(0)

# ---------------------------------------------------------------- the driver
BASE = (HERE / "base").read_text().split()[0]
TREES = {}


def sh(*a, **k):
    return subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, **k).stdout.strip()


for label, sha in (("main", BASE), ("now", BASE), ("old", OLD)):
    tree = f"/w/tree-{label}"
    sh("git", "init", "-q", tree)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    sh("git", "-C", tree, "checkout", "-q", "FETCH_HEAD")
    if label == "now":
        sh("git", "-C", tree, "apply", "--index", HERE / "change.patch")
        have = sh("git", "-C", tree, "write-tree")
        assert have == (HERE / "tree.txt").read_text().split()[0], "another tree"
        print("now: main plus the change, tree", have, "is the commit's tree", flush=True)
    print(label, sh("git", "-C", tree, "rev-parse", "HEAD"), flush=True)
    TREES[label] = tree


def work(wanted, tag, labels=("main", "now", "old")):
    pathlib.Path(f"/w/{tag}.json").write_text(json.dumps(wanted))
    answers = {}
    me = str(pathlib.Path(__file__).resolve())
    for label in labels:
        print("##", tag, label, flush=True)
        code = f"import sys\nsys.path[:0] = [{CORE!r}, {TREES[label]!r}]\nsys.argv = [{me!r}, 'work', '/w/{tag}.json', '/w/{tag}-{label}.json']\nexec(compile(open({me!r}).read(), {me!r}, 'exec'), {{'__name__': '__main__', '__file__': {me!r}}})"
        subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
        answers[label] = json.loads(pathlib.Path(f"/w/{tag}-{label}.json").read_text())
    return answers


G = groups()
rng = random.Random(5)
alone = {}
for name in ("T2 couples, same arrangement all year", "T4 couples in January, December entered for everyone", "T3 couples, October entered, November paid"):
    alone[name] = dict(mode=G[name]["mode"], entry=None, picks=sorted(rng.sample(range(len(G[name]["homes"])), 15)))
    alone[name]["homes"] = [G[name]["homes"][n] for n in alone[name]["picks"]]
wanted = {k: dict(homes=g["homes"], mode=g["mode"], entry=g["entry"]) for k, g in G.items()}
ANS = work({**wanted, "TABLE": TABLE, "ALONE": alone}, "first")

gap = lambda x, y: sum(abs(a - b) for a, b in zip(x, y))
total = lambda x, y: abs(sum(x) - sum(y))
printed = 0


def compare(name, g, answers, base="main", rows_wanted=2, quiet=False):
    global printed
    best = {}
    for fact in g["facts"]:
        if fact == "none":
            moved = [gap(answers[base][name][n]["ky_ssp"], answers["now"][name][n]["ky_ssp"]) for n in range(len(g["homes"]))]
            print(f"\n## {name} | against {base}: {len(moved)} homes, {sum(m > NEAR for m in moved)} move, most a month {max(moved):.2f}")
            continue
        n_ = dict.fromkeys(["right in both", "only now", "only " + base, "neither", "further by spouse", "nearer by spouse", "further in total", "nearer in total", "moved", "neither, payment as on " + base, "neither, nearer", "neither, follows the model's larger SSI", "eligible only now right", "eligible only " + base + " right",
                            "SSI+payment: right in both", "SSI+payment: only now", "SSI+payment: only " + base, "SSI+payment: neither", "SSI+payment: further", "SSI+payment: nearer", "SSI+payment: further in total", "SSI+payment: nearer in total"], 0)
        most = dict(spouse=(0.0, None), total=(0.0, None), both=(0.0, None), bothtotal=(0.0, None))
        rows, by, pair = [], {}, {}
        for n, c in enumerate(g["homes"]):
            ssi, due = law(c, fact, g["entry"])
            a, b = answers[base][name][n], answers["now"][name][n]
            x, y = a["ky_ssp"], b["ky_ssp"]
            ok_x, ok_y = gap(x, due) < NEAR, gap(y, due) < NEAR
            n_[["neither", "only now", "only " + base, "right in both"][2 * ok_x + ok_y]] += 1
            n_["moved"] += gap(x, y) > NEAR
            for word, f in (("spouse", gap), ("total", total)):
                d = f(y, due) - f(x, due)
                key = "by spouse" if word == "spouse" else "in total"
                n_["further " + key] += d > NEAR
                n_["nearer " + key] += d < -NEAR
                if d > most[word][0] + 1e-6:
                    most[word] = (d, n)
            if not ok_y:
                n_["neither, payment as on " + base] += (not ok_x) and gap(x, y) < NEAR
                n_["neither, nearer"] += (not ok_x) and gap(y, due) < gap(x, due) - NEAR
                if fact not in ("single", "two homes", "living apart", "part E") and len(due) == 2:
                    larger = [max(p, q) if all(c["take"]) and all(c["status"]) else p for p, q in zip(ssi, b["ssi"])]
                    c2 = dict(c, before=list(c["cat"])) if fact == "was there" else c
                    n_["neither, follows the model's larger SSI"] += gap(law_payment(c2, larger), y) < NEAR
            due_e = [float(v > 0.0005) for v in due]
            n_["eligible only now right"] += b["ky_ssp_eligible"] == due_e != a["ky_ssp_eligible"]
            n_["eligible only " + base + " right"] += a["ky_ssp_eligible"] == due_e != b["ky_ssp_eligible"]
            sx, sy, sd = ([p + q for p, q in zip(v[0], v[1])] for v in ((a["ssi"], x), (b["ssi"], y), (ssi, due)))
            n_["SSI+payment: " + ["neither", "only now", "only " + base, "right in both"][2 * (gap(sx, sd) < NEAR) + (gap(sy, sd) < NEAR)]] += 1
            d = gap(sy, sd) - gap(sx, sd)
            n_["SSI+payment: further"] += d > NEAR
            n_["SSI+payment: nearer"] += d < -NEAR
            if d > most["both"][0] + 1e-6:
                most["both"] = (d, n)
            w = total(sy, sd) - total(sx, sd)
            n_["SSI+payment: further in total"] += w > NEAR
            n_["SSI+payment: nearer in total"] += w < -NEAR
            if w > most["bothtotal"][0] + 1e-6:
                most["bothtotal"] = (w, n)
            k = "/".join(c["cat"][:len(due)])
            here = dict(spouse=gap(y, due) - gap(x, due), total=total(y, due) - total(x, due), bothtotal=w)
            for word, v in here.items():
                if v > max(pair.get((k, word), (NEAR, 0))[0], NEAR):
                    pair[k, word] = (v, n)
            row = by.setdefault(k, [0, 0, 0, 0, 0, 0, 0.0])
            row[0] += 1
            row[1] += ok_y and not ok_x
            row[2] += ok_x and not ok_y
            d = gap(y, due) - gap(x, due)
            row[3] += d > NEAR
            row[4] += d < -NEAR
            row[5] += total(y, due) > total(x, due) + NEAR
            row[6] = max(row[6], d)
            if d > NEAR or total(y, due) > total(x, due) + NEAR:
                rows.append((d, total(y, due) - total(x, due), n, ssi, due, x, y))
        best[fact] = pair
        if quiet:
            print(f"   {name[:60]} | {fact} | {len(g['homes'])} homes, most a month: by spouse {most['spouse'][0]:.2f}, in total {most['total'][0]:.2f}")
        else:
            print(f"\n## {name} | fact: {fact} | against {base} | {len(g['homes'])} homes")
            print("  ", {k: v for k, v in n_.items() if v})
            print(f"   most further a month: by spouse {most['spouse'][0]:.2f}, in total {most['total'][0]:.2f}, SSI and payment by spouse {most['both'][0]:.2f}, in total {most['bothtotal'][0]:.2f}")
            if base == "main" and name[0] in "KN":
                for k, r in sorted(by.items()):
                    print("    ", k, "homes", r[0], "only now", r[1], "only main", r[2], "further", r[3], "nearer", r[4], "further in total", r[5], "most", round(r[6], 2))
        for d, t, n, ssi, due, x, y in sorted(rows, key=lambda r: -r[0])[:rows_wanted]:
            if printed < 190:
                printed += 1
                c = {k: v for k, v in g["homes"][n].items() if k not in ("status", "young") and v != [0, 0] and v != [] and v != [True, True]}
                print("   ", round(d, 2), round(t, 2), c, "ssi", [round(v, 2) for v in ssi], "law", [round(v, 2) for v in due], base, [round(v, 2) for v in x], "now", [round(v, 2) for v in y])
    return best


print("\n#### EXAMPLES: SSI in the model now | payment old | main | now | law (hand)")
for (label, c, mode, entry, fact, hand), o, a, b in zip(TABLE, ANS["old"]["TABLE"], ANS["main"]["TABLE"], ANS["now"]["TABLE"]):
    ssi, due = law(c, fact, entry)
    if hand is not None:
        assert gap(hand, due) < 0.005, (label, hand, due)
    f = lambda v: " / ".join(f"{x:.2f}" for x in v)
    print(f"{label} | {f(b['ssi'])} | {f(o['ky_ssp'])} | {f(a['ky_ssp'])} | {f(b['ky_ssp'])} | {f(due)} | {'right' if gap(b['ky_ssp'], due) < NEAR else 'NOT'} | ssi main {f(a['ssi'])}")
print("\n#### ALONE AND TOGETHER")
for k, x in alone.items():
    for label in ("main", "now"):
        off = [n for n, v in zip(x["picks"], ANS[label]["ALONE"][k]) if gap(v, ANS[label][k][n]["ky_ssp"]) > NEAR]
        print(k, label, len(x["picks"]), "couples alone and in one run, different:", off)

BEST = {}
for name, g in G.items():
    BEST[name] = compare(name, g, ANS)
print("\n######## against the last released version")
for name, g in G.items():
    compare(name, g, ANS, base="old", rows_wanted=1)

# ---------------------------------------------------------------- the largest amounts: climb from the worst homes
print("\n######## climbing to the largest amounts")
pools = {}
for name, best in BEST.items():
    for fact, pair in best.items():
        for (k, word), (v, n) in pair.items():
            if word == "bothtotal" and name[:2] not in ("T2", "T3", "T5") or name.startswith("K4") or name.startswith("K1") and word == "total":
                continue
            pools[f"{name[:52]} @{fact} @{word} @{k}"] = dict(homes=[G[name]["homes"][n]], mode=G[name]["mode"], entry=G[name]["entry"], facts=[fact], word=word, name=name)
print(len(pools), "starting homes")
rng = random.Random(77)
FINAL = []
CRITICAL = [0, 20, 65, 85, 400, 497, 517, 616, 994, 1013, 1014, 1056, 1165, 1166, 1511, 1513, 1514, 1552, 1609, 1610, 2012, 2063, 2604, 3110, 3220, 5000]
LAST = 4
for step, width in ((1, 900), (2, 200), (3, 25), (4, 3)):
    trial = {}
    for key, p in pools.items():
        start = p["homes"][0]
        new = [start]
        tries = 0
        while len(new) < 160 and tries < 5000:
            tries += 1
            c = copy.deepcopy(start)
            for what in ("ss", "pension", "wages"):
                for i in (0, 1):
                    r = rng.random()
                    if r < 0.35:
                        c[what][i] = max(0, round(2 * (c[what][i] + rng.uniform(-width, width))) / 2)
                    elif r < 0.55:
                        c[what][i] = rng.choice(CRITICAL)
            if p["entry"] == "first" and min(law_ssi(dict(c, take=[True, True]), one_household(c["before"]))) <= 0:
                continue
            if key.startswith("N1") and (c["wages"] != [0, 0] or c["pension"] != [0, 0] or c["ss"][0] <= 1610 or c["ss"][1] >= 1014):
                c["wages"], c["pension"] = [0, 0], [0, 0]
                if c["ss"][0] <= 1610 or c["ss"][1] >= 1014:
                    continue
            new.append(c)
        trial[key] = dict(p, homes=new)
    # one run for all homes whose entries have the same form
    forms = {}
    for key, t in trial.items():
        form = forms.setdefault(f"{t['mode']} {t['entry']}", dict(homes=[], mode=t["mode"], entry=t["entry"], at={}))
        form["at"][key] = len(form["homes"])
        form["homes"] += t["homes"]
    parts = work({k: {w: f[w] for w in ("homes", "mode", "entry")} for k, f in forms.items()}, f"climb{step}", ("main", "now"))
    got = {label: {key: parts[label][k][at:at + len(trial[key]["homes"])] for k, f in forms.items() for key, at in f["at"].items()} for label in parts}
    for key, t in trial.items():
        fact, word = t["facts"][0], t["word"]
        best = (-1.0, None)
        for n, c in enumerate(t["homes"]):
            ssi, due = law(c, fact, t["entry"])
            a, b = got["main"][key][n], got["now"][key][n]
            if word == "bothtotal":
                d = total([p + q for p, q in zip(b["ssi"], b["ky_ssp"])], [p + q for p, q in zip(ssi, due)]) - total([p + q for p, q in zip(a["ssi"], a["ky_ssp"])], [p + q for p, q in zip(ssi, due)])
            else:
                f = gap if word == "spouse" else total
                d = f(b["ky_ssp"], due) - f(a["ky_ssp"], due)
            if d > best[0]:
                best = (d, n, due, a["ky_ssp"], b["ky_ssp"], ssi, b["ssi"])
        pools[key]["homes"] = [t["homes"][best[1]]]
        if step == LAST:
            c = {k: v for k, v in t["homes"][best[1]].items() if k in ("cat", "ss", "pension", "wages", "take", "kids")}
            FINAL.append((key.rsplit(" @", 1)[0], best[0], f"{key.rsplit(' @', 1)[1]}: {best[0]:.2f} a month, {12 * best[0]:.2f} a year", c, "law", [round(v, 2) for v in best[2]], "main", [round(v, 2) for v in best[3]], "now", [round(v, 2) for v in best[4]], "ssi law", [round(v, 2) for v in best[5]], "ssi model", [round(v, 2) for v in best[6]]))

shown = {}
for group, _, *rest in sorted(FINAL, key=lambda x: (x[0], -x[1])):
    shown[group] = shown.get(group, 0) + 1
    if shown[group] == 1:
        print("MOST |", group)
    if shown[group] <= 3:
        print("    ", *rest)

# ---------------------------------------------------------------- this change's test files on main
print("\n######## this change's Kentucky test files on main", flush=True)
rel = "policyengine_us/tests/policy/baseline/gov/states/ky/dcbs/ssp"
sh("rm", "-r", f"{TREES['main']}/{rel}")
sh("cp", "-R", f"{TREES['now']}/{rel}", f"{TREES['main']}/{rel}")
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, {TREES['main']!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [os.path.join({TREES['main']!r}, {rel!r})], {{'verbose': False}}))"""
done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
names = sorted({l.strip() for l in done.stdout.splitlines() if l.strip().startswith("Test '")})
print(len(names), "different case names fail on main:")
for n in names:
    print("  ", n[:150])
print([l for l in done.stdout.splitlines() if " passed" in l or " failed" in l][-1:])
print("SUMMARY done")
