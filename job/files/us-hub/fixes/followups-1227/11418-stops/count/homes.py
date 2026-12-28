"""1,000 made-up homes in Colorado, Missouri, North Carolina and Ohio (seed 11418), each worked out for 2012 to 2016, 2024 (Colorado) and 2026.
No survey data. A home is a dict; build() writes a group of homes as one situation for one year."""
import random

STATES = {"CO": 400, "MO": 250, "NC": 200, "OH": 150}
YEARS = {"CO": (2012, 2013, 2014, 2015, 2016, 2024, 2026), "MO": (2012, 2013, 2014, 2015, 2016, 2026), "NC": (2012, 2013, 2014, 2015, 2016, 2026), "OH": (2012, 2013, 2014, 2015, 2016, 2026)}
LIMIT = {"MO": 100_000, "NC": 300_000, "OH": 100_000_000}  # cents
OLD_MONTHS = ("2012-05", "2013-10", "2014-09")

def split(r, cents, accounts):
    """cents in whole parts over `accounts` places"""
    cuts = sorted(r.randint(0, cents) for _ in range(accounts - 1))
    return [b - a for a, b in zip([0, *cuts], [*cuts, cents])]

def homes():
    r = random.Random(11418); out = []
    for state, n in STATES.items():
        for i in range(n):
            h = {"state": state, "no": len(out)}
            adults = 2 if r.random() < 0.35 else 1
            kids = r.choice((1, 1, 2, 2, 3))
            if state == "CO":
                h["wages"] = [r.choice((0, 6_000, 12_000, 18_000, 24_000, 30_000, 42_000, 60_000, 90_000, 120_000)) + 12 * r.randint(0, 200) if k == 0 or r.random() < 0.5 else 0 for k in range(adults)]
                h["kids"] = [{"age": a, "care": 12 * (r.randint(100, 600) if a < 5 else r.randint(100, 300)), "status": r.choices(("CITIZEN", "LEGAL_PERMANENT_RESIDENT", "UNDOCUMENTED", "COFA_RESIDENT"), (70, 12, 12, 6))[0]} for a in (r.randint(2, 15) for _ in range(kids))]
                h["assets"] = r.choices((0, r.randint(0, 200_000), 1_000_000, 1_000_000.01, 2_000_000), (50, 40, 4, 3, 3))[0]
                h["old"] = None if r.random() < 0.6 else (r.choice(("co_ccap_is_in_entry_process", "co_ccap_is_in_re_determination_process")), r.choice(OLD_MONTHS), r.random() < 0.5)
                h["approved"] = r.random() < 0.3
            elif state == "OH":
                h["wages"] = [r.randint(6_000, 20_000)]
                h["kids"] = [{"age": r.randint(2, 4), "care": 12 * r.randint(100, 600)} for _ in range(kids)]
                pot = r.choices((r.randint(0, 5_000_000), LIMIT["OH"], LIMIT["OH"] + r.randint(1, 9), LIMIT["OH"] - r.randint(1, 9)), (50, 25, 15, 10))[0]
                h["savings"] = [[c, 0, 0] for c in split(r, pot, 1 + (kids if r.random() < 0.5 else 0))]
            else:
                h["adults"] = adults
                h["kids"] = [{"age": r.randint(1, 15), "ssi": k > 0 and r.random() < 0.6} for k in range(kids)]
                limit = LIMIT[state]
                pot = r.choices((r.randint(0, 2 * limit), limit, limit + r.randint(1, 5), limit - r.randint(1, 5)), (55, 25, 12, 8))[0]
                counted = adults + sum(not k["ssi"] for k in h["kids"])
                parts = split(r, pot, counted) if r.random() < 0.3 else [pot] + [0] * (counted - 1)
                h["savings"] = []; it = iter(parts)
                for k in range(adults + kids):
                    ssi = k >= adults and h["kids"][k - adults]["ssi"]
                    own = r.randint(0, 200_000) if ssi else next(it)
                    h["savings"].append(split(r, own, 3) if r.random() < 0.4 else r.choice(([own, 0, 0], [own, 0, 0], [0, own, 0], [0, 0, own])))
            out.append(h)
    return out

def build(group, year, old=True):
    """One situation. old=False leaves out what homes entered for the years before 2015."""
    s = {k: {} for k in ("people", "tax_units", "spm_units", "families", "households", "marital_units")}
    y = lambda v: {str(year): v}
    for h in group:
        n, state = h["no"], h["state"]; names = []
        adults = len(h["wages"]) if "wages" in h else h["adults"]
        for k in range(adults):
            p = {"age": y(33 + k)}
            if "wages" in h: p["employment_income"] = y(h["wages"][k])
            if state == "OH": p["weekly_hours_worked_before_lsr"] = y(40)
            if state == "CO" and h["approved"]: p["employment_income"][str(year - 1)] = 12_000 if k == 0 else 0
            s["people"][f"h{n}a{k}"] = p; names.append(f"h{n}a{k}")
        for k, c in enumerate(h["kids"]):
            p = {"age": y(c["age"]), "is_tax_unit_dependent": y(True)}
            if "care" in c: p["pre_subsidy_childcare_expenses"] = y(c["care"])
            if state == "CO": p |= {"immigration_status": y(c["status"]), "childcare_hours_per_day": y(8), "childcare_attending_days_per_month": y(20)}
            if state == "OH": p |= {"immigration_status": y("CITIZEN"), "oh_ccap_provider_type": y("CENTER"), "childcare_hours_per_week": y(40)}
            if c.get("ssi"): p |= {"receives_ssi": y(True)}
            s["people"][f"h{n}k{k}"] = p; names.append(f"h{n}k{k}")
        for name, own in zip(names, h.get("savings", [])):
            for account, cents in zip(("bank_account_assets", "stock_assets", "bond_assets"), own): s["people"][name][account] = y(cents / 100)
        unit = {"members": names}
        if state == "CO":
            unit["spm_unit_assets"] = y(h["assets"])
            if old and h["old"] and int(h["old"][1][:4]) <= year: unit[h["old"][0]] = {h["old"][1]: h["old"][2]}
            if h["approved"]: unit["co_ccap_eligible"] = {f"{year - 1}-12": True}
        place = {"members": names, "state_code": {str(t): state for t in (year - 1, year)}}
        if state == "CO": place["county"] = {str(t): "DENVER_COUNTY_CO" for t in (year - 1, year)}
        if state == "OH": place["county_str"] = y("FRANKLIN_COUNTY_OH")
        s["spm_units"][f"s{n}"] = unit; s["tax_units"][f"t{n}"] = {"members": names}; s["families"][f"f{n}"] = {"members": names}; s["households"][f"o{n}"] = place
        s["marital_units"] |= {f"m{n}": {"members": [x for x in names if "a" in x]}} | {f"m{n}{x}": {"members": [x]} for x in names if "k" in x}
    return s

def calculated(h, year, old=True):
    """The calculated variables that a home enters: homes with the same set share a run."""
    if h["state"] != "CO": return (h["state"],)
    flag = h["old"][0] if old and h["old"] and int(h["old"][1][:4]) <= year else ""
    return ("CO", flag, h["approved"])
