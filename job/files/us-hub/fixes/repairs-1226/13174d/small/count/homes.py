"""Made-up households for the count. Ordinary amounts only."""
import random


def add(sit, name, people, tax=None, spm=None, home=None, married=False):
    ids = [f"{name}{k}" for k in range(len(people))]
    for i, p in zip(ids, people):
        sit["people"][i] = p
    sit["tax_units"][name] = {"members": ids, **(tax or {})}
    sit["spm_units"][name] = {"members": ids, **(spm or {})}
    sit["families"][name] = {"members": ids}
    sit["households"][name] = {"members": ids, **(home or {})}
    if married:
        sit["marital_units"][name] = {"members": ids[:2]}
        rest = ids[2:]
    else:
        rest = ids
    for i in rest:
        sit["marital_units"][i + "m"] = {"members": [i]}


def new():
    return {k: {} for k in ("people", "tax_units", "spm_units", "families", "households", "marital_units")}


def student(y, wages, grant=None):
    p = {
        "age": {y - 2: 33, y: 35},
        "is_tax_unit_head": {y - 2: True, y: True},
        "employment_income": {y - 2: wages, y: wages},
        "is_full_time_college_student": {y - 2: True, y - 1: True, y: True},
        "cost_of_attending_college": {y - 2: 20000, y - 1: 20000, y: 20000},
    }
    if grant is not None:
        p["pell_grant"] = {y - 1: grant}
    return p


def child(y, age):
    return {"age": {y - 2: age - 2, y: age}, "is_tax_unit_dependent": {y - 2: True, y: True}}


def spouse(y, wages):
    return {
        "age": {y - 2: 33, y: 35},
        "is_tax_unit_spouse": {y - 2: True, y: True},
        "employment_income": {y - 2: wages, y: wages},
    }


def parents(grant):
    """81 parents of one child, wages from 102,000 to 106,000, costs of 600."""
    sit, facts = new(), []
    for k in range(81):
        w = 102000 + 50 * k
        add(
            sit,
            f"f{k}x",
            [student(2024, w, grant), child(2024, 10)],
            {"pell_grant_uses_second_preceding_tax_year": {2024: True}},
            {"broadband_cost": {2024: 600}},
            {"state_code": {2022: "TX", 2024: "TX"}},
        )
        facts.append(dict(wages=w, tribal=False, cost=600, grant=grant))
    return sit, facts


def families(n, earlier, seed=12271):
    """Single students, parents and couples in Texas, half of them with a grant for 2023-24."""
    r = random.Random(seed)
    sit, facts = new(), []
    for k in range(n):
        kind = r.choice(["single", "parent", "parent", "couple", "couple and child"])
        w = r.choice([0, r.randrange(1000, 30000), r.randrange(15000, 60000), r.randrange(30000, 130000)])
        w2 = r.choice([0, r.randrange(1000, 60000)]) if "couple" in kind else 0
        grant = r.choice([0, 0, r.randrange(740, 7395, 5), 7395])
        cost = r.choice([60, 120, 150, 180, 240, 300, 360, 480, 600, 720, 900, 1200, r.randrange(1000, 150000) / 100, r.randrange(1000, 150000) / 100])
        tribal = r.random() < 0.3
        people = [student(2024, w, grant)]
        if "couple" in kind:
            people.append(spouse(2024, w2))
        if "child" in kind or kind == "parent":
            people += [child(2024, r.randrange(4, 16)) for _ in range(r.choice([1, 1, 2, 3]))]
        tax = {"pell_grant_uses_second_preceding_tax_year": {2024: True}} if earlier else {}
        add(
            sit,
            f"f{k}x",
            people,
            tax,
            {"broadband_cost": {2022: cost, 2023: cost, 2024: cost}},
            {"state_code": {2022: "TX", 2023: "TX", 2024: "TX"}, "is_on_tribal_land": {y: tribal for y in (2022, 2023, 2024)}},
            "couple" in kind,
        )
        facts.append(dict(kind=kind, wages=w, wages2=w2, tribal=tribal, cost=cost, grant=grant, size=len(people)))
    return sit, facts


EXEMPTION = {2022: 75900, 2023: 81300, 2024: 85700}


def minimum(y, n, kind, seed):
    """Students with an entered minimum tax income from the exemption to twice the exemption."""
    r = random.Random(seed + y)
    sit, facts = new(), []
    e = EXEMPTION[y - 2]
    for k in range(n):
        w = r.randrange(28000, 60000) if kind == "single" else r.randrange(30000, 110000)
        # A third of them near the point where the minimum tax begins.
        a = r.randrange(e, 2 * e + 1)
        if k % 3 == 0:
            x = max(0, w - {2022: 12950, 2023: 13850, 2024: 14600}[y - 2]) if kind == "single" else max(0, w - {2022: 19400, 2023: 20800, 2024: 21900}[y - 2])
            a = min(2 * e, max(e, e + int(0.115 * x / 0.26) + r.randrange(-400, 401)))
        people = [student(y, w)] + ([child(y, 10)] if kind == "parent" else [])
        add(
            sit,
            f"f{k}x",
            people,
            {"pell_grant_uses_second_preceding_tax_year": {y: True}, "amt_income": {y - 2: a}},
            None,
            {"state_code": {y - 2: "TX", y: "TX"}},
        )
        facts.append(dict(wages=w, amt_income=a, kind=kind, year=y))
    return sit, facts


def filers(y, n, seed=12272):
    """Filers with every line that the minimum tax reads, to see that it doesn't move for anybody."""
    r = random.Random(seed + y)
    sit, facts = new(), []
    some = lambda p, lo, hi: r.randrange(lo, hi) if r.random() < p else 0
    for k in range(n):
        m = r.random() < 0.5
        w = some(0.8, 10000, 900000)
        head = {
            "age": {y: r.randrange(25, 80)},
            "is_tax_unit_head": {y: True},
            "employment_income": {y: w},
            "long_term_capital_gains": {y: some(0.4, 1000, 600000)},
            "qualified_dividend_income": {y: some(0.3, 100, 50000)},
            "taxable_interest_income": {y: some(0.3, 100, 20000)},
        }
        people = [head]
        if m:
            people.append({"age": {y: r.randrange(25, 80)}, "is_tax_unit_spouse": {y: True}, "employment_income": {y: some(0.5, 10000, 200000)}})
        tax = {
            "foreign_tax_credit_potential": {y: some(0.3, 10, 9000)},
            "form_4972_lumpsum_distributions": {y: some(0.1, 100, 9000)},
            "foreign_earned_income_exclusion": {y: min(w, some(0.2, 5000, 110000))},
        }
        if r.random() < 0.4:
            tax["amt_income"] = {y: r.randrange(50000, 1500000)}
        add(sit, f"f{k}x", people, tax, None, {"state_code": {y: r.choice(["TX", "CA", "NY"])}}, m)
        facts.append({})
    return sit, facts
