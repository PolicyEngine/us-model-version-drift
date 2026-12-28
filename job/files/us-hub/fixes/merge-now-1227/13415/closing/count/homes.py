"""1,500 made-up Ohio homes for 2026, the lawful payment of each, and the ways to enter them.

Shares for disabled adults in poor homes, from Census report P70-152 (2014 survey), tables A-2 and A-3, for ages 18 to 64:
  severe disability 29.117 million, 28.6% of them poor; other disability 17.121 million, 16.2% poor -> 75% of the poor ones are severe.
  Severe: 46.6% get Social Security, SSI or Medicare; 54.4% of the others work; 60.4% are prevented from working.
  Other: at most 13.6% get Social Security or SSI; 68.4% work; 15.2% are prevented from working.
  Of those with a benefit 12.2% work, and few of them much.
So 80% (severe) and 12% (other) of the people who neither get a benefit nor work are taken as unable to work and with a doctor's statement.
By law (Ohio Guidelines 2026-2027, pages 12 and 47): a benefit is proof, and a doctor's statement is proof for somebody who can't do substantial work."""
import math, random

YEAR, SEED, N = 2026, 13415, 1500
FPL1, FPLN = 15_650, 5_500   # 2025 guideline, used for 2026
REGION = {"ASHTABULA_COUNTY_OH": 1.06, "FRANKLIN_COUNTY_OH": 1.0, "ADAMS_COUNTY_OH": 0.94}
FUEL = {"PROPANE": 1.0, "FUEL_OIL": 1.0, "NATURAL_GAS": 0.6693565, "ELECTRICITY": 0.6693565}


def wage(r):
    return round(r.lognormvariate(math.log(35_000), 0.8), 2)


def draw(r):
    people = []
    me = dict(age=r.randint(18, 59), wages=0, ssdi=0, ssi=0, disabled=r.random() < 0.8, pt=False, kind="no disability")
    if me["disabled"]:
        severe = r.random() < 0.75
        if r.random() < (0.466 if severe else 0.136):
            me["pt"], me["kind"] = True, "gets SSDI or SSI"
            which = r.choices(["ssdi", "ssi", "both"], [14, 12, 3])[0]
            if which != "ssi":
                me["ssdi"] = r.randint(6_000, 18_000) if which == "ssdi" else r.randint(3_000, 8_000)
            if which != "ssdi":
                me["ssi"] = r.randint(3_000, 11_000) if which == "ssi" else r.randint(2_000, 6_000)
            if r.random() < 0.122:
                me["wages"] = r.randint(1_000, 12_000)
        elif r.random() < (0.544 if severe else 0.684):
            me["wages"] = wage(r)
            me["kind"] = "works above $1,690 a month" if me["wages"] / 12 > 1_690 else "works below that"
        else:
            me["pt"] = r.random() < (0.80 if severe else 0.12)
            me["kind"] = "can't work, no benefit" if me["pt"] else "doesn't work, not permanent and total"
    elif r.random() < 0.7:
        me["wages"] = wage(r)
    people.append(me)
    other = lambda age, wages=0: dict(age=age, wages=wages, ssdi=0, ssi=0, disabled=False, pt=False, kind="")
    if r.random() < 0.3:
        people.append(other(r.randint(20, 59), wage(r) if r.random() < 0.6 else 0))
    adults = len(people)
    if r.random() < 0.35:
        people += [other(r.randint(6, 17) if r.random() < 0.8 else r.randint(0, 5)) for _ in range(r.choice([1, 1, 2, 3]))]
    if r.random() < 0.07:
        people.append(other(r.randint(60, 64)))
    return dict(people=people, adults=adults, county=r.choice(list(REGION)), fuel=r.choice(list(FUEL)))


def income(home):
    return sum(p["wages"] + p["ssdi"] + p["ssi"] for p in home["people"])


def guideline(home):
    return FPL1 + FPLN * (len(home["people"]) - 1)


def homes():
    r, out = random.Random(SEED), []
    while len(out) < N:
        home = draw(r)
        if income(home) <= 1.7 * guideline(home):   # everybody drawn gets the payment
            out.append(home)
    return out


def amount(home, counts):
    """counts(person): does this member's disability count?"""
    share = min(150, max(50, 100 * income(home) / guideline(home)))
    raised = any(p["age"] >= 60 or p["age"] <= 5 or counts(p) for p in home["people"])
    return math.floor((304 - 0.19 * share) * FUEL[home["fuel"]] * REGION[home["county"]] * (1.75 if raised else 1) + 0.5)


law = lambda home: amount(home, lambda p: p["pt"])
SAID = {"general": lambda p: (p["disabled"], False, False),          # is_disabled only
        "false": lambda p: (p["disabled"], p["pt"], False),           # the special entry true, or false on purpose
        "documented": lambda p: (p["disabled"], p["pt"], p["disabled"] and not p["pt"])}   # the special entry true, or the new no


def by_hand(home, said, version):
    def counts(p):
        general, special, no = SAID[said](p)
        if version == "either entry, and a no":
            return special or general and not no
        benefit = p["ssdi"] + (0 if version == "only with a benefit, SSI unknown" else p["ssi"])
        return special or general and not no and benefit > 0
    return amount(home, counts)


def situation(some, said, new):
    d = {k: {} for k in ("people", "households", "tax_units", "families", "spm_units", "marital_units")}
    y = str(YEAR)
    for h, home in enumerate(some):
        names = []
        for i, p in enumerate(home["people"]):
            general, special, no = SAID[said](p)
            x = {"age": {y: p["age"]}}
            for key, name in (("wages", "employment_income"), ("ssdi", "social_security_disability"), ("ssi", "ssi")):
                if p[key]:
                    x[name] = {y: p[key]}
            if general:
                x["is_disabled"] = {y: True}
                if special:
                    x["is_permanently_and_totally_disabled"] = {y: True}
                elif no and new:
                    x["disability_is_not_permanent_and_total"] = {y: True}
                elif said != "general":
                    x["is_permanently_and_totally_disabled"] = {y: False}
            names.append(f"h{h}p{i}")
            d["people"][names[-1]] = x
        for group in ("tax_units", "families"):
            d[group][f"{group}{h}"] = {"members": names}
        d["spm_units"][f"s{h}"] = {"members": names, "heating_type": {y: home["fuel"]}, "heating_expense": {y: 1_200}}
        d["households"][f"h{h}"] = {"members": names, "state_code": {y: "OH"}, "county": {y: home["county"]}}
        d["marital_units"][f"m{h}"] = {"members": names[:home["adults"]]}
        for name in names[home["adults"]:]:
            d["marital_units"][f"m{name}"] = {"members": [name]}
    return d


one = lambda age, wages=0, ssdi=0, ssi=0, disabled=False, pt=False: dict(age=age, wages=wages, ssdi=ssdi, ssi=ssi, disabled=disabled, pt=pt, kind="")
home = lambda people, county="FRANKLIN_COUNTY_OH", adults=1: dict(people=people, adults=adults, county=county, fuel="PROPANE")
NAMED = [("person of 40, Ashtabula, no income, can't work", home([one(40, disabled=True, pt=True)], "ASHTABULA_COUNTY_OH")),
         ("family of four, Ashtabula, $32,150, one parent can't work", home([one(40, 32_150), one(38, disabled=True, pt=True), one(10), one(8)], "ASHTABULA_COUNTY_OH", 2)),
         ("person of 45, Franklin, SSDI of $12,000", home([one(45, ssdi=12_000, disabled=True, pt=True)])),
         ("person of 35, Franklin, $24,000 of wages, disability not permanent and total", home([one(35, 24_000, disabled=True)])),
         ("person of 35, Franklin, $15,650 of wages, disability not permanent and total", home([one(35, 15_650, disabled=True)])),
         ("person of 35, Franklin, no income, disability not permanent and total", home([one(35, disabled=True)]))]
