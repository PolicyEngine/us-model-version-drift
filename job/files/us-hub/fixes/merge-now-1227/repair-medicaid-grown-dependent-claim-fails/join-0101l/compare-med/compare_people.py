"""Copy of compare_remote.py that keeps one amount for each person. On a GitHub runner: the same invented homes at main and at main with a change joined, alone, in groups and all together.
PROBEDIR holds: base (a main commit on GitHub), head (the change), change.patch and tree.txt (main -> main with the change joined), homes.json.
homes.json: {"homes":[{"id":"K1","kind":"text","group":"named" or "random","situation":{people, marital_units, tax_units, ...},"want":[["variable","2026"],...],"law":{"variable|2026":amount},"also":[["variable","2026"],...],"beside":"K2"}]}
A home without "law" is only compared (MOVED or SAME). Every home names all its units itself. Writes $OUT."""
import collections, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); W = pathlib.Path("/w/compare"); W.mkdir(exist_ok=True)
word = lambda n: (F / n).read_text().split()[0]
UNITS = ("marital_units", "tax_units", "spm_units", "families", "households")


def rename(home, tag):
    s = home["situation"]; names = {p: f"{tag}_{p}" for p in s["people"]}
    ids = ("parent_1_id", "parent_2_id", "person_id")
    out = {"people": {names[p]: v for p, v in s["people"].items()}}
    for k in s:
        if k != "people":
            out[k] = {f"{tag}_{u}": {a: ([names[m] for m in b] if a == "members" else b) for a, b in v.items()} for u, v in s[k].items()}
    return out, names


def shift(home, by):
    """person_id and the parents' ids stay apart when several homes stand together."""
    s = json.loads(json.dumps(home)); 
    for p in s["situation"]["people"].values():
        for k in ("parent_1_id", "parent_2_id", "person_id"):
            if k in p: p[k] = {t: (x + by if isinstance(x, (int, float)) and x > 0 else x) for t, x in p[k].items()}
    return s


def signature(home):
    s = home["situation"]; keys = set()
    for k, v in s.items():
        for u in v.values():
            for name, value in u.items():
                if name != "members": keys |= {(k, name, t) for t in (value if isinstance(value, dict) else {"": 0})}
    return json.dumps(sorted(keys))


def child(tree, out):
    sys.path[:0] = [CORE, tree]
    import numpy as np
    from policyengine_us import Simulation
    homes = json.loads((F / "homes.json").read_text())["homes"]
    if tree.endswith("/main"):   # an input that only the change brings: main can't take it, so it is left out there and named; with the change an unknown name stops the home
        from policyengine_us import CountryTaxBenefitSystem
        known = set(CountryTaxBenefitSystem().variables) | {"members"}; gone = collections.Counter()
        for h in homes:
            for units in h["situation"].values():
                for u in units.values():
                    for name in [x for x in u if x not in known]: gone[name] += 1; del u[name]
        print("ENTRIES THAT MAIN DOESN'T KNOW, left out there:", dict(gone) or "none", flush=True)
    byid = {h["id"]: h for h in homes}; res = {}; t0 = time.time(); limit = float(os.environ.get("CHILD_SECONDS", "4800"))

    def together(group, mode, only=None):
        """Amounts of the wanted variables, summed over each home's own people or units; {id: {var|period: amount}}."""
        S = collections.defaultdict(dict); own = {}; at = 1
        for i, h in enumerate(group):
            h2 = shift(h, at) if len(group) > 1 else h; at += 1000
            s, names = rename(h2, f"h{i}"); own[h["id"]] = i
            for k, v in s.items(): S[k].update(v)
        order = {k: {} for k in S}
        for k in S:
            for j, name in enumerate(S[k]): order[k].setdefault(int(name[1:].split("_")[0]), []).append(j)
        try: sim = Simulation(situation=dict(S))
        except Exception as e: return {h["id"]: {"STOP": f"{type(e).__name__}: {str(e)[:200]}"} for h in group}
        wants = sorted({tuple(w) for h in group for w in h["want"] + h.get("also", [])}); value = {}
        for v, p in wants:
            try:
                var = sim.tax_benefit_system.variables[v]; x = sim.calculate(v, p); x = x.decode_to_str() if hasattr(x, "decode_to_str") else np.asarray(x); value[v, p] = (var.entity.plural, x)
            except Exception as e: value[v, p] = ("STOP", f"{type(e).__name__}: {str(e)[:200]}")
        R = {}
        for h in group:
            if only and h["id"] not in only: continue
            r = {}
            for v, p in map(tuple, h["want"] + h.get("also", [])):
                k, x = value[v, p]
                if k == "STOP": r[f"{v}|{p}"] = "STOP " + x; continue
                rows = [x[j] for j in order[k][own[h["id"]]]]
                if k == "people":   # one amount for each person, so that two errors can't hide each other
                    for name, one in zip(h["situation"]["people"], rows): r[f"{v}|{p}|{name}"] = float(one) if not isinstance(one, str) else str(one)
                    continue
                r[f"{v}|{p}"] = float(sum(float(y) for y in rows)) if not isinstance(rows[0], str) and np.asarray(rows).dtype.kind in "biuf" else [str(y) for y in rows]
            R[h["id"]] = r
        return R

    def put(mode, R):
        for i, r in R.items(): res.setdefault(i, {})[mode] = r
    named = [h for h in homes if h.get("group") != "random"]
    for h in named:
        put("alone", together([h], "alone"))
        if h.get("beside"): put("beside", together([h, byid[h["beside"]]], "beside", {h["id"]})); put("after", together([byid[h["beside"]], h], "after", {h["id"]}))
        if time.time() - t0 > limit: print("TIME ran out in the named homes at", h["id"], flush=True); break
    G = collections.defaultdict(list)
    for h in homes:
        if h.get("group") == "random": G[signature(h)].append(h)
    print(tree, len(named), "named homes in", round(time.time() - t0), "s;", sum(map(len, G.values())), "random homes in", len(G), "groups with equal entries", flush=True)
    for g in sorted(G.values(), key=len, reverse=True):   # homes with exactly the same entries can't disturb each other, so a group gives what each home gives alone
        if time.time() - t0 > limit: print("TIME ran out in the random homes", flush=True); break
        put("alone", together(g, "group"))
    sound = [h for h in homes if "STOP" not in res.get(h["id"], {}).get("alone", {"STOP": 1})]   # one home that doesn't load would stop all the others
    if time.time() - t0 < limit and sound: put("all", together(sound, "all")); print(tree, "all together:", len(sound), "of", len(homes), "homes", flush=True)
    json.dump(res, open(out, "w")); print(tree, "done after", round(time.time() - t0), "s", flush=True)


def judge(homes, A, B):
    """Per home and mode: STOPS, NEARER, FURTHER, SAME, MOVED against the law; yearly distances summed over the wanted amounts."""
    rows = []
    for h in homes:
        for mode in ("alone", "beside", "after", "all"):
            a, b = A.get(h["id"], {}).get(mode), B.get(h["id"], {}).get(mode)
            if a is None and b is None: continue
            keys = sorted(h.get("law") or [k for k in (b or a) if k.startswith(tuple("|".join(w) for w in h["want"]))]); bad = lambda r: r is None or "STOP" in r or any(isinstance(x, str) and x.startswith("STOP") for x in r.values()) or any(k not in r for k in keys)
            row = dict(id=h["id"], kind=h.get("kind", ""), group=h.get("group", "named"), mode=mode, main=a, now=b, law=h.get("law"))
            if bad(b) or bad(a): row["verdict"] = "STOPS NOW" if bad(b) and not bad(a) else "NO LONGER STOPS" if bad(a) and not bad(b) else "STOPS ON BOTH"
            elif h.get("law") is None: row["verdict"] = "SAME" if all(a[k] == b[k] or (isinstance(a[k], float) and abs(a[k] - b[k]) < .005) for k in keys) else "MOVED, NO LAW GIVEN"
            else:
                far = lambda r: sum((abs(r[k] - h["law"][k]) if isinstance(r[k], (int, float)) else float(r[k] != h["law"][k])) for k in keys if k in h["law"]); da, db = far(a), far(b); tol = h.get("tolerance", .5)
                row.update(main_off=round(da, 2), now_off=round(db, 2)); row["verdict"] = ("NEARER" if db < da - tol else "FURTHER" if db > da + tol else "SAME") + (", RIGHT NOW" if db <= tol else ", STILL OFF")
            rows.append(row)
    return rows


def report(homes, rows):
    short = lambda r: "nothing" if r is None else ", ".join(f"{k.split('|')[0][:12]} {k.split('|')[-1]} {x:,.0f}" if isinstance(x, float) else f"{k.split('|')[0]} {x}" for k, x in r.items() if k.startswith(("is_medicaid_eligible", "medicaid_household_size", "STOP")) or not isinstance(x, float))[:420]
    for g in ("named", "random"):
        for mode in ("alone", "beside", "after", "all"):
            c = collections.Counter(r["verdict"] for r in rows if (r["group"] == "random") == (g == "random") and r["mode"] == mode)
            if c: print("COUNT", g, mode, dict(c))
    print("\n##### Named homes"); 
    for r in rows:
        if r["group"] != "random" and (r["mode"] == "alone" or r["verdict"].split(",")[0] in ("FURTHER", "STOPS NOW")): print(r["id"], "|", r["mode"], "|", r["kind"][:150], "| main", short(r["main"]), "| now", short(r["now"]), "| law", r["law"], "|", r["verdict"])
    print("\n##### Random homes: the fifteen furthest and fifteen nearest, alone")
    R = [r for r in rows if r["group"] == "random" and r["mode"] == "alone" and "main_off" in r]
    for r in sorted(R, key=lambda r: r["main_off"] - r["now_off"])[:15] + sorted(R, key=lambda r: r["now_off"] - r["main_off"])[:15]:
        if abs(r["main_off"] - r["now_off"]) > .5: print(r["id"], "|", r["kind"][:110], "| main", short(r["main"]), "| now", short(r["now"]), "| law", r["law"], "|", r["verdict"])
    one = {(r["id"], r["mode"]): r for r in rows}; print("\n##### Right alone and different beside other homes, only with the change")
    n = 0
    for (i, mode), r in one.items():
        a = one.get((i, "alone"))
        if mode == "alone" or not a or not r["now"] or not a["now"] or not a["main"] or not r["main"]: continue
        d = lambda x, y: any(isinstance(x.get(k), float) and isinstance(y.get(k), float) and abs(x[k] - y[k]) > .5 for k in x)
        if d(r["now"], a["now"]) and not d(r["main"], a["main"]):
            n += 1
            if n <= 15: print(i, mode, "| now alone", short(a["now"]), "| now", short(r["now"]), "| main in both", short(a["main"]), "| law", r["law"])
    print(n, "homes and modes")


if __name__ == "__main__":
    if os.environ.get("CHILD"): child(*os.environ["CHILD"].split("|")); sys.exit()
    git = lambda tree, *a: subprocess.run(["git", "-C", str(tree), *a], check=True, capture_output=True, text=True).stdout.strip()
    homes = json.loads((F / "homes.json").read_text())["homes"]; assert len({h["id"] for h in homes}) == len(homes), "an id stands twice"
    data = {}
    for side in ("main", "now"):
        tree = W / side; tree.mkdir(exist_ok=True); git(tree, "init", "-q")
        if side == "main":
            for tried in range(3):
                if not subprocess.run(["git", "-C", str(tree), "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", word("base")]).returncode: break
                time.sleep(20)
        else: git(tree, "fetch", "-q", "--update-shallow", str(W / "main"), "HEAD")
        git(tree, "checkout", "-q", "FETCH_HEAD")
        if side == "now":
            git(tree, "apply", "--index", str(F / "change.patch")); have = git(tree, "write-tree"); print("tree", have, "is main with the change joined:", have == word("tree.txt"), flush=True)
            if have != word("tree.txt"): sys.exit("another tree")
        r = subprocess.run([sys.executable, "-B", str(pathlib.Path(__file__).resolve())], env={**os.environ, "CHILD": f"{tree}|{W}/{side}.json", "PYTHONPATH": os.pathsep.join([CORE, str(tree)])})
        if r.returncode: sys.exit(f"{side} stopped: {r.returncode}")
        data[side] = json.load(open(W / f"{side}.json"))
    rows = judge(homes, data["main"], data["now"]); print("\nMAIN", word("base"), "CHANGE", word("head")); report(homes, rows)
    out = pathlib.Path(os.environ["OUT"]); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(dict(main=word("base"), head=word("head"), rows=rows), separators=(",", ":"))); print("COMPARE DONE", len(rows), "rows")
