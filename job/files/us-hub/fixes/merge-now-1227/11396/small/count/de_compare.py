"""Main, the commit before the repairs and the new one against the law, by kind of home."""
import collections

NEAR = 0.5
off = lambda x, y: isinstance(x, str) or isinstance(y, str) or abs(x - y) > NEAR


def step(rows):
    """rows: (law, before, after). A stop counts as further than any amount."""
    c, big = collections.Counter(homes=0, move=0, nearer=0, further=0), {"nearer": 0.0, "further": 0.0}
    far = lambda v, right: 1e9 if isinstance(v, str) else abs(v - right)
    for right, x, y in rows:
        c["homes"] += 1
        c["right before"] += not off(x, right)
        c["right after"] += not off(y, right)
        c["stop before"] += isinstance(x, str)
        c["stop after"] += isinstance(y, str)
        if x == y:
            continue
        c["move"] += 1
        gain = far(x, right) - far(y, right)
        side = "nearer" if gain > NEAR else "further" if gain < -NEAR else "as far"
        c[side] += 1
        if side in big and abs(gain) < 1e8:
            big[side] = max(big[side], abs(gain))
    return ", ".join(f"{k} {v:,}" for k, v in c.items()) + f", largest nearer {big['nearer']:,.0f}, largest further {big['further']:,.0f}"


def show(K, got):
    homes, bad = K.all_homes(), False
    main, old, new = (got[f"{t} homes"] for t in ("main", "old", "new"))
    rest = {t: got[f"{t} rest"] for t in ("main", "old", "new")}
    kinds = collections.defaultdict(list)
    for h in homes:
        kinds["ALL"].append(h)
        kinds[h["kind"]].append(h)
    for kind, rows in kinds.items():
        print("#####", kind)
        for text, x, y in (("main to new", main, new), ("main to 9949403313", main, old), ("9949403313 to new", old, new)):
            print("  ", text, "|", step([(h["law"], x[f"{h['id']}|alone"], y[f"{h['id']}|alone"]) for h in rows]))
    shown = 0
    for text, x in (("main", main), ("9949403313", old)):
        for h in homes:
            a, b = x[f"{h['id']}|alone"], new[f"{h['id']}|alone"]
            if not isinstance(a, str) and (isinstance(b, str) or abs(b - h["law"]) > abs(a - h["law"]) + NEAR) and shown < 60:
                shown += 1
                print("FURTHER than", text, "|", h["kind"], h["year"], "before", a, "new", b, "law", h["law"], "|", h["text"][:700])
    wrong = [h for h in homes if off(new[f"{h['id']}|alone"], h["law"])]
    print("##### new not at the law:", len(wrong), collections.Counter(h["kind"] for h in wrong))
    for h in wrong[:25]:
        print("not lawful |", h["kind"], h["year"], "main", main[f"{h['id']}|alone"], "old", old[f"{h['id']}|alone"], "new", new[f"{h['id']}|alone"], "law", h["law"], "|", h["text"][:500])
    print("##### another family before the home")
    for name in K.NEIGHBOURS:
        side = {t: {h["id"]: v[f"{h['id']}|{name}"] for h in homes} for t, v in (("main", main), ("old", old), ("new", new))}
        moved = {t: {h["id"] for h in homes if side[t][h["id"]] != v[f"{h['id']}|alone"]} for t, v in (("main", main), ("old", old), ("new", new))}
        print("  ", name, "| results that change:", {t: len(v) for t, v in moved.items()}, "| new, not on main:", len(moved["new"] - moved["main"]), "| new, not at 9949403313:", len(moved["new"] - moved["old"]))
        for text, x in (("main to new", "main"), ("9949403313 to new", "old")):
            line = step([(h["law"], side[x][h["id"]], side["new"][h["id"]]) for h in homes])
            print("     beside it,", text, "|", line)
            bad |= text == "main to new" and " further 0," not in line
        for h in [h for h in homes if h["id"] in moved["new"] - moved["old"]][:6]:
            print("     changes only now |", h["kind"], h["year"], "alone", new[f"{h['id']}|alone"], "with", side["new"][h["id"]], "main with", side["main"][h["id"]], "law", h["law"], "|", h["text"][:400])
    stops = [(k, v) for g in (new, rest["new"]) for k, v in g.items() if "STOP" in str(v) and not k.startswith("countable")]
    print("##### stops with the new commit:", len(stops), stops[:5])
    bad |= bool(stops)
    print("##### stops with 9949403313:", sum("STOP" in str(v) for v in old.values()), "of", len(old), "| with main:", sum("STOP" in str(v) for v in main.values()))
    for t in ("main", "old", "new"):
        v, g = rest[t], got[f"{t} homes"]
        single = [k for k in v if k.endswith("|single")]
        default = [k for k in v if k.endswith("|default")]
        print("#####", t, "| one home for each run:", len(single), "differ", sum(v[k] != g[k.replace("single", "alone")] for k in single), "| website default for reported receipt:", len(default), "differ", sum(v[k] != v[k.replace("default", "single")] for k in default), "| branch differs", sum(v[k] != v[k.replace("branch", "named")] for k in v if k.startswith("branch")))
        if t == "new":
            for k in single:
                if v[k] != g[k.replace("single", "alone")]:
                    h = homes[int(k.split("|")[0])]
                    print("     one home for each run |", h["kind"], h["year"], "shared", g[k.replace("single", "alone")], "own run", v[k], "main own run", rest["main"][k], "old own run", rest["old"][k], "law", h["law"], "|", h["text"][:300])
        entries = {k: x for k, x in v.items() if k.startswith("entry ")}
        print("     one month entered from 2005 to 2012, $500 in 2026:", collections.Counter(str(x)[:60] for x in entries.values()), "| last stop", max((k for k, x in entries.items() if "STOP" in str(x)), default=None))
        for k in v:
            if k.startswith("countable"):
                print("    ", k, v[k])
    print("##### homes with a name: main, 9949403313, new, law")
    for i, (text, _, expected) in enumerate(K.named()):
        m, o, n = (rest[t][f"named {i}"] for t in ("main", "old", "new"))
        line = f"{text} | main {m} | before {[str(x)[:40] for x in o]} | new {n}"
        if expected:
            line += f" | expected: main {expected[0]}, before {expected[1]}, law {expected[2]}"
            same = lambda got_, want: "STOP" in str(got_) if want == "stop" else all(not off(x, y) for x, y in zip(got_, want))
            line += f" | main as expected {same(m, expected[0])}, before as expected {same(o, expected[1])}, new at the law {same(n, expected[2])}"
        print("  ", line)
    return bad
