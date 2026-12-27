"""Families for the count of support paid, care costs and business losses, and refugees without children. Care costs are entered here, and for half of the families is_tanf_enrolled from February on.
A home: as in sweep_homes_wa, plus "part": "family" or "refugee", "year", and "told": whether enrollment is entered."""
import sweep_homes_wa as base
from sweep_homes_wa import DrawWa, true_home, entries

def families(count, seed=20261227):
    d = DrawWa(seed); out = []; n = 0
    while len(out) < count:
        h = d.home(f"x{n}"); n += 1
        if any(q.get("paid") or (q.get("business") or 0) < 0 for q in h["people"]) or "care" in h:
            h.update(part="family", year=2026, told=d.yes(.5)); out.append(h)
    return out, n

def refugees(count, seed=1311):
    d = DrawWa(seed); out = []
    for n in range(count):
        kind = d.of([("alone", .25), ("both refugees", .2), ("spouse is a citizen", .4), ("spouse gets SSI", .15)]); year = d.of([(2026, .4), (2024, .4), (2023, .2)])
        a = dict(id="a", age=d.age(20, 60), refugee=True); people = [a]
        if kind != "alone":
            b = dict(id="b", age=d.age(20, 61), spouse="a"); a["spouse"] = "b"; people.append(b)
            if kind != "spouse is a citizen": b["refugee"] = True
        for q in people:
            if d.yes(.55): q["wages"] = d.dollars(650, .6, 60, 2400)
            if d.yes(.12): q["business"] = -d.dollars(250, .6, 30, 900) if d.yes(.5) else d.dollars(400, .6, 40, 1500)
            if d.yes(.2): q["other"] = d.dollars(350, .5, 40, 1100)
            if d.yes(.25): q["paid"] = d.dollars(200, .6, 20, 800); q["paid_for"] = 1
        if kind == "spouse gets SSI":
            b["ssi"] = True; b["incapacitated"] = True
            if d.yes(.7): b.pop("wages", None)
            b.pop("business", None)
        out.append(dict(n=f"r{n}", kind=f"refugee: {kind}", part="refugee", year=year, told=False, people=people, returns=[[[q["id"] for q in people], []]], good_cause=True, entered=dict(ssi="entered", ids="none", support="parent", own=False, head=False, school="none", cash="person")))
    return out

def no_status(count, seed=1312):
    """More refugee couples, drawn apart: the spouse has no eligible immigration status."""
    out = []
    for h in refugees(count * 5, seed):
        if h["kind"] == "refugee: spouse is a citizen" and len(out) < count:
            h["people"][1]["alien"] = True; h.update(n="u" + h["n"], kind="refugee: spouse without a status"); out.append(h)
    assert len(out) == count; return out

way = lambda h: (h["part"], h["year"], h["entered"]["ssi"], h["entered"]["school"] != "none", h["entered"]["cash"], h["told"])

def situation(homes, year):
    y = str(year); months = [f"{y}-{m:02d}" for m in range(1, 13)]; s = {p: {} for p in ("people", "tax_units", "marital_units", "spm_units", "families", "households")}; first = 1
    put = lambda k, v: {m: v for m in months} if k in ("ssi", "receives_ssi") else {y: v}
    for h, home in enumerate(homes):
        e = entries(home, first); first += len(e["people"]); names = [f"h{h}p{i}" for i in range(len(e["people"]))]; care = home.get("care") or {}
        for q, name, row in zip(home["people"], names, e["people"]):
            row["pre_subsidy_childcare_expenses"] = round(12 * care["amount"] / len(care["for"]), 2) if q["id"] in care.get("for", []) else 0.0
            s["people"][name] = {k: put(k, v) for k, v in row.items()}
        for entity in ("tax_unit", "marital_unit"):
            for u, members in enumerate(e[entity]): s[f"{entity}s"][f"h{h}{entity}{u}"] = {"members": [names[i] for i in members]}
        unit = {k: put(k, v) for k, v in e["spm_unit"].items()}
        if home["told"]: unit["is_tanf_enrolled"] = {m: i > 0 for i, m in enumerate(months)}
        s["spm_units"][f"h{h}spm"] = {"members": names, **unit}; s["families"][f"h{h}fam"] = {"members": names}; s["households"][f"h{h}hh"] = {"members": names, "state_code": {y: "WA"}}
    return s
