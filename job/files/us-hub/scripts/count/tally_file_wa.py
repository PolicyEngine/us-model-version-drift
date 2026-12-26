"""tally_file_wa.py FOLDER [-own]: the units of the population file that move, sorted by kind and set against the grant by law.
FOLDER/result/model-{main,repair}[-own] holds what rows_variable_wa.py saved. Writes FOLDER/tally[-own].json and FOLDER/movers[-own].csv."""
import collections, csv, glob, gzip, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from law_wa import Home, by_law

D, TAIL = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else ""); G, MONTHS = "wa_tanf", (1, 11); f = lambda x: float(x or 0)


def load(version, what):
    got = []
    for path in sorted(glob.glob(f"{D}/result/model-{version}{TAIL}/count_{what}*.csv.gz")):
        got += list(csv.DictReader(gzip.open(path, "rt")))
    return got


units, people = {v: {r["spm_unit_id"]: r for r in load(v, "units")} for v in ("main", "repair")}, {}
for v in ("main", "repair"):
    seen = collections.defaultdict(list)
    for r in load(v, "people"): seen[r["spm_unit_id"]].append(r)
    people.update(seen)
grant = lambda v, u, m, g=G: round(f(units[v].get(u, {}).get(f"{g}@{m}")), 2)
row = lambda u: units["repair"].get(u) or units["main"][u]
weight = lambda u: f(row(u)["weight"])
NON = ("12", "13", "14")  # CPS: a partner, a roommate or somebody else who isn't related to the reference person


def home(u, m):
    """What the file says about a unit, as law_wa.py wants it."""
    rows = {r["person_id"]: r for r in people[u]}; out, spouse, pairs = {}, {}, collections.defaultdict(list); r0 = row(u)
    for i, r in rows.items(): pairs[r["marital_unit_row"]].append(i)
    for two in pairs.values():
        if len(two) == 2: spouse[two[0]], spouse[two[1]] = two[1], two[0]
    links = {i: [x for x in dict.fromkeys(str(int(f(r[k]))) for k in ("parent_1_id", "parent_2_id")) if x != "0" and x in rows and x != i] for i, r in rows.items()}
    for i, r in rows.items():
        support = f(r["child_support_received"]) / 12; ssi = f(r[f"ssi@{m}"]) > 0 or f(r[f"receives_ssi@{m}"]) > 0; k12 = f(r["is_full_time_student"]) > 0
        full = f(r.get("is_in_secondary_school")) > 0 and k12
        out[i] = dict(id=i, age=int(f(r["age"])), parents=links[i], spouse=spouse.get(i), pregnant=f(r["is_pregnant"]) > 0, ssi=ssi, incapacitated=f(r["is_disabled"]) > 0,
                      alien=not (f(r[f"wa_tanf_immigration_status_eligible@{m}"]) or f(r.get(f"wa_sfa_immigration_status_eligible@{m}"))), newcomer=f(r.get(f"wa_sfa_immigration_status_eligible@{m}")) > 0,
                      pupil=k12, student="full" if full else "part" if f(r.get("is_in_secondary_school")) > 0 else "", wages=round(f(r["employment_income_before_lsr"]), 2) / 12,
                      business=(max(round(f(r["self_employment_income_before_lsr"]), 2), 0) + max(round(f(r["sstb_self_employment_income_before_lsr"]), 2), 0)) / 12,
                      loss=min(f(r["self_employment_income_before_lsr"]), 0) / 12, rental=min(f(r["rental_income"]), 0) / 12, other=round(f(r[f"tanf_gross_unearned_income@{m}"]) - support - min(f(r["rental_income"]), 0) / 12, 4),
                      hours=f(r["weekly_hours_worked"]) * 52 / 12, savings=sum(f(r[k]) for k in ("bank_account_assets", "stock_assets", "bond_assets")), support=support, paid=round(f(r["child_support_expense"]) / 12, 4),
                      tax=r["tax_unit_row"], filer=f(r["is_tax_unit_head"]) + f(r["is_tax_unit_spouse"]) > 0, dependent=f(r["is_tax_unit_dependent"]) > 0, rrp=r.get("A_EXPRRP"), own=int(f(r["own_children_in_household"])),
                      head=f(r["is_household_head"]) > 0, listed=f(r["is_parent"]) > 0, sex="f" if f(r["is_female"]) else "m")
    for q in out.values():  # nobody named as a parent here: the filer of the child's return raises the child, or the oldest grown-up
        if q["age"] < 21 and not q["parents"] and (q["age"] < 18 or q["student"]):
            head = next((x["id"] for x in out.values() if x["tax"] == q["tax"] and x["filer"] and x["age"] >= 18 and x["id"] != q["id"]), None) or next((x["id"] for x in sorted(out.values(), key=lambda x: -x["age"]) if x["age"] >= 18 and x["id"] != q["id"]), None)
            if head:
                q["caretaker"] = head
                if q["rrp"] in NON or out[head]["rrp"] in NON: out[head]["unrelated"] = True
    for q in out.values():
        if q["support"] <= 0: continue
        kids = [k for k in out if q["id"] in out[k]["parents"] or out[k].get("caretaker") == q["id"]]
        to = [k for k in kids if out[k]["age"] < 18 and len(out[k]["parents"]) < 2] or [k for k in kids if out[k]["age"] < 18] or [k for k in kids if out[k]["age"] < 21] or ([q["id"]] if q["age"] < 18 else ["away"])
        q["gets"] = [{"amount": round(q["support"] / len(to), 4), "for": k, "to": q["id"]} for k in to]
    h = dict(people=list(out.values()))
    m0 = units["main"].get(u)
    ssi_cash = sum(q["savings"] for q in out.values() if q["ssi"])
    h["vehicles"] = max(round(f(m0["wa_tanf_countable_resources"]) - f(m0["spm_unit_cash_assets"]) if m0 else f(r0["wa_tanf_countable_resources"]) - max(f(r0["spm_unit_cash_assets"]) - ssi_cash, 0), 2), 0)
    care = f(r0["childcare_expenses"]) / 12
    if care > 0:
        small = [k for k, q in out.items() if q["age"] < 13]; by = next((q["id"] for q in sorted(out.values(), key=lambda q: -q["wages"] - q["business"]) if q["wages"] + q["business"] > 0 and any(q["id"] in out[k]["parents"] or out[k].get("caretaker") == q["id"] for k in small)), None)
        if by: h["care"] = {"amount": round(care, 2), "by": by, "for": small}
    return h


def kinds(u, m=1):
    """Every kind that a unit is of: who is on SSI, and what stays open in the description or isn't in it."""
    h = home(u, m); L = Home(h, (2026, m)); p = L.p; got = set(); law, notes = by_law(h, (2026, m)); inside = {x for n in notes for x in n[1]}
    kids = [k for k in p if L.child(k)]; parents = {x for k in kids for x in L.parents(k)}; near = parents | {L.mate(x) for x in parents} - {None}; sick = [x for x in p if L.ssi(x)]
    change = abs(grant("repair", u, m) - grant("main", u, m))
    if change < 1 and not sick: got.add("cents only")
    if change <= 10 and grant("repair", u, m) == 0 and grant("main", u, m) < 10 and not sick: got.add("a grant below $10")
    if sick: got.add("somebody on SSI")
    for name, test in (("a parent or stepparent on SSI", lambda x: x in near), ("a child on SSI", lambda x: x in kids), ("a relative or caretaker on SSI who raises a child without a parent", lambda x: any(p[k].get("caretaker") == x for k in kids)),
                       ("a grown child of 18 or older on SSI", lambda x: x not in kids and x not in near and any(y in p for y in p[x]["parents"]))):
        if any(test(x) for x in sick): got.add(name)
    if any(x not in near and x not in kids and not any(y in p for y in p[x]["parents"]) and not any(p[k].get("caretaker") == x for k in kids) for x in sick): got.add("another grown-up on SSI")
    if any(x in sick and x not in kids and (p[x]["other"] > 0 or p[x]["wages"] + p[x]["business"] > 0) and x not in near for x in p): got.add("OPEN another adult on SSI with other income")
    if any(x in kids and (p[x]["other"] > 0 or any(g["for"] == x for q in p.values() for g in q.get("gets") or [])) for x in sick): got.add("OPEN a child on SSI with income")
    if any(x in kids for x in sick) and any(p[x]["wages"] + p[x]["business"] + p[x]["other"] > 0 for x in near): got.add("OPEN a child on SSI, a parent has income")
    if any(x in near and p[x]["age"] >= 21 and p[x]["dependent"] and not p[x]["listed"] for x in sick): got.add("OPEN a dependent parent of 21 or older on SSI, not entered as a parent")
    if any(q["rental"] < 0 for q in p.values()): got.add("OPEN a rental loss")
    if any(x in sick and y not in sick and y != x and L.mate(x) != y and p[y]["wages"] + p[y]["business"] + p[y]["other"] > 0 for k in kids for x in L.parents(k) for y in L.parents(k)): got.add("OPEN a second parent with income, not married to the parent on SSI")
    if any(q["loss"] < 0 for q in p.values()): got.add("a business loss")
    if any(q["pregnant"] and not L.kids_of(q["id"]) and L.mate(q["id"]) for q in p.values()) and not kids: got.add("OPEN pregnant with a spouse, no child")
    if any(q["student"] for q in p.values()): got.add("a student of 18 to 20")
    if any(q["savings"] > 0 for x, q in p.items() if x in sick) and sum(q["savings"] for q in p.values()) + h["vehicles"] > 12000: got.add("savings of somebody on SSI")
    if any(k in kids and not L.ssi(k) and (p[k]["other"] > 0) for k in p): got.add("a child in the unit with income")
    if any(q.get("gets") for q in p.values()): got.add("support received" + (", on an adult" if any(q.get("gets") and not L.child(q["id"]) for q in p.values()) else ""))
    if any(q["paid"] > 0 for q in p.values()): got.add("support paid")
    rest = [x for x in p if x not in near and x not in kids and not any(p[k].get("caretaker") == x for k in kids)]
    if kids and rest: got.add("another grown-up in the unit")
    if any(q["rrp"] == "13" and q["id"] in rest for q in p.values()): got.add("an unmarried partner who isn't a parent")
    if kids and not parents: got.add("no parent here")
    if any(q["alien"] for q in p.values()): got.add("somebody without an eligible status")
    if any(L.minor(x) for x in parents): got.add("a parent under 18")
    if not kids: got.add("nobody who counts as a child")
    if sick and len(sick) < len(p) and all(q["alien"] for x, q in p.items() if x not in sick): got.add("only somebody on SSI has an eligible status")
    if len(notes) > 1: got.add("two units by law")
    return got, law, notes


VIEWS = {"law": {}, "manual": dict(ssi_child="manual"), "anyone_on_ssi_counts": dict(ssi_size="anyone"), "support_counts": dict(support="counts"), "support_parent": dict(owner="parent", support="counts"), "all_in": dict(choice="all"), "only_spouses": dict(difference="spouses")}
WAYS = ("right, right", "right, wrong", "wrong, right", "wrong, nearer", "wrong, further", "wrong, as far")


def way(a, b):
    if a < .995: return "right, wrong" if b >= .995 else "wrong, right" if b < .005 <= a else "right, right" if a < .005 else "wrong, nearer" if b < a - .005 else "wrong, further"  # main pays cents: less than $1 off counts as right on main
    return "wrong, right" if b < .005 else "wrong, nearer" if b < a - .005 else "wrong, further" if b > a + .005 else "wrong, as far"


if __name__ == "__main__":
    ids = sorted(set(units["main"]) | set(units["repair"]), key=int); size = lambda s: [len(s), round(sum(map(weight, s)))]
    out = dict(units=len(ids), weighted=round(sum(map(weight, ids))), with_grant={v: {f"{g}@{m}": size([u for u in ids if grant(v, u, m, g) > 0]) for g in (G, "wa_sfa", "wa_rca") for m in MONTHS} for v in ("main", "repair")}); lines = []
    out["moved_by_grant"] = {f"{g}@{m}": size([u for u in ids if grant("main", u, m, g) != grant("repair", u, m, g)]) for g in (G, "wa_sfa", "wa_rca") for m in MONTHS}
    for m in MONTHS:
        mine = [u for u in ids if grant("main", u, m) != grant("repair", u, m)]; r = out[f"month {m}"] = dict(moved=size(mine)); change = {u: grant("repair", u, m) - grant("main", u, m) for u in mine}
        for word, s in (("up", [u for u in mine if change[u] > 0]), ("down", [u for u in mine if change[u] < 0]), ("down, less than $1", [u for u in mine if -1 < change[u] < 0])):
            r[word] = dict(units=size(s), mean=round(sum(change[u] * weight(u) for u in s) / max(sum(map(weight, s)), 1), 2))
        tags = {u: kinds(u, m)[0] for u in mine}; big = {u for u in mine if abs(change[u]) >= 1}
        for name, how in VIEWS.items():
            law = {u: sum(n[4] for n in by_law(home(u, m), (2026, m), how)[1] if n[3] == "TANF") for u in mine}; a = {u: abs(grant("main", u, m) - law[u]) for u in mine}; b = {u: abs(grant("repair", u, m) - law[u]) for u in mine}; w = {u: way(a[u], b[u]) for u in mine}
            part = lambda s: dict(moved=size(s), nearer=size([u for u in s if b[u] < a[u] - .005]), now_right=size([u for u in s if w[u] == "wrong, right"]), further=size([u for u in s if b[u] > a[u] + .005]), as_far=size([u for u in s if w[u] == "wrong, as far"]), was_right=size([u for u in s if w[u] == "right, wrong"]),
                                  was_right_over_1000=size([u for u in s if w[u] == "right, wrong" and 12 * b[u] > 1000]), year_nearer=round(sum(12 * weight(u) * (a[u] - b[u]) for u in s if b[u] < a[u])), year_further=round(sum(12 * weight(u) * (b[u] - a[u]) for u in s if b[u] > a[u])))
            r[name] = dict(all=part(mine), a_dollar_or_more=part([u for u in mine if u in big]), records_error=[round(sum(a.values())), round(sum(b.values()))])
            if name == "law": r["kinds"] = {k: part([u for u in mine if u in big and k in tags[u]]) for k in sorted({k for u in big for k in tags[u]})}  # only moves of $1 or more
            lines += [dict(view=name, month=m, unit=u, weight=weight(u), main=grant("main", u, m), repair=grant("repair", u, m), law=law[u], way=w[u], kinds=" | ".join(sorted(tags[u])) if name == "law" else "") for u in mine if name == "law" or w[u] != "wrong, right"]
    json.dump(out, open(f"{D}/tally{TAIL}.json", "w"), indent=1)
    if lines:
        with gzip.open(f"{D}/movers{TAIL}.csv.gz", "wt", newline="") as h:
            w = csv.DictWriter(h, lines[0]); w.writeheader(); w.writerows(lines)
    show = lambda d: " ".join(f"{k}={v[0]} ({v[1]:,})" if isinstance(v, list) else f"{k}={v:,}" for k, v in d.items())
    print("units", out["units"], out["weighted"], "| moved by grant:", out["moved_by_grant"]); print("with a grant:", out["with_grant"])
    for m in MONTHS:
        r = out[f"month {m}"]; print(f"== month {m}: moved {r['moved']} up {r['up']} down {r['down']} cents {r['down, less than $1']}")
        for v in VIEWS: print("  ", v, "| all:", show(r[v]["all"])); print("  ", v, "| $1 or more:", show(r[v]["a_dollar_or_more"]), "| error", r[v]["records_error"])
        for k, v in r["kinds"].items(): print("     ", k, "|", show(v))
