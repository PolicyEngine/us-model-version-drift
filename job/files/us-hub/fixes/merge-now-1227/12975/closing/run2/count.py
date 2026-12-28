"""1,500 made-up Maryland families, SSI in one third of them: the yearly cash aid of a state of the code against amounts worked out here from the rules.
count.py STATE works out one state; count.py compare compares MAIN, BEFORE and NOW. The rules below use nothing of the package."""
import json, random, sys
from collections import Counter

STANDARD = {2025: [0, 339, 596, 753, 902, 1046, 1149, 1292], 2026: [0, 348, 612, 773, 926, 1074, 1180, 1327]}  # information memos 25-12 and 26-13
WAGES, BUSINESS = "employment_income_before_lsr", "self_employment_income_before_lsr"


def families():
    r = random.Random(12975)
    out = []
    for n in range(1500):
        year = r.choice([2025, 2026])
        group = "none" if n % 3 else ("model" if n % 15 == 0 else "entered")   # one third with SSI; a fifth of those left to the model
        parents = []
        for _ in range(1 if r.random() < 0.6 else 2):
            p = {"age": r.randint(20, 55), "wages": 0, "business": 0, "ssdi": 0, "ssi": [0] * 12, "disabled": False}
            x = r.random()
            if x < 0.55:
                p["wages"] = r.randint(1000, 25000)
            elif x < 0.65:
                p["business"] = r.randint(1000, 25000)
            if r.random() < 0.1:
                p["ssdi"] = r.randint(50, 900)
            parents.append(p)
        children = []
        for _ in range(r.choice([1, 1, 2, 2, 3])):
            c = {"age": r.randint(0, 17), "wages": 0, "business": 0, "ssdi": 0, "survivor": 0, "ssi": [0] * 12, "disabled": False}
            if c["age"] >= 15 and r.random() < 0.4:
                c["wages"] = r.randint(500, 9000)
            if r.random() < 0.08:
                c["survivor"] = r.randint(50, 500)
            children.append(c)
        people = parents + children
        if group == "entered":
            x = r.random()
            chosen = [r.choice(parents)] if x < 0.55 else [r.choice(children)] if x < 0.85 else r.sample(people, 2)
            start = 0 if r.random() < 0.75 else r.randint(1, 11)
            for p in chosen:
                p["ssi"] = [0] * start + [r.randint(20, 900)] * (12 - start)
        if group == "model":
            p = r.choice(parents)
            p.update(disabled=True, wages=r.choice([0, r.randint(1000, 9000)]), business=0, ssdi=0)
        out.append(dict(n=n, year=year, group=group, married=len(parents) == 2 and r.random() < 0.7, enrolled=r.random() < 0.5, parents=parents, children=children))
    return out


def law(family, on_ssi):
    """on_ssi[person][month]. COMAR 07.03.03.06, .07 and .13; manual sections 302, 902, 903 and 907."""
    year, total, months = family["year"], 0, []
    for m in range(12):
        size, wages, business, other = 0, 0, 0, 0
        for i, p in enumerate(family["parents"] + family["children"]):
            if on_ssi[i][m]:
                continue   # not in the unit, and none of this person's income counts
            size += 1
            other += p["ssdi"] + p.get("survivor", 0)
            if i < len(family["parents"]):   # a child's earnings don't count
                wages += p["wages"] // 52 * 4
                business += p["business"] // 52 * 4
        standard = STANDARD[year][size]
        test = wages * (60 if family["enrolled"] else 80) + business * 50 + other * 100   # in cents
        counted = (wages * 60 + business * 50 + other * 100) // 100
        grant = standard - counted if size and test <= standard * 100 else 0
        months.append(grant if grant >= 10 else 0)
    return sum(months)


def situation(chosen, year, entered):
    s = {k: {} for k in ("people", "families", "marital_units", "tax_units", "spm_units", "households")}
    for f in chosen:
        n, names = f["n"], []
        for i, p in enumerate(f["parents"] + f["children"]):
            name = f"h{n}p{i}"
            names.append(name)
            entry = {"age": {year: p["age"]}}
            for key, value in ((WAGES, p["wages"]), (BUSINESS, p["business"]), ("social_security_disability", p["ssdi"] * 12), ("social_security_survivors", p.get("survivor", 0) * 12)):
                if value:
                    entry[key] = {year: value}
            if p["disabled"]:
                entry["meets_ssi_disability_criteria"] = {year: True}
            if entered and any(p["ssi"]):   # only for the person who gets it
                entry["ssi"] = {f"{year}-{m + 1:02d}": p["ssi"][m] for m in range(12)}
            s["people"][name] = entry
        k = len(f["parents"])
        if k == 2 and not f["married"]:
            s["tax_units"].update({f"h{n}a": {"members": [names[0], *names[2:]]}, f"h{n}b": {"members": [names[1]]}})
        else:
            s["tax_units"][f"h{n}a"] = {"members": names}
        pairs = [names[:2], *[[x] for x in names[2:]]] if f["married"] else [[x] for x in names]
        s["marital_units"].update({f"h{n}m{i}": {"members": x} for i, x in enumerate(pairs)})
        s["families"][f"h{n}f"] = {"members": names}
        s["spm_units"][f"h{n}s"] = {"members": names, "is_tanf_enrolled": {year: f["enrolled"]}}
        s["households"][f"h{n}h"] = {"members": names, "state_code": {year: "MD"}}
    return s


# Named homes for 2026: people, enrolled, by law, and whether the grown child files separately.
SSI = {"ssi": 3600}
FROM_JULY = {"ssi": {f"2026-{m:02d}": 300 if m > 6 else 0 for m in range(1, 13)}}
P, C = {"age": 35}, {"age": 5}
W = {WAGES: 5200}
HOMES = [
    ("parent on SSI, wages 5,200, one child", [{**P, **SSI, **W}, C], True, 348 * 12),
    ("parent on SSI from July, wages 5,200, one child", [{**P, **FROM_JULY, **W}, C], True, 372 * 6 + 348 * 6),
    ("applicant parent on SSI, wages 3,900, one child", [{**P, **SSI, WAGES: 3900}, C], False, 348 * 12),
    ("parent on SSI, disability benefits of 500 a month, one child", [{**P, **SSI, "social_security_disability": 6000}, C], True, 348 * 12),
    ("parent on SSI without wages, one child", [{**P, **SSI}, C], True, 348 * 12),
    ("two parents, one on SSI, the other wages 5,200, one child", [{**P, **SSI}, {**P, **W}, C], True, (612 - 240) * 12),
    ("parent without income, only child on SSI", [P, {**C, **SSI}], True, 348 * 12),
    ("parent with wages 5,200, only child on SSI", [{**P, **W}, {**C, **SSI}], True, (348 - 240) * 12),
    ("everybody on SSI", [{**P, **SSI}, {**C, **SSI}], True, 0),
    ("person alone on SSI", [{**P, **SSI}], True, 0),
    ("no SSI, wages 5,200, one child", [{**P, **W}, C], True, (612 - 240) * 12),
    ("parent who meets the SSI disability test, no income, SSI not entered, one child", [{**P, "meets_ssi_disability_criteria": True}, C], True, 348 * 12),
    ("parent with 120 hours and wages 12,000, two children, one on SSI, care 6,000", [{**P, WAGES: 12000, "monthly_hours_worked": 120, "pre_subsidy_childcare_expenses": 6000}, {**C, **SSI}, {"age": 4}], True, (612 - (552 - 200)) * 12),
    ("applicant, wages 9,000, one child", [{**P, WAGES: 9000}, C], False, (612 - 415) * 12),
    ("applicant, wages 5,200, one child", [{**P, **W}, C], False, (612 - 240) * 12),
    ("applicant, business income 6,240 without costs, one child", [{**P, BUSINESS: 6240}, C], False, (612 - 240) * 12),
    ("parent without income, child of 16 earns 7,800", [P, {"age": 16, WAGES: 7800}], True, 612 * 12),
    ("wages 5,200, business loss 2,600, one child", [{**P, **W, BUSINESS: -2600}, C], True, (612 - 240) * 12),
    ("parent, child of 5, grown child of 22 who files alone and earns 3,220", [P, C, {"age": 22, WAGES: 3220}], True, 612 * 12),
]


def named(people, enrolled, year="2026"):
    names = [f"p{i}" for i in range(len(people))]
    grown = [x for x, p in zip(names, people) if p["age"] == 22]
    couple = [x for x, p in zip(names, people) if p["age"] == 35]
    rest = [x for x in names if x not in grown]
    when = lambda v: v if isinstance(v, dict) else {year: v}
    marital = [couple] + [[x] for x in names if x not in couple]
    return {
        "people": {x: {k: when(v) for k, v in p.items()} for x, p in zip(names, people)},
        "families": {"f": {"members": names}},
        "marital_units": {f"m{i}": {"members": x} for i, x in enumerate(marital)},
        "tax_units": {"t": {"members": rest}, **{f"t{x}": {"members": [x]} for x in grown}},
        "spm_units": {"s": {"members": names, "is_tanf_enrolled": {year: enrolled}}},
        "households": {"h": {"members": names, "state_code": {year: "MD"}}},
    }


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
    import numpy as np
    from policyengine_us import CountryTaxBenefitSystem, Simulation

    system = CountryTaxBenefitSystem()
    all_families, amounts, status = families(), {}, {}
    for year in (2025, 2026):
        for entered in (True, False):
            chosen = [f for f in all_families if f["year"] == year and (f["group"] == "entered") == entered]
            s = Simulation(situation=situation(chosen, year, entered))
            grants = sum(s.calculate("md_tca", f"{year}-{m:02d}") for m in range(1, 13))
            ssi = np.array([s.calculate("ssi", f"{year}-{m:02d}") for m in range(1, 13)]) > 0
            at = 0
            for i, f in enumerate(chosen):
                k = len(f["parents"]) + len(f["children"])
                amounts[f["n"]], status[f["n"]] = float(grants[i]), [[bool(x) for x in ssi[:, at + j]] for j in range(k)]
                at += k
            print(state, year, "SSI entered" if entered else "SSI not entered", len(chosen), "families, average grant", round(float(np.mean(grants)), 2), flush=True)
    rows = []
    for label, people, enrolled, by_law in HOMES:
        row = {"label": label, "law": by_law}
        for how in ("as entered", "blanks filled"):
            home = named(people, enrolled)
            if how == "blanks filled":
                row["filled"] = fill(system, home, "2026")
            s = Simulation(situation=home)
            row[how] = round(sum(float(s.calculate("md_tca", f"2026-{m:02d}")[0]) for m in range(1, 13)), 2)
            if how == "as entered":
                row["SNAP"] = round(sum(float(s.calculate("snap", f"2026-{m:02d}")[0]) for m in range(1, 13)), 2)
                row["heating aid"] = round(float(s.calculate("md_meap", 2026)[0]), 2)
        rows.append(row)
    s = Simulation(situation=json.loads(json.dumps(named([{**P, **SSI, **W}, C], True, "2022")).replace("2026", "2022")))
    old = {m: float(s.calculate("md_tca", m)[0]) for m in ("2022-10", "2022-11")}
    json.dump(dict(amounts=amounts, status=status, homes=rows, old=old), open(f"/tmp/count-{state}.json", "w"))


def compare():
    states = {s: json.load(open(f"/tmp/count-{s}.json")) for s in ("MAIN", "BEFORE", "NOW")}
    assert states["MAIN"]["status"] == states["NOW"]["status"] == states["BEFORE"]["status"], "SSI itself moved"
    rows = []
    for f in families():
        n = str(f["n"])
        on_ssi = states["NOW"]["status"][n]
        any_ssi = any(any(p) for p in on_ssi)
        planned = [[bool(x) for x in p["ssi"]] for p in f["parents"] + f["children"]]
        assert f["group"] != "entered" or planned == on_ssi, ("entered SSI", n)
        rows.append((f, any_ssi, law(f, on_ssi), *(states[s]["amounts"][n] for s in ("MAIN", "BEFORE", "NOW"))))
    print("families with SSI:", sum(r[1] for r in rows), "of", len(rows), "| meant to have it but without:", sum(r[0]["group"] != "none" and not r[1] for r in rows), "| not meant to have it but with:", sum(r[0]["group"] == "none" and r[1] for r in rows))
    right = lambda x, y: abs(x - y) < 0.5
    paid = [r for r in rows if r[2] > 0]
    print("families with a grant by law:", len(paid), "| of them right on main", sum(right(r[3], r[2]) for r in paid), "without the repair", sum(right(r[4], r[2]) for r in paid), "now", sum(right(r[5], r[2]) for r in paid))
    print("SSI worked out by the model:", sum(r[1] for r in rows if r[0]["group"] == "model"), "| SSI entered:", sum(r[1] for r in rows if r[0]["group"] == "entered"))
    move = [r[5] - r[3] for r in rows]
    print("main -> now: up", sum(x > 0.5 for x in move), "by at most", round(max(move)), "| down", sum(x < -0.5 for x in move), "by at most", round(-min(move)))
    ssi_move = [r[5] - r[3] for r in rows if r[1]]
    print("main -> now, families with SSI: up", sum(x > 0.5 for x in ssi_move), "| down", sum(x < -0.5 for x in ssi_move))
    for old_label, old in (("main", 3), ("the change without the repair", 4)):
        for label, group in (("all", rows), ("with SSI", [r for r in rows if r[1]]), ("without SSI", [r for r in rows if not r[1]])):
            c, d = Counter(), Counter()
            for r in group:
                a, b = right(r[old], r[2]), right(r[5], r[2])
                c["right on both" if a and b else "only now" if b else "only before" if a else "on neither"] += 1
                gap = abs(r[5] - r[2]) - abs(r[old] - r[2])
                d["same amount" if right(r[5], r[old]) else "nearer" if gap < 0 else "further"] += 1
            print(f"COUNT {old_label} -> now, {label} ({len(group)}):", dict(c), "|", dict(d), "| distance from the law", round(sum(abs(r[old] - r[2]) for r in group)), "->", round(sum(abs(r[5] - r[2]) for r in group)), flush=True)
    wrong = sorted((r for r in rows if not right(r[5], r[2])), key=lambda r: -abs(r[5] - r[2]))
    print("not right now:", len(wrong))
    for f, any_ssi, by_law, main, before, now in wrong[:60]:
        print("WRONG", json.dumps(dict(year=f["year"], enrolled=f["enrolled"], married=f["married"], parents=f["parents"], children=f["children"])), "law", by_law, "main", round(main, 2), "without the repair", round(before, 2), "now", round(now, 2))
    for a, b, c in zip(*(states[s]["homes"] for s in ("MAIN", "BEFORE", "NOW"))):
        print("HOME", a["label"], "| law", a["law"], "| main", a["as entered"], "| without the repair", b["as entered"], "| now", c["as entered"], "| blanks filled: main", a["blanks filled"], "now", c["blanks filled"], f"({c['filled']} entries) | SNAP", a["SNAP"], b["SNAP"], c["SNAP"], "| heating aid", a["heating aid"], b["heating aid"], c["heating aid"])
    print("October and November 2022, parent on SSI with wages 5,200:", {s: states[s]["old"] for s in states})


compare() if sys.argv[1] == "compare" else work(sys.argv[1])
