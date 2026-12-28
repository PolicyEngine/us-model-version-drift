"""main (the two new statuses entered as UNDOCUMENTED), f36bc56a74 and the new commit against the hand rule: counts, everybody who ends further, the homes with a name, the undocumented twin, and whether another home, a default or a run alone changes a result."""
import collections

import ap_homes as K

ROUTE = {"is_medicaid_eligible": "M", "is_chip_eligible": "C", "is_basic_health_program_eligible": "E", "wa_apple_health_expansion_eligible": "W", "wa_apple_health_kids_eligible": "K", "or_healthier_oregon_eligible": "O"}
VALUE = {"M": "medicaid", "C": "chip", "W": "wa_apple_health_cost_if_enrolled", "K": "wa_apple_health_cost_if_enrolled", "O": "or_healthier_oregon_cost"}
routes = lambda p: {c for n, c in ROUTE.items() if p[n]}
short = {"immigration_status_str": "", "has_asylum_application_employment_authorization": "permit=", "asylum_application_pending_days": "days="}


def words(h):
    return f"{h['year']} {h['state']}: " + "; ".join(" ".join([str(p["age"]), *(f"{short.get(k, k + '=')}{v}" for k, v in p.items() if k != "age")]) for p in h["people"].values())


def worth(h, n, wanted, runs):  # the largest estimate any of the three versions gives for a route that counts
    best = max([r[str(h["id"])]["people"][n][VALUE[c]] for r in runs for c in wanted if c in VALUE and c in routes(r[str(h["id"])]["people"][n])], default=0)
    return best or 5000.0


def distance(h, r, runs):
    cover, credit, omni, cascade = h["law"]
    x, parts = r[str(h["id"])], {}
    for n, wanted in cover.items():
        if wanted is None:
            continue
        got = routes(x["people"][n])
        if wanted == "none":
            if got:
                parts[f"{n} covered, by law not"] = max([x["people"][n][VALUE[c]] for c in got if c in VALUE], default=0) or 5000.0
        elif not got & wanted:
            parts[f"{n} not covered, by law {'/'.join(sorted(wanted))}"] = worth(h, n, wanted, runs)
    for n, lawful, have in (("credit", credit, x["aca_ptc"]), ("OmniSalud", omni, x["co_omnisalud"]), ("Cascade", cascade, x["wa_cascade_care_savings"])):
        if lawful is not None and abs(lawful - have) > 0.5:
            parts[f"{n} {have:,.2f}, by law {lawful:,.2f}"] = abs(lawful - have)
    return sum(parts.values()), parts


def table(title, homes, a, b, runs, rows=False):
    near, far, unmoved_off = [], [], 0
    at = [0, 0]
    for h in homes:
        (p, pa), (q, pb) = distance(h, a, runs), distance(h, b, runs)
        at[0] += p < 1
        at[1] += q < 1
        if abs(p - q) >= 1:
            (near if q < p else far).append((abs(p - q), h, pa, pb))
        elif q >= 1:
            unmoved_off += 1
    print(f"{title}: {len(homes)} homes, at the law {at[0]} -> {at[1]} | nearer {len(near)}, ${sum(r[0] for r in near):,.0f}, largest {max((r[0] for r in near), default=0):,.2f} | further {len(far)}, ${sum(r[0] for r in far):,.0f}, largest {max((r[0] for r in far), default=0):,.2f} | off the law and as far as before {unmoved_off}", flush=True)
    if rows:
        for gap, h, pa, pb in sorted(far, key=lambda r: -r[0])[:60]:
            print(f"   further ${gap:,.2f} | {h['kind']}{', ' + h['note'] if h['note'] != h['kind'] else ''} | {words(h)} | before {pa} | now {pb}", flush=True)
    return near, far


def show(homes, runs):
    main, old, new = (runs[f"{t} plain"] for t in ("main", "old", "new"))
    three = (main, old, new)
    stops = {t: sum(isinstance(v, str) for v in r.values()) for t, r in runs.items()}
    print("stops:", stops, sorted({v for r in runs.values() for v in r.values() if isinstance(v, str)})[:4], flush=True)
    if any(stops.values()):
        return True
    bad = False
    print("##### homes with a name: main as undocumented / f36bc56a74 / new / wanted", flush=True)
    for h in homes:
        if h["kind"] == "named":
            i, line = str(h["id"]), []
            for n, want in h["want"].items():
                get = lambda r: next(iter(r[i]["people"].values()))[n] if n in next(iter(r[i]["people"].values())) else r[i][n]
                want = get(main) if want is None else want
                ok = abs(get(new) - want) < 0.02
                bad |= not ok
                line.append(f"{n} {get(main):,.2f} / {get(old):,.2f} / {get(new):,.2f} / {want:,.2f}" + ("" if ok else " <-- NOT WANTED"))
            print(f"{h['note']}, {h['year']} | " + "; ".join(line) + f" | credit {main[i]['aca_ptc']:,.2f} {old[i]['aca_ptc']:,.2f} {new[i]['aca_ptc']:,.2f} | net income {main[i]['household_net_income']:,.2f} {old[i]['household_net_income']:,.2f} {new[i]['household_net_income']:,.2f}", flush=True)
    judged = [h for h in homes if h.get("law") and h["kind"] not in ("limit", "permit left blank")]
    blank, limit = [h for h in homes if h["kind"] == "permit left blank"], [h for h in homes if h["kind"] == "limit"]
    ordinary = [h for h in judged if h["ordinary"]]
    for title, some in (("ordinary homes", ordinary), ("rarer homes", [h for h in judged if not h["ordinary"]]), ("all of these", judged), ("homes at a limit", limit), ("permit left blank, by the true facts", blank)):
        print(f"##### {title}")
        table("  main to f36bc56a74", some, main, old, three)
        table("  main to new", some, main, new, three, rows=True)
        table("  f36bc56a74 to new", some, old, new, three, rows=True)
    print("##### f36bc56a74 to new and main to new, by kind and state", flush=True)
    for k in sorted({(h["kind"], h["state"]) for h in judged}):
        some = [h for h in judged if (h["kind"], h["state"]) == k]
        if any(old[str(h["id"])] != new[str(h["id"])] for h in some):
            table(f"  {k[0]}, {k[1]}: f36bc56a74 to new", some, old, new, three)
            table(f"  {k[0]}, {k[1]}: main to new", some, main, new, three)
    print("##### still off the law with the new commit", flush=True)
    c = collections.Counter()
    seen = {}
    for h in judged + limit:
        gap, parts = distance(h, new, three)
        if gap >= 1:
            key = h["kind"], h["state"], tuple(sorted(p.split(" ")[0] + " " + p.split(", ")[-1].split(" ")[0] for p in parts))
            c[key] += 1
            seen.setdefault(key, (words(h), parts, distance(h, main, three)[1]))
    for k, v in c.most_common(60):
        print(v, *k, "e.g.", *seen[k], sep=" | ", flush=True)
    print("##### older statuses: nothing may move", flush=True)
    older = [h for h in homes if h["kind"] == "older status"]
    moved = [h for h in older if not main[str(h["id"])] == old[str(h["id"])] == new[str(h["id"])]]
    bad |= bool(moved)
    print(len(older), "homes,", len(moved), "move", [(words(h), main[str(h["id"])], new[str(h["id"])]) for h in moved[:3]], flush=True)
    print("##### who moves from f36bc56a74 to new", flush=True)
    moved = [h for h in homes if old[str(h["id"])] != new[str(h["id"])]]
    print(len(moved), collections.Counter((h["kind"], h["state"]) for h in moved).most_common(80), flush=True)
    outside = [h for h in moved if h["kind"] not in ("named",) and not any(p[K.STATUS] == "ASYLUM_APPLICANT" and not K.lawful(p)[0] for p in h["people"].values()) and not (h["state"] == "NY" and any(p["age"] >= 65 for p in h["people"].values()))]
    bad |= bool(outside)
    print("moved without an applicant who isn't lawfully present or a New Yorker of 65:", len(outside), [words(h) for h in outside[:5]], flush=True)
    print("##### applicants who aren't lawfully present, in the states that cover undocumented residents: the same as the undocumented twin on main?", flush=True)
    for st in ("CA", "NY", "MA", "VT", "WA", "CO", "OR", "DC", "IL"):
        some = [h for h in homes if h["state"] == st and h["kind"] != "older status" and all(p[K.STATUS] == "CITIZEN" or (p[K.STATUS] == "ASYLUM_APPLICANT" and not any(K.lawful(p))) for p in h["people"].values()) and any(p[K.STATUS] != "CITIZEN" for p in h["people"].values())]
        for t, r in (("f36bc56a74", old), ("new", new)):
            other = [h for h in some if any(r[str(h["id"])]["people"][p] != main[str(h["id"])]["people"][p] for p in h["people"]) or abs(r[str(h["id"])]["aca_ptc"] - main[str(h["id"])]["aca_ptc"]) > 0.01 or any(abs(r[str(h["id"])][n] - main[str(h["id"])][n]) > 0.01 for n in ("co_omnisalud", "wa_cascade_care_savings", "snap", "healthcare_benefit_value", "household_net_income"))]
            print(f"  {st} {t}: {len(some)} homes, {len(other)} differ", [(words(h), {n: (main[str(h['id'])]["people"][p][n], v) for p in h["people"] for n, v in r[str(h["id"])]["people"][p].items() if v != main[str(h["id"])]["people"][p][n]}, main[str(h["id"])]["household_net_income"], r[str(h["id"])]["household_net_income"]) for h in other[:2]] if t == "new" else "", flush=True)
    print("##### does another home, a default or a run alone change a result?", flush=True)
    for title, one, two in (("main, another home before it", main, runs["main pairs"]), ("f36bc56a74, another home before it", old, runs["old pairs"]), ("new, another home before it", new, runs["new pairs"]), ("new, defaults entered", new, runs["new defaults"]), ("new, alone in a run", new, runs["new single"])):
        moved = [h for h in homes if str(h["id"]) in two and one[str(h["id"])] != two[str(h["id"])]]
        print(f"{title}: {len(two)} homes, {len(moved)} differ", dict(collections.Counter(h["kind"] for h in moved)), flush=True)
        for h in moved[:6]:
            print("   ", words(h), one[str(h["id"])], two[str(h["id"])], flush=True)
        bad |= title.startswith("new") and bool(moved)
    return bad
