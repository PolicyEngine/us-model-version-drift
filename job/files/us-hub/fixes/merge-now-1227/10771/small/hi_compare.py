"""main, the earlier commit and the new commit against the hand rule: counts, everybody who ends further, whether another home or a stored default changes a result."""
import collections

import hi_homes as K


def words(h):
    return f"#{h['id']} {h['year']} {h['state']}, last year {h['last_state']} ({h['form']}): " + "; ".join(f"${w['pay']:,} {w['weeks']} weeks {w['hours']} hours, last year {w['last']}" + (f", {w['covered']}" if w["covered"] else "") for w in h["workers"])


def show(runs):
    homes, bad = K.all_homes(), []
    get = lambda t, m, h: runs[f"{t} {'alone' if m == 'alone' else 'beside'}"][str(h["id"])].get(m)
    for t in ("main", "old", "new"):
        stops = [v for m in ("alone", "beside") for r in runs[f"{t} {m}"].values() for v in r.values() if isinstance(v, str)]
        print(f"stops {t}: {len(stops)}", stops[:3])
        if stops:
            bad.append(f"stops {t}")
    for m in ("alone", "beside", "after"):
        some = [h for h in homes if get("new", m, h) is not None]
        for before in ("main", "old"):
            near, far, kinds = [], [], collections.Counter()
            for h in some:
                a, b, lawful = get(before, m, h), get("new", m, h), K.law(h)
                if isinstance(a, str) or isinstance(b, str):
                    continue
                gain = abs(a - lawful) - abs(b - lawful)
                if abs(gain) > 0.02:
                    (near if gain > 0 else far).append((abs(gain), h, a, b, lawful))
                    kinds[h["kind"], "nearer" if gain > 0 else "further"] += 1
            print(f"COUNT {m}: {before} -> new, {len(some)} homes: nearer {len(near)}, largest ${max((x[0] for x in near), default=0):,.2f}, together ${sum(x[0] for x in near):,.2f} | further {len(far)}, largest ${max((x[0] for x in far), default=0):,.2f}, together ${sum(x[0] for x in far):,.2f}")
            for k, n in sorted(kinds.items()):
                print("     ", n, *k)
            for gap, h, a, b, lawful in sorted(far, key=lambda x: -x[0])[:40]:
                print(f"   further ${gap:.2f} | {h['kind']} | {words(h)} | before {a:.2f}, now {b:.2f}, by law {lawful:.2f}")
            if m == "beside" and before == "old":
                for gap, h, a, b, lawful in sorted(near, key=lambda x: -x[0])[:12]:
                    print(f"   nearer ${gap:.2f} | {h['kind']} | {words(h)} | before {a:.2f}, now {b:.2f}, by law {lawful:.2f}")
        for t in ("main", "old", "new"):
            off = [h for h in some if not isinstance(get(t, m, h), str) and abs(get(t, m, h) - K.law(h)) > 0.02]
            print(f"   off the hand rule, {m}, {t}: {len(off)}", dict(collections.Counter(h["kind"] for h in off)))
    for t in ("main", "old", "new"):
        moved = [(h, m) for h in homes for m in ("beside", "after") if get(t, m, h) is not None and get(t, m, h) != get(t, "alone", h)]
        print(f"ANOTHER HOME CHANGES A RESULT, {t}: {len(moved)}", dict(collections.Counter(h["kind"] for h, _ in moved)))
        for h, m in moved[:6]:
            print("     ", m, words(h), get(t, "alone", h), "->", get(t, m, h))
        if t == "new":  # blank weeks of this year: the engine carries last year's forward, on main too
            others = [(h, m) for h, m in moved if get("main", m, h) != get(t, m, h) or not any(w["last"] and w["weeks"] is None for w in h["workers"])]
            print(f"   of these not this year's blank weeks, or not as main: {len(others)}", *(f"{m} {words(h)} {get(t, 'alone', h)} -> {get(t, m, h)}; main {get('main', 'alone', h)} -> {get('main', m, h)}" for h, m in others[:40]), sep="\n      ")
            if others:
                bad.append("another home changes a result")
    for m in ("alone", "beside"):
        filled = [(h, r) for h in homes for r in [runs[f"new {m}"][str(h["id"])]] if "defaults" in r]
        differ = [f"{words(h)} {r[m]} -> {r['defaults']}" for h, r in filled if r["defaults"] != r[m] and not any(w["last"] and w["weeks"] is None for w in h["workers"])]
        print(f"STORED DEFAULTS, {m}: {len(filled)} homes, {len(differ)} differ", *differ[:6], sep="\n      ")
        if differ:
            bad.append(f"stored defaults {m}")
    nets = [n for n in runs["new named"] if n.startswith("NET")]
    moved = [n for n in nets if any({**runs["new named"][n], "state_was_entered": 0} != {**runs[f"{t} named"][n], "state_was_entered": 0} for t in ("main", "old"))]
    print(f"OTHER RESULTS of {len(nets)} pairs of homes: {len(moved)} pairs differ from main or the earlier commit", *(f"{n} {runs['main named'][n]} {runs['new named'][n]}" for n in moved[:6]), sep="\n      ")
    print("   for example", nets[0], runs["new named"][nets[0]])
    print("NAMED: main | e770e068eb | new")
    for name in (n for n in runs["new named"] if n not in nets):
        print("  ", name, "|", runs["main named"][name], "|", runs["old named"][name], "|", runs["new named"][name])
    print("COUNT RESULT:", "LOOK: " + ", ".join(bad) if bad else "nothing to look at", flush=True)
    return bad
