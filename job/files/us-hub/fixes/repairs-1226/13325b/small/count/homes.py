"""Made-up homes near the Basic Health limits of 2026, and the lawful answer in whole cents, worked out without the model.

26 CFR 1.36B-1(d) and (e)(1): the family is the people on the return, and its income is the sum of the modified AGIs of the
taxpayer and of the family's members who must file. 42 CFR 600.305(a)(2): above 133 and up to 200 percent of the line."""
import random

GUIDE = {"now": (15960, 5680), "minnesota": (15650, 5500)}  # HHS guidelines of 2026 and 2025, 48 states and DC


def line(n, which="now"):
    first, more = GUIDE[which]
    return first + more * (n - 1)


def limits(state, n):
    """In cents: above the first, up to the second."""
    if state == "MN":  # Minn. Stat. 256L.04, subd. 7b: the line of the year before
        return line(n, "minnesota") * 133, line(n, "minnesota") * 200
    return line(n) * 133, line(n) * (250 if state == "NY" else 200)


def money(c):
    return round(c / 100, 2)


KINDS_LOSS = ["student on the return, capital", "student on the return, business loss", "student with an own return, capital", "student with an own return, business loss", "student on the return, capital, a child expected"]
KINDS_REST = ["same people, wages and interest", "same people, the filers' own gains and losses", "separate returns, no child", "separate returns, with children", "couple, a child expected",
              "single woman, a child expected", "worker who claims a parent", "unmarried parents", "low wage, a parent, no return", "immigrants without Medicaid status", "father who claims a working teen of the mother's tax unit", "the same, his wife expects a child, and the mother has a low income"]


def make(number, kind, state, coverage, rng):
    people, units, couples = {}, {}, []
    fams = []  # (names, members of the tax family, income in cents)

    def person(name, age, **more):
        people[name] = dict(age=age, is_tax_unit_head=False, is_tax_unit_spouse=False, is_tax_unit_dependent=False, takes_up_medicaid_if_eligible=True, takes_up_chip_if_eligible=True,
                            medicaid_claiming_tax_unit_id=0, claimed_as_dependent_on_another_return=False, employment_income=0, **more)
        if coverage == "none":
            people[name].update(is_medicaid_eligible=False, is_chip_eligible=False, is_aca_eshi_eligible=False, is_medicare_eligible=False)

    def unit(name, members, **more):
        units[name] = dict(members=members, tax_unit_id=number * 3 + len(units) + 1, medicaid_applicant_expects_to_file=kind != "low wage, a parent, no return", **more)
        for m, role in zip(members, ["head"] + ["spouse" if m == "spouse" and not more.get("cohabitating_spouses") else "dependent" for m in members[1:]]):
            people[m][f"is_tax_unit_{role}"] = True

    def delta():
        u = rng.random()
        return 0 if u < .12 else rng.choice([-3, -2, -1, 1, 2, 3]) if u < .4 else rng.randint(-15, 15) if u < .5 else rng.randint(-150000, 150000)

    def target(n):
        low, high = limits(state, n)
        if state == "MN" and rng.random() < .5:  # where the model puts them
            low, high = line(n) * 133, line(n) * 200
        return max((low if rng.random() < .5 else high) + delta(), 100000)

    def pay(names, total):
        """Splits a filer's income over wages and interest, in cents."""
        parts = {}
        if total > 400000 and rng.random() < .6:
            interest = rng.randint(1, 150000); parts["taxable_interest_income"] = interest
            if rng.random() < .3:
                exempt = rng.randint(1, 60000); parts["tax_exempt_interest_income"] = exempt; interest += exempt
            total -= interest
        for name, c in parts.items():
            people[names[0]][name] = money(c)
        first = rng.randint(total // 4, total) if len(names) > 1 and rng.random() < .5 else total
        people[names[0]]["employment_income"] = money(first)
        if total - first:
            people[names[1]]["employment_income"] = money(total - first)

    def kids(k):
        names = [f"child{i + 1}" for i in range(k)]
        for i, name in enumerate(names):
            person(name, rng.randint(4, 17))
            if i == 0 and rng.random() < .6:  # without coverage, so that the parents can't have Medicaid for adults
                people[name].update(takes_up_medicaid_if_eligible=False, takes_up_chip_if_eligible=False)
        return names

    def capital(own, more=0):
        """Draws gains and losses. Returns what counts under 26 USC 1211(b), and the gross gains."""
        short = long = paid = 0
        way = rng.choice(["small loss", "small loss", "loss", "loss", "loss and gain", "gain", "distributions"])
        if way == "small loss": short = -rng.randint(1, 30)
        elif way == "loss": short, long = -rng.randint(100, 450000), -rng.choice([0, rng.randint(1, 100000)])
        elif way == "loss and gain": short, long = -rng.randint(1, 500000), rng.randint(1, 500000)
        elif way == "gain": long = rng.randint(1, 600000)
        else: paid, short = rng.randint(1, 500000), -rng.choice([0, rng.randint(1, 30), rng.randint(1, 450000)])
        for name, c in (("short_term_capital_gains", short), ("long_term_capital_gains", long), ("non_sch_d_capital_gains", paid)):
            if c: own[name] = money(c)
        return max(short + long + paid, -300000), max(short, 0) + max(long, 0) + paid

    def student(own_return, business):
        person("student", rng.randint(19, 23), is_full_time_student=True)
        s = people["student"]
        must = rng.random() < .88
        wages = interest = lost = 0
        # Far from the filing thresholds of 26 USC 6012: $1,350 of other income, $16,100 of wages.
        if must:
            if rng.random() < (.65 if business else .25): wages = rng.randint(1700000, 2600000)
            if not wages or rng.random() < .3: interest = rng.randint(150000, 600000)
        else:
            # A business loss lowers earned income, and with it the dependent's standard deduction, down to $1,350.
            wages, interest = rng.randint(0, 110000 if business else 300000), rng.randint(0, 20000)
        if business:
            lost = rng.choice([rng.randint(1, 30), rng.randint(100, 3000000), rng.randint(100, 3000000)])
            s[rng.choice(["self_employment_income", "partnership_s_corp_income", "farm_operations_income", "rental_income"])] = money(-lost)
            net = 0
        elif must:
            net, _ = capital(s)
        else:
            net = -rng.choice([rng.randint(1, 30), rng.randint(100, 450000)]); s["short_term_capital_gains"] = money(net); net = max(net, -300000)
        if wages: s["employment_income"] = money(wages)
        if interest: s["taxable_interest_income"] = money(interest)
        if own_return: s.update(claimed_as_dependent_on_another_return=True)
        return (wages + interest + net - lost) if must else 0

    status = {}
    if kind in KINDS_LOSS:
        own_return, business = "own return" in kind, "business" in kind
        two = rng.random() < .6
        filers = ["head", "spouse"] if two else ["head"]
        expected = "expected" in kind; two = two or expected; filers = ["head", "spouse"] if two else ["head"]
        person("head", rng.randint(38, 60)); two and person("spouse", rng.randint(38, 44 if expected else 60))
        if expected: people["spouse"]["is_pregnant"] = True
        children = kids(rng.choice([0, 0, 1, 2, 3]))
        brought = student(own_return, business)
        n = len(filers) + len(children) + 1
        total = target(n + (expected and rng.random() < .3 and state != "MN"))
        mine = total - brought
        if mine < 500000: mine = 500000; total = max(mine + brought, 0)
        if rng.random() < .25:
            net, _ = capital(people["head"]); rest = mine - net
            if rest < 300000: rest = 300000; total = max(rest + net + brought, 0)
            mine = rest
        pay(filers, mine)
        unit("return", filers + children + ([] if own_return else ["student"]))
        if own_return:
            unit("own", ["student"]); people["student"]["medicaid_claiming_tax_unit_id"] = units["return"]["tax_unit_id"]
        fams.append((list(people), n, total))
    elif kind in ("same people, wages and interest", "same people, the filers' own gains and losses", "immigrants without Medicaid status"):
        filers = ["head", "spouse"] if rng.random() < .6 else ["head"]
        for f in filers: person(f, rng.randint(24, 62))
        if kind.startswith("immigrants"):
            for f in filers: people[f]["immigration_status"] = "TPS"
            children = []
        else: children = kids(rng.choice([0, 1, 2, 3, 4]))
        n = len(filers) + len(children); total = target(n); mine = total
        if "gains" in kind:
            net, _ = capital(people["head"]); mine = total - net
            if mine < 300000: mine = 300000; total = max(mine + net, 0)
        pay(filers, mine); unit("return", filers + children); fams.append((list(people), n, total))
    elif kind.startswith("separate returns"):
        person("head", rng.randint(24, 62)); children = kids(rng.choice([1, 2])) if "with" in kind else []
        person("spouse", rng.randint(24, 62)); couples.append(["head", "spouse"])
        if state == "MN":  # Minn. Stat. 256L.01, subd. 3a(d): spouses who live together are one family
            n = 2 + len(children); total = target(n); first = rng.randint(total // 4, 3 * total // 4)
            pay(["head"], first); pay(["spouse"], total - first); fams.append((list(people), n, total))
        else:
            a, b = target(1 + len(children)), target(1)
            pay(["head"], a); pay(["spouse"], b); fams += [(["head"] + children, 1 + len(children), a), (["spouse"], 1, b)]
        unit("return", ["head"] + children, filing_status="SEPARATE", cohabitating_spouses=True); unit("own", ["spouse"], filing_status="SEPARATE", cohabitating_spouses=True)
    elif kind in ("couple, a child expected", "single woman, a child expected"):
        filers = ["head", "spouse"] if kind.startswith("couple") else ["head"]
        for f in filers: person(f, rng.randint(24, 42))
        people[filers[-1]]["is_pregnant"] = True
        children = kids(rng.choice([0, 1, 2])); n = len(filers) + len(children)
        # Near the limits of the family, or of Medicaid's family with the expected child.
        total = target(n + (rng.random() < .3 and state != "MN"))
        pay(filers, total); unit("return", filers + children); fams.append((list(people), n, total))
    elif kind in ("worker who claims a parent", "low wage, a parent, no return"):
        person("head", rng.randint(30, 45)); person("mother", rng.randint(60, 64))
        if kind.startswith("low"):
            wage, benefits = target(1), target(1)
            wage = wage if wage < 2350000 else rng.randint(2050000, 2350000)
            fams += [(["head"], 1, wage), (["mother"], 1, benefits)]
        else:
            wage, benefits = target(2), rng.randint(1200000, 3300000); fams.append((["head", "mother"], 2, wage))
        people["head"]["employment_income"] = money(wage); people["mother"]["social_security_retirement"] = money(benefits)
        unit("return", ["head", "mother"])
    elif kind.startswith("father who claims"):
        # The mother's income is far above every limit, so only the father's answer can differ.
        person("mother", rng.randint(38, 55)); person("teen", 17); person("head", rng.randint(38, 55))
        teen = rng.randint(1700000, 2200000); total = target(2); mine = total - teen
        people["mother"]["employment_income"] = money(rng.randint(12000000, 13000000)); people["teen"]["employment_income"] = money(teen); people["head"]["employment_income"] = money(mine)
        unit("own", ["mother", "teen"]); unit("return", ["head"])
        people["teen"].update(medicaid_claiming_tax_unit_id=units["return"]["tax_unit_id"], claimed_as_dependent_on_another_return=True)
        fams += [(["mother"], 1, 13000000), (["head", "teen"], 2, total)]
    elif kind.startswith("the same, his wife"):
        # The mother's income is below every range, so only the father's family can have Basic Health.
        person("mother", rng.randint(38, 55)); person("teen", 17); person("head", rng.randint(38, 55)); person("spouse", rng.randint(30, 42)); people["spouse"]["is_pregnant"] = True
        teen = rng.randint(1700000, 2200000); total = target(3 + (rng.random() < .3 and state != "MN")); mine = total - teen
        people["mother"]["employment_income"] = money(rng.choice([rng.randint(1, 50), rng.randint(100, 1500000)])); people["teen"]["employment_income"] = money(teen); pay(["head", "spouse"], mine)
        unit("own", ["mother", "teen"]); unit("return", ["head", "spouse"])
        people["teen"].update(medicaid_claiming_tax_unit_id=units["return"]["tax_unit_id"], claimed_as_dependent_on_another_return=True)
        fams += [(["mother"], 1, 1000000), (["head", "spouse", "teen"], 3, total)]
    else:  # unmarried parents, each with a return
        person("head", rng.randint(24, 50)); children = kids(rng.choice([1, 2, 3])); person("other", rng.randint(24, 50))
        a, b = target(1 + len(children)), target(1)
        pay(["head"], a); pay(["other"], b); unit("return", ["head"] + children); unit("own", ["other"])
        fams += [(["head"] + children, 1 + len(children), a), (["other"], 1, b)]
    if "spouse" in people and not couples: couples.append(["head", "spouse"])
    return dict(number=number, kind=kind, state=state, coverage=coverage, people=people, units=units, couples=couples, fams=fams, separate=kind.startswith("separate"))


SPECIAL = ["self-employed, income within two cents of a limit", "an entry of $131,072 or more, income within two cents of a limit", "joint return, one spouse can be claimed elsewhere"]


def special(rng, k, start):
    """Kinds that the entries or the statute don't settle to the cent, and joint returns of a spouse whom somebody else can claim."""
    out = []
    for kind in SPECIAL:
        for i in range(k):
            state = ("OR", "NY", "DC")[i % 3]
            home = make(start + len(out), "same people, wages and interest", state, "none", rng); p = home["people"]
            for e in p.values():
                for gone in ("taxable_interest_income", "tax_exempt_interest_income"): e.pop(gone, None)
                e["employment_income"] = 0
            if kind.startswith("joint"):
                while "spouse" not in p or len(p) > 2:
                    home = make(start + len(out), "same people, wages and interest", state, "none", rng); p = home["people"]
                low, high = limits(state, 1); total = max(rng.choice([low, high]) + rng.choice([0, -1, 1, rng.randint(-150000, 150000)]), 100000)
                for e in p.values():
                    for gone in ("taxable_interest_income", "tax_exempt_interest_income"): e.pop(gone, None)
                    e["employment_income"] = 0; e["claimable_as_dependent_on_another_return"] = False
                p["head"]["employment_income"] = money(total); p["spouse"]["claimable_as_dependent_on_another_return"] = True
                home["fams"] = [(["head"], 1, total)]
            else:
                n = len(p); low, high = limits(state, n); total = rng.choice([low, high]) + rng.randint(-2, 2)
                if kind.startswith("self"):
                    wages = rng.choice([0, rng.randint(100000, total // 2)])
                    # Profit so that wages + profit - half of the tax is as near to the total as a whole cent of profit allows.
                    profit = round((total - wages) / (1 - .9235 * .153 / 2)); exact = wages + profit - profit * 9235 * 153 / 20000000
                    p["head"]["employment_income"] = money(wages); p["head"]["self_employment_income"] = money(profit)
                    half = profit * 9235 * 153 / 20000000; cents = wages + profit - int(half + .5)
                    home["fams"] = [(list(p), n, cents)]; home["unrounded"] = [(list(p), n, exact)]
                else:
                    net = -rng.randint(1, 300000) if rng.random() < .8 else rng.randint(1, 300000); gain = rng.randint(13107200, 60000000)
                    p["head"].update(long_term_capital_gains=money(gain), short_term_capital_gains=money(net - gain), employment_income=money(total - net))
                    home["fams"] = [(list(p), n, total)]
            home["kind"] = kind; out.append(home)
    return out


def draw(seed, per_cell):
    rng = random.Random(seed); homes = []
    # Minnesota: a claimed mother at or a cent beside 133% of this year's line for one person, in a family between the state's limits or outside.
    for _ in range(per_cell[2] if len(per_cell) > 2 else 0):
        home = make(len(homes), "worker who claims a parent", "MN", "none", rng); p = home["people"]
        p["mother"]["social_security_retirement"] = money(line(1) * 133 + rng.choice([0, 0, 0, 0, -1, 1])); p["mother"]["age"] = rng.randint(55, 64); p["head"]["age"] = rng.randint(24, 64)
        low, high = limits("MN", 2); wage = rng.randint(low + 1, high) if rng.random() < .7 else rng.randint(high + 1, high + 1000000)
        p["head"]["employment_income"] = money(wage); home["fams"] = [(["head", "mother"], 2, wage)]; home["kind"] = "Minnesota, a claimed mother at 133% for one person"; homes.append(home)
    if len(per_cell) > 3: homes += special(rng, per_cell[3], len(homes))
    for state in ("OR", "NY", "DC", "MN"):
        for coverage in ("model", "none"):
            for kind, k in [(k, per_cell[0]) for k in KINDS_LOSS] + [(k, per_cell[1]) for k in KINDS_REST]:
                for _ in range(k): homes.append(make(len(homes), kind, state, coverage, rng))
    return homes


def lawful(home, flags, fams="fams"):
    """The people who have Basic Health by law, given the model's answers on other coverage and status."""
    out = {}
    for names, n, total in home[fams]:
        low, high = limits(home["state"], n)
        for name in names:
            f = flags[name]
            fits = low < total <= high or (total <= low and not f["medicaid_status"])
            out[name] = bool(19 <= home["people"][name]["age"] < 65 and f["status"] and not f["other"] and fits)
    return out
