"""nets.py, on a GitHub runner: two questions that the drawn homes of past.py leave open.
1. Known stops that need a special home: Wisconsin Works 1996 and 1997 with two entered facts (#11568), SSI 1985 with help entered for the months before (#13297).
2. Every amount of static.json that starts late: the rules that name it, asked before its start, with the inputs that those rules read entered. BASE, HEAD, TAG."""
import collections, json, os, pathlib, queue, random, re, sys, threading

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent)); sys.path.insert(1, str(HERE))
import past as P  # noqa: E402

C, H, bad, sign, say = P.C, P.H, P.bad, P.sign, P.say
OUT = pathlib.Path("out", os.environ.get("TAG", "nets")); OUT.mkdir(parents=True, exist_ok=True)
YEARS = (2006, 2008, 2010, 2012, 2014)


def ask(pair, homes, year, keys):
    return P.ask(pair, homes, year, keys)


def verdict(x, y):
    return "answers" if not bad(x) and not bad(y) else "both stop" if bad(x) and bad(y) else "NEW STOPS" if bad(y) else "old stopped"


def main():
    trees = {"old": "/w/base-tree", "new": "/w/head-tree"}
    C.fetch(trees["old"], P.BASE); C.fetch(trees["new"], P.HEAD)
    pairs = [(P.Child(trees["old"]), P.Child(trees["new"])) for _ in range(2)]
    for c in pairs[0]:
        c.ask(do="meta")
    A, B = (c.get() for c in pairs[0]); A, B = A["ok"], B["ok"]; M0, M1 = A["variables"], B["variables"]
    say("loaded", len(M0), len(M1))

    # ---- 1. known stops
    def person(age, **more):
        return dict(age=age, **more)
    def home(state, people, spouse=False, **given):
        return {"people": people, "tax_unit": [list(range(len(people)))], "marital_unit": [[0, 1]] + [[i] for i in range(2, len(people))] if spouse else [[i] for i in range(len(people))], "given": {"household": {"state_code": state}, **given}}
    known = []
    hours = dict(weekly_hours_worked_before_lsr=20.0)
    for year in (1996, 1997):
        keys = [f"{n}@{m:02d}" for n in ("wi_works_unsubsidized_hours", "wi_works_placement", "wi_works") for m in (1, 7, 12)]
        known += [("#11568 nothing entered", year, home("WI", [person(30, **hours), person(5)]), keys),
                  ("#11568 custody entered", year, home("WI", [person(30, wi_works_custodial_parent=True, **hours), person(5)]), keys),
                  ("#11568 custody and the federal child test entered", year, home("WI", [person(30, wi_works_custodial_parent=True, is_person_demographic_tanf_eligible=False, **hours), person(5, wi_works_custodial_parent=False, is_person_demographic_tanf_eligible=True)]), keys)]
    keys = [f"{n}@{m:02d}" for n in ("ssi", "ssi_in_kind_support_and_maintenance_monthly") for m in (1, 2, 3, 12)] + ["ssi_in_kind_support_month"]
    shelter, food = "ssi_receives_outside_shelter_support", "ssi_receives_food_from_others"
    for year in (1985, 1986):
        before = [f"{year - 1}-11", f"{year - 1}-12"]
        for what, entries in (("nothing", {}), ("shelter this year", {shelter: True}), ("food this year", {food: True}),
                              ("shelter this year and the two months before", {shelter: True, **{f"{shelter}@{b}": True for b in before}}),
                              ("shelter and food, with false for the months before", {shelter: True, food: True, **{f"{n}@{b}": False for n in (shelter, food) for b in before}})):
            for shape, people, spouse in (("single 70", [person(70, **entries)], False), ("disabled 40", [person(40, is_ssi_disabled=True, **entries)], False), ("couple 70", [person(70, **entries), person(68, **entries)], True)):
                known.append((f"#13297 {what}: {shape}", year, home("TX", [dict(p) for p in people], spouse), keys))
    told = []
    for what, year, h, ks in known:
        x, y = ask(pairs[0], [h], year, ks)
        got = collections.Counter(verdict(x[k], y[k]) for k in ks); errors = {sign(r[k])[:230] for r in (x, y) for k in ks if bad(r[k])}
        told.append(dict(what=what, year=year, got=dict(got), new=[k for k in ks if bad(y[k]) and not bad(x[k])], old=[k for k in ks if bad(x[k]) and not bad(y[k])], errors=sorted(errors)))
        say("KNOWN", year, what, dict(got), "| new stops:", " ".join(told[-1]["new"])[:200], "|", "; ".join(sorted(errors))[:420])

    # ---- 2. amounts that start late
    root = pathlib.Path(trees["new"])
    text = {f: (root / f).read_text(errors="replace") for f in {m["file"] for m in M1.values()} if f and (root / f).is_file()}
    helper = {}
    def whole(f, deep=2):
        """A rule's text with the helper modules that it imports."""
        t = text.get(f) or helper.get(f) or ""
        for module in set(re.findall(r"from (policyengine_us\.(?:variables|tools)[\w.]*\._\w+) import", t)) if deep else ():
            g = module.replace(".", "/") + ".py"
            if g not in helper and (root / g).is_file():
                helper[g] = (root / g).read_text(errors="replace")
            t += "\n" + (whole(g, deep - 1) if g in helper else "")
        return t
    full = {n: whole(m["file"]) for n, m in M1.items() if not m["input"]}
    words = {n: {w for w in re.findall(r"[\"']([a-z]\w+)[\"']", t) if w in M1 and w != n} for n, t in full.items()}
    callers = collections.defaultdict(set)
    for n, ws in words.items():
        for w in ws:
            callers[w].add(n)
    known_ = lambda n: n in M0 and n in M1 and M0[n]["entity"] == M1[n]["entity"]
    comparable = lambda n: known_(n) and M1[n]["type"] in ("bool", "int", "float", "Enum") and M0[n]["period"] == M1[n]["period"] and M1[n]["period"] in ("year", "month", "eternity")
    plain = lambda n: known_(n) and M0[n]["input"] and M1[n]["input"] and M1[n]["type"] in ("bool", "int", "float", "Enum") and M1[n]["entity"] != "marital_unit" and M1[n]["period"] != "day" and not H.SKIP.match(n)
    amounts = [r for r in json.loads(pathlib.Path(os.environ.get("STATIC") or HERE / "static.json").read_text()) if r["late"]]
    ask_for, rules_of = {}, {}
    for r in amounts:
        folder, leaf = r["amount"].split(".")[-2:]; state = re.search(r"\.states\.([a-z]{2})\.", r["amount"]); s = state and state[1].upper()
        near = [n for n, t in full.items() if re.search(rf"\b{re.escape(leaf)}\b", t) and re.search(rf"\b{re.escape(folder)}\b", t) and (not s or n[:2].upper() == s and n[2:3] == "_" or f"/states/{s.lower()}/" in M1[n]["file"])]
        use = [n for n in near if comparable(n)]
        for n in near:  # a rule that only the new version has is asked through the rules that use it
            if not comparable(n):
                use += [c for c in callers[n] if comparable(c)] or [d for c in callers[n] for d in callers[c] if comparable(d)]
        rules_of[r["amount"]] = sorted(set(use))[:12]
        for d in r["late"]:
            for y in YEARS:
                if f"{y}-12-31" < d or str(y) == d[:4]:
                    for n in rules_of[r["amount"]]:
                        ask_for[n, y] = s
    say(len(amounts), "amounts;", len({n for n, _ in ask_for}), "rules,", len(ask_for), "questions;", sum(not v for v in rules_of.values()), "amounts that no rule names")
    todo = queue.Queue(); found, example, lock = {}, {}, threading.Lock()
    for q in sorted(ask_for, key=lambda q: (q[1], q[0])):
        todo.put(q)

    def homes_for(n, y, s):
        r = random.Random(f"nets {n} {y}"); direct = [w for w in words[n] if w in M1]
        mine = sorted({w for w in direct if plain(w)} | {w for d in direct if d in words for w in words[d] if plain(w) and (w[2:3] != "_" or w[:2].upper() not in H.STATES or w[:2].upper() == s)})
        out = []
        for i, shape in enumerate(["single_parent", "couple_kids", "single_elder", "couple_kids", "single_parent", "three_gen", "grown_child", "single"]):
            h, _ = H.build(r, s or r.choice(H.STATES), shape, 1 if i in (0, 1) else 0.5)
            for name in r.sample(mine, min(len(mine), [0, 2, 3, 5, 8, 8, 5, 5][i])):
                H.put(r, h, name, M1[name], 0.6)
            out.append(C.settle(h, M1))
        return out

    def work(pair):
        while True:
            try:
                n, y = todo.get_nowait()
            except queue.Empty:
                return
            keys = [f"{n}@{m}" for m in ("01", "07", "12")] if M1[n]["period"] == "month" else [n]
            try:
                homes = homes_for(n, y, ask_for[n, y]); x, z = ask(pair, homes, y, keys); got = collections.Counter(); errors = {}
                if all(not bad(x[k]) and not bad(z[k]) for k in keys):
                    got["answers"] = len(homes)
                else:  # one home's stop is everybody's: each by itself
                    for h in homes:
                        a, b = ask(pair, [h], y, keys); kinds = {verdict(a[k], b[k]) for k in keys}
                        kind = next(v for v in ("NEW STOPS", "old stopped", "both stop", "answers") if v in kinds); got[kind] += 1
                        if kind != "answers":
                            k = next(k for k in keys if verdict(a[k], b[k]) == kind); errors.setdefault(kind, sign(b[k] if bad(b[k]) else a[k])[:300])
                            if kind == "NEW STOPS":
                                example.setdefault((n, y), dict(key=k, home=h))
                with lock:
                    found[n, y] = (dict(got), errors)
            except Exception as error:
                with lock:
                    found[n, y] = ({"failure of the check": 1}, {"failure": f"{type(error).__name__} {str(error)[:200]}"})
    threads = [threading.Thread(target=work, args=(p,)) for p in pairs]
    [t.start() for t in threads]; [t.join() for t in threads]
    rows, tally = [], collections.Counter()
    for r in amounts:
        name = r["amount"]; short = re.escape(name.rsplit(".", 1)[0]) + r"(\.|\[)" + re.escape(name.rsplit(".", 1)[1]) + r"\b"
        seen = {f"{n} {y}": found[n, y] for n in rules_of[name] for y in YEARS if (n, y) in found}
        kinds = collections.Counter(); hit = set()
        for got, errors in seen.values():
            kinds.update(got); hit |= {k for k, t in errors.items() if re.search(short, t)}
        label = "no rule names it" if not rules_of[name] else "starts too early to matter" if not seen else "NEW STOPS here" if "NEW STOPS" in hit else "both stop here" if "both stop" in hit else "never raised"
        tally[label] += 1; rows.append(dict(amount=name, late=sorted(r["late"]), label=label, kinds=dict(kinds), rules=rules_of[name]))
    say("AMOUNTS", dict(tally))
    stops = collections.defaultdict(set)
    for (n, y), (got, errors) in found.items():
        if "NEW STOPS" in errors:
            stops[errors["NEW STOPS"]].add((n, y))
    for t, who in sorted(stops.items(), key=lambda kv: -len(kv[1])):
        say("NEW STOP", len(who), "questions:", t[:260], "|", " ".join(sorted({n for n, _ in who}))[:200], "|", sorted({y for _, y in who}))
    say("failures of the check", sum("failure" in e for _, e in found.values()))
    (OUT / "nets.json").write_text(json.dumps(dict(base=P.BASE, head=P.HEAD, known=told, amounts=rows, questions=[[n, y, g, e] for (n, y), (g, e) in sorted(found.items())], examples=[dict(rule=n, year=y, **v) for (n, y), v in sorted(example.items())][:60]), separators=(",", ":")))


if __name__ == "__main__":
    main()
