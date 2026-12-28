"""Main, the change and the law for each home; prints the counts, everybody who ends further, and the homes with a name."""
import collections

NEAR = {"ky_ccap": 0.02, "il_ccap": 0.02, "il_ccap_copay": 0.02, "il_fpp_income_level": 1e-4, "il_fpp_income_eligible": 0.5}
FIRST = {"KY child care": "ky_ccap", "IL child care": "il_ccap", "IL family planning": "il_fpp_income_level"}


def many(v):
    return v if isinstance(v, list) else [v]


def off(a, b):
    return sum(abs(float(x) - float(y)) for x, y in zip(many(a), many(b), strict=True))


def text(v):
    return "/".join(f"{float(x):.4f}" if abs(float(x)) < 50 and float(x) % 1 else f"{float(x):,.2f}" for x in many(v))


def entered(h):
    words = []
    for name, p in h["people"].items():
        marks = [k.replace("ky_ccap_child_", "").replace("il_ccap_", "") for k, v in p.items() if (v is True or isinstance(v, dict)) and k != "is_in_k12_school"]
        rest = {"employment_income": "wages", "childcare_attending_days_per_month": "days", "pre_subsidy_childcare_expenses": "charge", "qualified_medicaid_waiver_payments": "pay",
                "tax_exempt_interest_income": "interest", "social_security_disability": "benefits", "traditional_401k_contributions": "pretax", "childcare_hours_per_day": "hours"}
        words.append(f"{name} {p['age']} " + " ".join([f"{short} {p[k]:.0f}" for k, short in rest.items() if k in p] + marks))
    return "; ".join(words) + (f" | bill {h['bill']:.0f}" if h["bill"] is not None else "") + (f" | {h['county'][:5]}" if h["state"] == "KY" else "")


def show(homes, runs):
    main, now, filled, alone = (runs[n]["found"] for n in ("main", "now", "defaults", "alone"))
    wrong = False
    print("##### runs by the calculated variables that the homes enter")
    for key, n in runs["now"]["groups"]:
        print(n, "homes:", key)
    print("##### homes with a name: main / now / by law")
    for h in homes:
        if h["kind"] == "random":
            continue
        i = str(h["id"])
        for var in h["law"]:
            m, n, law = main[i][var], now[i][var], h["law"][var]
            end = "right" if off(n, law) <= NEAR[var] else "OFF"
            print(f"{h['program'][:2]} | {h['kind']} | {var} | {text(m)} | {text(n)} | {text(law)} | {end}")
    print("##### made-up homes")
    further, groups, partly = [], collections.defaultdict(collections.Counter), collections.defaultdict(list)
    for h in homes:
        if h["kind"] != "random":
            continue
        i = str(h["id"])
        for var in h["law"]:
            m, n, law = main[i][var], now[i][var], h["law"][var]
            c = groups[(h["program"], var, "all")], groups[(h["program"], var, h["note"])]
            a, b = off(m, law), off(n, law)
            for g in c:
                g["homes"] += 1
                g["right on main"] += a <= NEAR[var]
                g["right now"] += b <= NEAR[var]
                if off(m, n) > NEAR[var] / 2:
                    g["move"] += 1
                    side = "nearer" if b < a - NEAR[var] / 2 else "further" if b > a + NEAR[var] / 2 else "as far"
                    g[side] += 1
                    g[side + ", amount"] += abs(b - a)
                    g["right on main, wrong now"] += a <= NEAR[var] < b
                    g["move and right now"] += b <= NEAR[var]
                    if side == "nearer" and b > NEAR[var] and g is c[0]:
                        partly[var].append(f"{h['program']} | {text(m)} | {text(n)} | {text(law)} | {entered(h)}")
                    if side != "nearer" and g is c[0]:
                        further.append((a - b, h, var, m, n, law, side))
    for key in sorted(groups):
        print(" | ".join(key), {k: round(v, 2) for k, v in groups[key].items()})
    print("##### homes that end further or as far:", len(further))
    for gap, h, var, m, n, law, side in sorted(further, key=lambda row: row[0])[:120]:
        print(f"{side} {gap:.2f} | {h['program']} | {var} | {text(m)} | {text(n)} | {text(law)} | {entered(h)}")
    print("##### homes that move nearer and still aren't right")
    for var, rows in sorted(partly.items()):
        print(var, len(rows))
        print("\n".join(rows[:15]))
    print("##### homes that don't move and are off the law (older gaps or a fact that nobody entered)")
    rest = collections.Counter()
    shown = collections.defaultdict(list)
    for h in homes:
        if h["kind"] != "random":
            continue
        i, var = str(h["id"]), FIRST[h["program"]]
        if off(now[i][var], h["law"][var]) > NEAR[var] and off(main[i][var], now[i][var]) <= NEAR[var] / 2:
            rest[(h["program"], h["note"])] += 1
            shown[h["program"]].append(f"{h['program']} | {text(now[i][var])} | {text(h['law'][var])} | {entered(h)}")
    print(dict(rest))
    for rows in shown.values():
        print("\n".join(rows[:12]))
    for label, other in (("every default entered", filled), ("alone in a run", alone)):
        moved = [(h, var) for h in homes for var in h["law"] if str(h["id"]) in other and off(other[str(h["id"])][var], now[str(h["id"])][var]) > NEAR[var] / 2]
        print(f"##### {label}: {len(other)} homes, {len(moved)} results differ from the same home in the common run")
        for h, var in moved[:20]:
            print(var, text(now[str(h["id"])][var]), text(other[str(h["id"])][var]), h["kind"], entered(h))
        wrong |= bool(moved)
    return wrong
