"""Made-up homes for #10647 and the amounts by law, worked out here from the statutes and forms. No import of the model, no survey data.

Law: 26 USC 86 (taxable part of the filers' own benefits); Schedule A 2025 rows; C.R.S. 39-22-2003 and DR 0104 (2025: $19/$25/$29/$35, no refund for 2026);
Maine Schedule PTFC/STFC 2025 and the 2026 amounts of 36 M.R.S. 5213-A and 5219-KK as adjusted; S. 4083 section 1A(d) for the reform's income (2026)."""
import math, random

FILER, TOTAL, LINE9, BOND = "filer_tax_exempt_social_security", "tax_exempt_social_security", "co_other_additions", "co_taxable_state_local_bond_interest"
ROWS = [20e3, 30e3, 40e3, 50e3, 60e3, 70e3, 80e3, 90e3, 100e3, 120e3, 140e3, 160e3, 180e3, 200e3, 225e3, 250e3, 275e3, 300e3]


def taxable(other, own, status):  # 26 USC 86(a) to (c)
    base, second = (32e3, 44e3) if status == "JOINT" else (25e3, 34e3)
    income = other + own / 2
    if income <= base:
        return 0.0
    first = min(own / 2, (income - base) / 2)
    if income <= second:
        return first
    return min(0.85 * own, 0.85 * (income - second) + min(first, (second - base) / 2))


def law(h):
    f, year, joint = h["facts"], h["year"], h["status"] == "JOINT"
    own, interest = f["own"], f["interest"]
    taxed = taxable(f["income"] + interest, own, h["status"])
    untaxed = f["untaxed"] if f["untaxed"] is not None else own - taxed
    agi = f["income"] + taxed
    out = {}
    if h["state"] == "CO":
        magi = agi + untaxed + f["bond"]
        out["co_modified_agi"] = magi
        out["co_additions"] = max(f["line9"], f["bond"])
        tier = 19 if magi < 52_001 else 25 if magi < 105_001 else 29 if magi < 168_001 else 35
        out["co_sales_tax_refund"] = tier * (1 + joint) if year == 2025 else 0
    if h["state"] == "ME":
        income = agi + untaxed + interest
        out["me_sales_and_property_tax_fairness_credit_income"] = income
        n = f["dependents"]
        amounts = {2025: (155, 215, 250, 280), 2026: (155, 220, 255, 285)}[year]
        k = 0 if h["status"] == "SINGLE" else 1 + min(2, n if joint else max(0, n - 1))
        start = {2025: (25_450, 38_200, 50_950), 2026: (26_050, 39_050, 52_100)}[year]
        i, step, each = {"SINGLE": (0, 500, 10), "HEAD_OF_HOUSEHOLD": (1, 750, 15), "JOINT": (2, 1_000, 20)}[h["status"]]
        out["me_sales_tax_fairness_credit"] = max(0, amounts[k] - each * math.ceil(max(0, round(income - start[i], 4)) / step))
        cap = 2_000 if f["age"] >= 65 else 1_000 if year == 2025 else 1_500
        out["me_property_tax_fairness_credit"] = min(cap, max(0, 0.15 * f["rent"] + f["property_tax"] - 0.04 * income))
    if h["state"] == "TX":
        out["state_sales_tax_income_bracket"] = 1 + sum(agi + untaxed + interest >= r for r in ROWS)
    if h["state"] == "WA":
        out["wa_pte_tax_exempt_social_security"] = untaxed
    if year == 2026 and h["state"] in ("CO", "TX"):
        out["watca_alternative_tax_magi"] = agi + untaxed
    return out


MONEY = ("co_sales_tax_refund", "me_sales_tax_fairness_credit", "me_property_tax_fairness_credit")


def home(kind, state, year, people, status, entries=None, facts=None):
    f = {"income": 0, "own": 0, "interest": 0, "untaxed": None, "bond": 0, "line9": 0, "rent": 0, "property_tax": 0, "dependents": 0, "age": 0}
    for p in people:
        own = p["social_security_retirement"] if "social_security_retirement" in p else p.get("social_security_survivors", 0)
        if p["role"] == "dependent":
            f["dependents"] += 1
            continue
        f["income"] += p.get("employment_income", 0) + p.get("taxable_private_pension_income", 0)
        f["own"] += own
        f["interest"] += p.get("tax_exempt_interest_income", 0)
        f["rent"] += p.get("rent", 0)
        f["property_tax"] += p.get("real_estate_taxes", 0)
        f["age"] = max(f["age"], p["age"])
    f.update(facts or {})
    h = {"kind": kind, "state": state, "year": year, "people": people, "status": status, "entries": entries or {}, "facts": f}
    h["law"] = law(h)
    return h


def all_homes():
    r, homes = random.Random(106471228), []
    k = lambda a, b, step=100: float(r.randrange(a, b + 1, step))
    states = ["CO", "ME", "TX", "WA"]

    def housing(p):
        if r.random() < 0.7:
            p["rent"] = k(6_000, 16_500, 300)
        else:
            p["real_estate_taxes"] = k(900, 2_500)
        return p

    def person(role, age, **x):
        return {"role": role, "age": age, **{n: v for n, v in x.items() if v}}

    def child(p_benefit, low=2_000, high=12_000):
        return person("dependent", r.randint(3, 15), social_security_survivors=k(low, high) if r.random() < p_benefit else 0)

    for i in range(600):  # ordinary homes: nothing special entered
        state, year, t = states[i % 4], 2025 + (i // 4) % 2, (i // 8) % 9
        if t == 0:
            homes.append(home("one worker", state, year, [housing(person("head", r.randint(25, 60), employment_income=k(25_000, 90_000)))], "SINGLE"))
        elif t == 1:
            homes.append(home("a worker of 62 to 64 with benefits", state, year, [housing(person("head", r.randint(62, 64), employment_income=k(15_000, 60_000), social_security_retirement=k(9_000, 30_000)))], "SINGLE"))
        elif t == 2:
            homes.append(home("a retired person", state, year, [housing(person("head", r.randint(66, 80), taxable_private_pension_income=k(0, 50_000), social_security_retirement=k(18_000, 40_000)))], "SINGLE"))
        elif t == 3:
            homes.append(home("a couple with benefits", state, year, [housing(person("head", r.randint(66, 78), taxable_private_pension_income=k(0, 60_000), social_security_retirement=k(20_000, 40_000))), person("spouse", r.randint(66, 75), social_security_retirement=k(12_000, 25_000))], "JOINT"))
        elif t == 4:
            homes.append(home("a working couple", state, year, [housing(person("head", r.randint(25, 60), employment_income=k(25_000, 90_000))), person("spouse", r.randint(25, 60), employment_income=k(0, 60_000))], "JOINT"))
        elif t == 5:
            homes.append(home("one parent", state, year, [housing(person("head", r.randint(25, 55), employment_income=k(28_000, 75_000))), child(0.5)], "HEAD_OF_HOUSEHOLD"))
        elif t == 6:
            homes.append(home("a couple with children", state, year, [housing(person("head", r.randint(25, 55), employment_income=k(28_000, 90_000))), person("spouse", r.randint(25, 55), employment_income=k(0, 40_000)), *[child(0.3) for _ in range(r.randint(1, 2))]], "JOINT"))
        elif t == 7:
            homes.append(home("a filer who supports their mother", state, year, [housing(person("head", r.randint(40, 60), employment_income=k(28_000, 75_000))), person("dependent", r.randint(72, 88), social_security_retirement=k(13_000, 22_000) if r.random() < 0.8 else 0)], "HEAD_OF_HOUSEHOLD"))
        else:
            homes.append(home("a widowed parent", state, year, [housing(person("head", r.randint(30, 55), employment_income=k(28_000, 60_000))), child(1), child(1)], "HEAD_OF_HOUSEHOLD"))
    for i in range(320):  # homes with an entry
        state, year, t = states[i % 4], 2025 + (i // 4) % 2, (i // 8) % 10
        wage = k(30_000, 70_000)
        if t == 0:
            T = k(3_000, 15_000)
            homes.append(home("entered total, no dependent", state, year, [housing(person("head", 64, employment_income=wage))], "SINGLE", {TOTAL: T}, {"untaxed": T}))
        elif t in (1, 2):
            c = child(1, 2_000, 9_000)
            T = c["social_security_survivors"] + k(1_000, 9_000)
            own = t == 2
            homes.append(home(f"entered total above the child's benefits, {'the filer own amount' if own else 'the child in it'}", state, year, [housing(person("head", 55, employment_income=wage)), c], "HEAD_OF_HOUSEHOLD", {TOTAL: T}, {"untaxed": T if own else T - c["social_security_survivors"]}))
        elif t == 3:
            c = child(1, 6_000, 12_000)
            T = k(1_000, 5_900)
            homes.append(home("entered total below the child's benefits", state, year, [housing(person("head", 55, employment_income=wage)), c], "HEAD_OF_HOUSEHOLD", {TOTAL: T}, {"untaxed": T}))
        elif t == 4:
            F = k(2_000, 12_000)
            homes.append(home("entered filer amount", state, year, [housing(person("head", 55, employment_income=wage)), child(1)], "HEAD_OF_HOUSEHOLD", {FILER: F}, {"untaxed": F}))
        elif t in (5, 6):  # section 86 leaves at least 15 percent untaxed, so a zero beside benefits is not the answer
            homes.append(home(f"entered zero {'total' if t == 5 else 'filer amount'} beside benefits", state, year, [housing(person("head", 64, employment_income=k(20_000, 50_000), social_security_retirement=k(9_000, 24_000)))], "SINGLE", {TOTAL if t == 5 else FILER: 0.0}))
        elif t == 7:
            I = k(500, 6_000)
            homes.append(home("bond interest from other states", state, year, [housing(person("head", 45, employment_income=wage, tax_exempt_interest_income=I))], "SINGLE", {BOND: I} if state == "CO" else {}, {"bond": I} if state == "CO" else {}))
        elif t == 8:
            c = child(1)
            c["tax_exempt_interest_income"] = k(500, 6_000)
            homes.append(home("a child with benefits and interest", state, year, [housing(person("head", 45, employment_income=wage)), c], "HEAD_OF_HOUSEHOLD"))
        else:
            I, more = k(500, 4_000), k(100, 2_000)
            homes.append(home("entered line 9 with bond interest in it", "CO", year, [housing(person("head", 45, employment_income=wage, tax_exempt_interest_income=I))], "SINGLE", {BOND: I, LINE9: I + more}, {"bond": I, "line9": I + more}))
    return homes


# The other household that stands before each home, one kind for each run.
OTHERS = {"beside filer": {FILER: 7_500.0}, "beside total": {TOTAL: 5_000.0}, "beside line 9": {LINE9: 3_999.0, BOND: 3_000.0}, "beside nothing": {}}


def limits():
    """The limits that the change moves or touches: at, one cent below, one cent above."""
    out = []
    for T in (0.0, 0.01, 0.02):
        out.append((f"benefits $12,000, total ${T:.2f}", home("limit", "CO", 2025, [{"role": "head", "age": 64, "employment_income": 30_000.0, "social_security_retirement": 12_000.0}], "SINGLE", {TOTAL: T})))
        out.append((f"benefits $12,000, filer amount ${T:.2f}", home("limit", "CO", 2025, [{"role": "head", "age": 64, "employment_income": 30_000.0, "social_security_retirement": 12_000.0}], "SINGLE", {FILER: T})))
    for T in (7_999.99, 8_000.0, 8_000.01):
        out.append((f"child $8,000, total ${T:,.2f}", home("limit", "CO", 2025, [{"role": "head", "age": 50, "employment_income": 45_000.0}, {"role": "dependent", "age": 10, "social_security_survivors": 8_000.0}], "HEAD_OF_HOUSEHOLD", {TOTAL: T})))
    for T in (2_999.99, 3_000.0, 3_000.01):
        out.append((f"bond interest $3,000, line 9 ${T:,.2f}", home("limit", "CO", 2025, [{"role": "head", "age": 50, "employment_income": 50_000.0}], "SINGLE", {BOND: 3_000.0, LINE9: T})))
    for I in (2_000.0, 2_000.99, 2_001.0):
        out.append((f"wages $50,000, bond interest ${I:,.2f}", home("limit", "CO", 2025, [{"role": "head", "age": 50, "employment_income": 50_000.0}], "SINGLE", {BOND: I}, {"bond": I})))
    return out


if __name__ == "__main__":
    import collections
    H = all_homes()
    print(len(H), collections.Counter(h["kind"] for h in H))
    print([h["law"] for h in H[:12]])
