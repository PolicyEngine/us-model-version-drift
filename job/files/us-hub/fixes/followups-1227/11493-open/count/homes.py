"""Made-up homes in Virginia. First who lives there and what is true of them, then what the entries say of that. Amounts are cents a year."""
import random
COUNTIES = {"III": ["ARLINGTON_COUNTY_VA", "FAIRFAX_COUNTY_VA", "HAMPTON_CITY_VA"], "II": ["PITTSYLVANIA_COUNTY_VA", "RICHMOND_CITY_VA", "HENRICO_COUNTY_VA"]}
# kind: (homes, the teenager's school in truth, whether the entries say it)
KINDS = {"no teenager": (800, None, False), "teenager in K-12, not entered": (150, "k12", False), "teenager in K-12, entered": (100, "k12", True), "college full-time": (100, "full", True),
         "college part-time": (250, "part", True), "college under half-time": (75, "less", True), "left school, entered": (100, "left", True), "left school, not entered": (50, "left", False)}
def homes():
    r = random.Random(20261228); out = []
    cents = lambda low, high: r.randint(low, high) * 1200 if r.random() < 0.4 else r.randint(low * 1200, high * 1200)
    for kind, (count, school, told) in KINDS.items():
        for _ in range(count):
            couple = r.random() < 0.4; top = 2200 if school is None else 1100; people = []
            blank = lambda age: dict(age=age, wages=0, business=0, support=0, alimony=0, other=0, source="", school="")
            for _ in range(2 if couple else 1):
                p = blank(r.randint(33, 58))
                if r.random() < 0.7: p["wages"] = cents(50, top)
                if r.random() < 0.12: p["business"] = cents(20, 500)
                if r.random() < 0.1: p["other"], p["source"] = cents(20, 400), "rental_income"
                people.append(p)
            if not couple and r.random() < 0.25: people[0]["support"] = cents(20, 400)
            if not couple and r.random() < 0.1: people[0]["alimony"] = cents(20, 300)
            for _ in range(r.randint(1, 5) if school is None else r.randint(0, 3)):
                p = blank(r.randint(0, 14)); p["school"] = "k12" if p["age"] >= 5 else ""
                if r.random() < 0.04: p["other"], p["source"] = cents(50, 400), "survivor_benefits"
                people.append(p)
            if school:
                p = blank(r.randint(16, 17)); p["school"] = school
                if r.random() < 0.85: p["wages"] = cents(50, 1300)
                if r.random() < 0.15: p["business"] = cents(20, 400) * (-1 if school in ("k12", "full", "part") and r.random() < 0.4 else 1)
                people.append(p)
            young = sum(p["age"] < 13 for p in people); works = all(p["wages"] + p["business"] > 0 for p in people if p["age"] > 18)
            care = r.randint(0, 150 * 1200 * young) if young and works and r.random() < 0.5 else 0
            group = r.choice(("II", "III"))
            out.append(dict(no=len(out), kind=kind, told=told, group=group, county=r.choice(COUNTIES[group]), people=people, care=care))
    return out
def entries(home, year):
    """The entries of one home: per person, for the SPM unit and for the household."""
    y = str(year); dollars = lambda c: {y: round(c / 100, 2)}; persons = []
    for p in home["people"]:
        e = {"age": {y: p["age"]}}
        for name, key in (("employment_income_before_lsr", "wages"), ("self_employment_income_before_lsr", "business"), ("child_support_received", "support"), ("alimony_income", "alimony")):
            if p[key]: e[name] = dollars(p[key])
        if p["other"]: e[p["source"]] = dollars(p["other"])
        if home["told"]: e["is_in_k12_school"] = {y: p["school"] == "k12"}
        if home["told"] and p["school"] in ("full", "part"): e[f"is_{p['school']}_time_college_student"] = {y: True}
        persons.append(e)
    return persons, {"childcare_expenses": dollars(home["care"])} if home["care"] else {}, {"state_name": {y: "VA"}, "county_str": {y: home["county"]}}
def build(group, year, defaults=None):
    """One situation. defaults: {entity plural: {input: default}} to fill what a home leaves out, as policyengine.org's API does."""
    s = {k: {} for k in ("people", "marital_units", "tax_units", "families", "spm_units", "households")}
    for h in group:
        n = f"h{h['no']}"; persons, unit, house = entries(h, year); names = [f"{n}p{i}" for i in range(len(persons))]
        adults = [m for m, p in zip(names, h["people"]) if p["age"] >= 18]
        s["people"].update(zip(names, persons)); s["marital_units"][n] = {"members": adults}
        for m in names:
            if m not in adults: s["marital_units"][m] = {"members": [m]}
        for k in ("tax_units", "families"): s[k][n] = {"members": names}
        s["spm_units"][n] = {"members": names, **unit}; s["households"][n] = {"members": names, **house}
    for plural, inputs in (defaults or {}).items():
        for e in s[plural].values():
            for name, value in inputs.items(): e.setdefault(name, {str(year): value})
    return s
if __name__ == "__main__":
    from collections import Counter
    from law import year_pay
    H = homes(); print(len(H), "homes", sum(len(h["people"]) for h in H), "people")
    for k in KINDS:
        c = Counter()
        for h in H:
            if h["kind"] == k:
                a, b = (year_pay(h, 2026, x) for x in ("regulation", "manual305_1")); c["homes"] += 1; c["paid"] += a > 0; c["readings differ"] += a != b
        print(k, dict(c))
