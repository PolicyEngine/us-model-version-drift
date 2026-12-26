"""On a GitHub runner: draws the homes, works out the grants with each version, compares them with the law and prints counts and at most 200 losers. Nothing else comes back."""
import collections, gzip, json, os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p); HERE = pathlib.Path(__file__).resolve().parent; D = pathlib.Path(os.environ["COUNTDIR"]); OLD = pathlib.Path(os.environ["OLDCOUNT"]); LAWS = pathlib.Path(os.environ["LAWS"])
sys.path[:0] = [str(HERE), str(OLD)]; TMP = pathlib.Path("/w/count-tmp"); TMP.mkdir(exist_ok=True); base = (D / "base").read_text().split()[0]; trees = {}
for name in ("main", "noage", "before", "now"):
    trees[name] = where = f"/w/own-{name}"; git = ["git", "-C", where]; subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run([*git, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", base]).returncode: break
        time.sleep(20)
    subprocess.run([*git, "checkout", "-q", "FETCH_HEAD"], check=True)
    if name != "main": subprocess.run([*git, "apply", str(D / f"{name}.patch")], check=True)
os.environ.pop("SET", None); import own_homes, sweep_homes_nj, new_homes; import law_own as own
SETS = dict(same=("main", "before", "now"), own=("main", "before", "now"), school=("main", "noage", "before", "now"), months=("main", "before", "now"), returns=("main", "before", "now"), yaml=("main", "before", "now"))
H = {}
for name in SETS:
    if name == "yaml": continue
    if name in ("same", "own", "school"):
        os.environ["SET"] = dict(same="same", own="", school="school")[name]; H[name] = own_homes.draw(int(os.environ.get("COUNT", "0")) if name == "same" else 0)
    else: H[name] = new_homes.draw[name]()
    (TMP / f"{name}.json").write_text(json.dumps(H[name])); print(name, len(H[name]), "homes", flush=True)
os.environ.pop("SET", None); jobs = [(s, v) for s, vs in SETS.items() for v in vs]; running = {}; codes = {}
while jobs or running:
    while jobs and len(running) < 4:
        s, v = jobs.pop(0); tree = trees[v]; src = str(D / "probe.yaml") if s == "yaml" else str(TMP / f"{s}.json")
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{tree!r},{str(HERE)!r},{str(OLD)!r}]; sys.argv=['child',{s!r},{tree!r},{src!r},{str(TMP / f'{s}-{v}.json')!r}]; runpy.run_path({str(HERE / 'child.py')!r}, run_name='__main__')"
        running[s, v] = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdout=open(TMP / f"{s}-{v}.log", "w"), stderr=subprocess.STDOUT)
    for k, p in list(running.items()):
        if p.poll() is not None:
            codes[k] = p.returncode; del running[k]
            if codes[k]: print(k, "code", codes[k], (TMP / f"{k[0]}-{k[1]}.log").read_text()[-1500:])
    time.sleep(2)
print("base", base, "core", CORE.split("core-")[1], "codes", set(codes.values()), flush=True)
Wd = ["right in both", "right only now", "right only on main", "in neither"]; way = lambda a, b, e: Wd[0] if a < e and b < e else Wd[1] if b < e else Wd[2] if a < e else Wd[3]; LOSERS = []


def tally(name, homes, law, versions, eps=.02, title="", split=None):
    G = {v: json.load(open(TMP / f"{name}-{v}.json")) for v in versions}; off = lambda v, k, i: abs(G[v][k][i] - law[k][i])
    groups = [("all", list(range(len(homes))))] + [(g, [k for k, h in enumerate(homes) if split(h) == g]) for g in (sorted({split(h) for h in homes}) if split else [])]
    print(f"\n=== {title or name}: {len(homes)} homes; January and July: right in both / right only now / right only on main / in neither")
    for g, S in groups:
        for v in versions[1:]:
            line = []
            for lab, i in (("Jan", 0), ("Jul", 6)):
                c = collections.Counter(way(off("main", k, i), off(v, k, i), eps) for k in S); mv = [k for k in S if abs(G["main"][k][i] - G[v][k][i]) > .02]; line.append(f"{lab} " + "/".join(str(c[w]) for w in Wd) + f" move {len(mv)} nearer {sum(off(v, k, i) < off('main', k, i) - .02 for k in mv)}")
            far = {k: max(off(v, k, i) - off("main", k, i) for i in range(12)) for k in S if any(off(v, k, i) > off("main", k, i) + .006 for i in range(12))}
            yr = {k: abs(sum(G[v][k]) - sum(law[k])) - abs(sum(G["main"][k]) - sum(law[k])) for k in S}; yf = {k: x for k, x in yr.items() if x > .25}
            print(f"  {g[:60]:60} n {len(S):6} {v:7}", " | ".join(line), f"| further in a month {len(far)} most {max(far.values(), default=0):.2f} | by the year {len(yf)} most {max(yf.values(), default=0):.2f}")
            if v == "now" and g == "all":
                for k in sorted(far, key=far.get, reverse=True): LOSERS.append((name, homes[k]["n"], homes[k].get("group"), homes[k]["kind"], "main", G["main"][k][0], G["main"][k][6], "now", G[v][k][0], G[v][k][6], "law", law[k][0], law[k][6]))
        for v in versions[1:-1]:
            ch = [k for k in S if any(abs(a - b) > .02 for a, b in zip(G[v][k], G["now"][k]))]; cost = {k: sum(off("now", k, i) - off(v, k, i) for i in range(12)) for k in ch}
            print(f"      now against {v}: changed {len(ch)}, first 12,000 {sum(k < 12000 for k in ch)}; right before and wrong now Jan {sum(off(v, k, 0) < eps <= off('now', k, 0) for k in ch)} Jul {sum(off(v, k, 6) < eps <= off('now', k, 6) for k in ch)}; wrong before and right now Jan {sum(off(v, k, 0) >= eps > off('now', k, 0) for k in ch)} Jul {sum(off(v, k, 6) >= eps > off('now', k, 6) for k in ch)}; main's grant all year {sum(all(abs(a - b) < .02 for a, b in zip(G['main'][k], G['now'][k])) for k in ch)}; largest cost a year {max(cost.values(), default=0):.0f}, largest gain {-min(cost.values(), default=0):.0f}")


L0 = {int(k): v for k, v in json.load(gzip.open(LAWS)).items()}; tally("same", H["same"], [L0[h["n"]] for h in H["same"]], SETS["same"], .5, "100,000 families")
for g in ("parents at school", "full-time", "a cent"):
    S = [i for i, h in enumerate(H["own"]) if h["group"] == g]
    for v in SETS["own"]: x = json.load(open(TMP / f"own-{v}.json")); json.dump([x[i] for i in S], open(TMP / f"own {g}-{v}.json", "w"))
    hs = [H["own"][i] for i in S]
    tally(f"own {g}", hs, [[own.cent_law(h, m) if g == "a cent" else own.by_law(h, m)[0] for m in range(1, 13)] for h in hs], SETS["own"], .02, "second count, " + g, (lambda h: h["kind"]) if g == "a cent" else None)
tally("school", H["school"], [[own.by_law(h, m)[0] for m in range(1, 13)] for h in H["school"]], SETS["school"], .5, "false on school", lambda h: h["kind"])
tally("months", H["months"], [h["law"] for h in H["months"]], SETS["months"], .006, "an amount entered for January", lambda h: h["group"] + ", " + h["kind"])
tally("returns", H["returns"], [[own.by_law(h, m)[0] for m in range(1, 13)] for h in H["returns"]], SETS["returns"], .02, "separate returns", lambda h: h["group"] + ": " + h["kind"])
print("\nlosers of the new commit against main:", len(LOSERS)); [print(*x) for x in LOSERS[:120]]
Y = {v: json.load(open(TMP / f"yaml-{v}.json")) for v in SETS["yaml"]}; print("\nsingle households: January, July, year for each person's unit")
for n in Y["now"]: print("*", n); [print("   ", v, Y[v][n]) for v in SETS["yaml"]]
sys.exit(1 if any(codes.values()) else 0)
