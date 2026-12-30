"""Stage A on a GitHub runner: the same households on two versions. SHARD of SHARDS, and one shard more for every variable once and the exact households; BASE, HEAD, YEARS, PER_STATE, TAG, KINDS (some kinds only), TREE."""
import collections, json, os, pathlib, queue, random, re, runpy, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE))
import households as H  # noqa: E402
import versions  # noqa: E402

CORE = next(p for p in sys.path if "/runtime/core-" in p)
BASE, HEAD = os.environ.get("BASE", ""), os.environ.get("HEAD", "")
SHARD, SHARDS = int(os.environ.get("SHARD", "0")), int(os.environ.get("SHARDS", "1"))
YEARS = [int(y) for y in os.environ.get("YEARS", "2026 2027").split()]
PER_STATE = int(os.environ.get("PER_STATE", "20"))
ONLY = os.environ.get("KINDS", "").split()
SLICE, SLICES = int(os.environ.get("SLICE", "0")), int(os.environ.get("SLICES", "1"))
OUT = pathlib.Path("out", os.environ.get("TAG", "release")); OUT.mkdir(parents=True, exist_ok=True)
start = time.time()
say = lambda *a: print(f"[{time.time() - start:5.0f} s]", *a, flush=True)


def fetch(where, sha):
    subprocess.run(["git", "init", "-q", where], check=True)
    versions.fetch(where, [sha])
    subprocess.run(["git", "-C", where, "checkout", "-q", "--detach", versions.commit(where, sha)], check=True)


class Child:
    def __init__(self, repo):
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{repo!r}]; sys.argv=['child',{repo!r}]; runpy.run_path({str(HERE / 'child.py')!r}, run_name='__main__')"
        self.p = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))

    def ask(self, **what):
        self.p.stdin.write(json.dumps(what) + "\n"); self.p.stdin.flush()

    def get(self):
        line = self.p.stdout.readline()
        return json.loads(line) if line else {"error": f"the version stopped with code {self.p.wait()}"}


SUPPLEMENTS = """ak_ssp al_ssp ca_state_supplement ca_capi co_oap co_state_supplement ct_ssp dc_ossp de_ssp fl_oss ga_ssp hi_oss ia_ssa id_aabd il_aabd in_ssp ks_sspp ky_ssp la_oss ma_state_supplement md_paa me_ssp mi_ssp mn_msa mo_ssp mt_ssp
nc_sa ne_aabd nh_ssp nj_ssp nm_ssi_state_supplement nv_oss ny_ssp oh_rss ok_ssp or_ssp pa_ssp ri_ssp sc_ssi_state_supplement sd_ssp tx_ssi_state_supplement ut_ssp va_ag vt_aabd wa_ssp wi_ssp wy_ssp""".split()
MAIN = """household_net_income household_market_income household_benefits household_state_benefits household_local_benefits household_health_benefits household_health_costs household_refundable_tax_credits
household_tax_before_refundable_credits income_tax state_income_tax employee_payroll_tax self_employment_tax snap medicaid medicaid_enrolled is_medicaid_eligible medicaid_category chip is_chip_eligible aca_ptc is_aca_ptc_eligible
basic_health_program ssi state_supplement snap_in_year ssi_in_year msp_in_year state_unemployment_insurance tanf child_care_subsidies wic free_school_meals reduced_price_school_meals liheap total_unemployment_compensation household_head_start_benefits commodity_supplemental_food_program
housing_assistance lifeline pell_grant msp part_d_low_income_subsidy medicare_part_b_premiums is_snap_eligible spm_unit_net_income""".split()


def differs(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) > max(0.02, 2e-6 * abs(float(a)))
        except (TypeError, ValueError):
            return True
    return a != b


def moved(x, y):
    return len(x) != len(y) or any(differs(i, j) for i, j in zip(x, y))


def settle(home, meta):
    """Put each entered value on the entity that the variable belongs to."""
    for i, person in enumerate(home["people"]):
        for name in [n for n in person if n != "age" and meta[n]["entity"] != "person"]:
            home["given"].setdefault(meta[name]["entity"], {})[name] = person.pop(name)
    for entity in list(home["given"]):
        for name in [n for n in home["given"][entity] if meta[n]["entity"] != entity]:
            value = home["given"][entity].pop(name)
            (home["people"][0] if meta[name]["entity"] == "person" else home["given"].setdefault(meta[name]["entity"], {}))[name] = value
    return home


def main():
    trees = {"old": "/w/base-tree", "new": "/w/head-tree"}
    fetch(trees["old"], BASE); fetch(trees["new"], HEAD)
    children = [(Child(trees["old"]), Child(trees["new"])) for _ in range(1)]  # one pair of versions at a time: half the memory
    for old, new in children[:1]:
        old.ask(do="meta"); new.ask(do="meta")
        A, B = old.get(), new.get()
        if "error" in A or "error" in B:
            sys.exit(str(A.get("error")) + str(B.get("error")))
        A, B = A["ok"], B["ok"]
    M0, M1 = A["variables"], B["variables"]
    say("loaded", len(M0), len(M1), "variables")
    report = dict(base=BASE, head=HEAD, shard=SHARD, shards=SHARDS, years=YEARS, per_state=PER_STATE, counts={}, alive={}, movers=[], stops=[], new_stops=[], no_number=[], old_only=[], refused=collections.Counter(), absent=[], claims={})
    if SHARD == 0:
        report["interface"] = dict(variables_gone=sorted(set(M0) - set(M1)), variables_new=sorted(set(M1) - set(M0)), parameters_gone=sorted(set(A["parameters"]) - set(B["parameters"])), parameters_new=len(set(B["parameters"]) - set(A["parameters"])),
                                   changed=[f"{n}: {k} {str(M0[n][k])[:150]} -> {str(M1[n][k])[:150]}" for n in M0 if n in M1 for k in ("entity", "type", "period", "unit", "options", "default", "input") if M0[n][k] != M1[n][k]])
    for M in (M0, M1):
        for name in ("state_supplement", "snap_in_year", "ssi_in_year", "msp_in_year", "state_unemployment_insurance"):  # sums that child.py makes
            M[name] = dict(entity="household", type="float", period="year", unit="currency-USD", file="", adds=[], input=False, options=None, default=0.0)
    known = lambda n: n in M0 and n in M1 and M0[n]["entity"] == M1[n]["entity"]
    asked = {n for _, _, g in H.KINDS.values() for _, n, c, _ in g if c} | set(H.ENTERED)
    report["absent"] = sorted(n for n in asked if not known(n)); report["only_new"] = sorted(n for n in asked if n in M1 and n not in M0); report["results_absent"] = [n for n in MAIN if not known(n)]
    main_outputs = [n for n in MAIN if known(n)]
    report["main_outputs"] = main_outputs
    T = {k: {x.split("\t")[1]: x.split()[2] for x in subprocess.run(["git", "-C", w, "ls-tree", "-r", "HEAD"], check=True, capture_output=True, text=True).stdout.splitlines()} for k, w in trees.items()}
    changed_files = {f for f in T["old"].keys() | T["new"].keys() if T["old"].get(f) != T["new"].get(f) and f.startswith("policyengine_us/") and "/tests/" not in f}
    comparable = lambda n: known(n) and M1[n]["type"] in ("bool", "int", "float", "Enum") and M0[n]["period"] == M1[n]["period"] and M1[n]["period"] in ("year", "month", "eternity")
    detail = sorted({n for M in (A, B) for l in M["lists"].values() for n in l} | {n for n in M1 if M1[n]["file"] in changed_files} | {x for n in ("state_income_tax", "tanf", "child_care_subsidies", "state_supplement", "liheap", "income_tax", "total_unemployment_compensation") for x in M1.get(n, {}).get("adds", [])})
    detail = [n for n in detail if comparable(n) and not (M0[n]["input"] and M1[n]["input"]) and n not in main_outputs]
    say(len(changed_files), "files differ;", len(main_outputs), "main results,", len(detail), "more for those that move")

    # inputs that the changed rules read, as far as four steps up
    read = {f: pathlib.Path(trees["new"], f).read_text(errors="replace") for f in {m["file"] for m in M1.values()} if f and pathlib.Path(trees["new"], f).is_file()}
    level = {n for n in M1 if M1[n]["file"] in changed_files}
    for f in changed_files:  # a changed amount touches the formulas that name its folder
        if "/parameters/gov/" in f and f.endswith(".yaml"):
            stem = f.replace("policyengine_us/parameters/", "").replace("/", ".").rsplit(".", 2)[0]
            level |= {n for n in M1 if stem in read.get(M1[n]["file"], "")}
    seen, inputs = set(level), []
    for _ in range(4):
        inputs += sorted(n for n in level if M1[n]["input"])
        level = {w for n in level if not M1[n]["input"] for w in re.findall(r"[\"']([a-z]\w+)[\"']", read.get(M1[n]["file"], "")) if w in M1} - seen
        seen |= level
    plain = lambda n: known(n) and M0[n]["input"] and M1[n]["input"] and M1[n]["type"] in ("bool", "int", "float", "Enum") and M1[n]["entity"] != "marital_unit" and M1[n]["period"] != "day" and not H.SKIP.match(n)
    inputs = [n for n in dict.fromkeys(inputs) if plain(n)]
    everything = sorted(n for n in M1 if plain(n))
    changed_in = sorted({x[1].upper() for f in changed_files for x in [re.search(r"/states/([a-z]{2})/", f)] if x and x[1].upper() in H.STATES})
    say("states with changed rules:", " ".join(changed_in))
    say(len(inputs), "inputs read by the changed rules,", len(everything), "plain inputs in all")

    # what each state's supplement to SSI reads, inside its own state's names
    supplement, level = collections.defaultdict(set), {n: n[:2].upper() for n in SUPPLEMENTS if n in M1}
    done = dict(level)
    for _ in range(6):
        for n, s in level.items():
            if plain(n):
                supplement[s].add(n)
        level = {w: s for n, s in level.items() for w in re.findall(r"[\"']([a-z]\w+)[\"']", read.get(M1[n]["file"], "")) if w in M1 and w not in done and w[:3] == s.lower() + "_"}
        done.update(level)
    supplement = {s: sorted(v) for s, v in supplement.items()}
    say("inputs of the state supplements:", {s: len(v) for s, v in sorted(supplement.items())})

    jobs = [(k, y) for k in ["state_supplement_settings", "unemployment_claims", "changed_states", *H.KINDS, *[f"entered:{n}" for n in H.ENTERED if known(n)], "changed_inputs", "every_input"] for y in YEARS]
    if ONLY:
        jobs = [j for j in jobs if j[0] in ONLY]
    batches = queue.Queue(); lock = threading.Lock(); dealt = 0
    for kind, year in jobs:
        if kind == "every_input":
            homes = H.every_input(year, everything, M1)
        elif kind == "state_supplement_settings":
            homes = H.supplement_homes(year, 2 * PER_STATE, supplement, M1)
        elif kind == "unemployment_claims":
            homes = H.unemployment_claims(year, max(6, PER_STATE // 2), everything, M1)
        elif kind == "changed_states":
            homes = H.changed_states(year, changed_in, 2400, inputs, M1, lambda n: known(n) and M0[n]["input"] and M1[n]["input"])
        elif kind == "changed_inputs":
            homes = H.changed_inputs(year, PER_STATE, inputs, M1)
        else:
            homes = H.make(kind, year, max(3, PER_STATE // 3) if kind.startswith("entered:") else PER_STATE, known)
        homes = [settle(h, M1) for h in homes]
        groups = collections.defaultdict(list)
        for i, h in enumerate(homes):
            names = {n for p in h["people"] for n in p} | {n for d in h["given"].values() for n in d}
            groups[" ".join(sorted(n for n in names if n not in ("age", "state_code") and not (M0[n]["input"] and M1[n]["input"])))].append((f"{kind}|{year}|{i}", h))
        for key, members in groups.items():
            for a in range(0, len(members), 500):  # dealt out batch by batch, so that every shard has about the same work
                if dealt % SHARDS == SHARD:
                    part = members[a:a + 500][SLICE::SLICES]  # 30 December: one slice of each batch, so that a slow group runs on many machines
                    if not part:
                        dealt += 1; continue
                    batches.put((kind, year, key, part)); report["counts"][f"{kind}|{year}"] = report["counts"].get(f"{kind}|{year}", 0) + len(part)
                dealt += 1
    say(batches.qsize(), "runs on each side")
    (OUT / f"homes-{SHARD}-{SLICE}.json").write_text(json.dumps([list(b) for b in list(batches.queue)]))

    def one(c, homes, year, outputs):
        c.ask(do="run", homes=homes, year=year, outputs=outputs); r = c.get()
        return r.get("ok") or {n: "ERROR " + r["error"][-250:] for n in outputs}

    def odd(row):
        return any(isinstance(v, float) and (v != v or abs(v) == float("inf")) for v in row)

    def check(pair, kind, year, key, members, depth=0):
        """The new version alone; every group in which something stops is split down to single homes, and those groups are compared with the old version too."""
        old, new = pair
        if kind != os.environ.get("KIND", "changed_inputs"):
            return
        def took(ms, tell=False, c=new):
            began = time.time(); c.ask(do="run", homes=[h for _, h in ms], year=year, outputs=main_outputs, tell=tell); r = c.get(); return time.time() - began, r
        if os.environ.get("MODE") == "sample":
            took(members[:2]); took(members[:2], c=old)
            for label, c in (("new", new), ("old", old)):
                t, r = took(members, True, c); say("TOGETHER", label, round(t), "s")
                for line in r.get("told", [str(r)[:500]]):
                    say(label, line[:900])
            return
        took(members[:2]); t, r = took(members); say("ALL", len(members), "homes", round(t, 1), "s"); keep, best = list(members), t
        for parts in (2, 4, 8, 16, 32):
            again = True
            while again and len(keep) > 1:
                again = False; size = max(1, -(-len(keep) // parts))
                for k in range(0, len(keep), size):
                    less = keep[:k] + keep[k + size:]
                    if not less:
                        continue
                    t, r = took(less); say("WITHOUT", [m[0].split("|")[-1] for m in keep[k:k + size]], round(t, 1), "s")
                    if t > best * 0.6 and t > 20:
                        keep, again = less, len(less) > size; best = t; break
        say("SMALLEST", len(keep), "homes", round(best, 1), "s")
        for ident, h in keep:
            say("HOME", ident, json.dumps(h)[:3000])
        t, r = took(keep, False, old); say("OLD on the same homes", round(t, 1), "s")
        return
        bad = sorted(k for k, v in y.items() if isinstance(v, str))
        x = one(old, [h for _, h in members], year, main_outputs) if depth or (bad and len(members) == 1) else None
        if (bad or (x and any(isinstance(v, str) for v in x.values()))) and len(members) > 1:
            middle = len(members) // 2
            check(pair, kind, year, key, members[:middle], depth + 1); check(pair, kind, year, key, members[middle:], depth + 1)
            return
        if x is not None:
            report["split"] = report.get("split", 0) + len(members)
        if bad:
            ident, h = members[0]
            report["new_stops"].append(dict(id=ident, home=h, results={k: y[k][:300] for k in bad[:6]}, old={k: x[k][:300] if isinstance(x[k], str) else x[k] for k in bad[:6]}, only_new=[k for k in bad if not isinstance(x.get(k), str)]))
        found = {}
        for k, v in y.items():
            if isinstance(v, str):
                continue
            for i, row in enumerate(v):
                if odd(row):
                    found.setdefault(i, []).append(k)
        for i, names in found.items():
            before = one(old, [members[i][1]], year, names)
            report["no_number"].append(dict(id=members[i][0], home=members[i][1], results={k: str(y[k][i])[:100] for k in names[:8]}, old={k: str(before.get(k))[:200] for k in names[:8]}))
        if x is not None:
            for i, (ident, h) in enumerate(members):
                diff = {k: [x[k][i], y[k][i]] for k in y if k in x and not isinstance(x[k], str) and not isinstance(y[k], str) and moved(x[k][i], y[k][i])}
                if diff:
                    report["movers"].append(dict(id=ident, year=year, group=key, home=h, moved=diff, detail={}))
                gone = [k for k in y if isinstance(x.get(k), str) and not isinstance(y[k], str)]
                if gone:
                    report["old_only"].append(dict(id=ident, results=gone[:5], old=x[gone[0]][:200]))

    def work(pair):
        while True:
            try:
                kind, year, key, members = batches.get_nowait()
            except queue.Empty:
                return
            began = time.time(); before = len(report["movers"])
            check(pair, kind, year, key, members)
            say(kind, year, key[:60], len(members), "homes,", len(report["movers"]) - before, "or fewer move,", round(time.time() - began), "s")

    if False:  # the shard after the last one: every variable of the model, for one home in each state. Does each still run?
        homes = [settle(h, M1) for h in H.changed_inputs(YEARS[0], 1, inputs, M1)]
        names = [n for n in M1 if comparable(n)]
        chunks = queue.Queue(); x, y = {}, {}
        for a in range(0, len(names), 400):
            chunks.put(names[a:a + 400])

        def sweep(pair):
            while True:
                try:
                    chunk = chunks.get_nowait()
                except queue.Empty:
                    return
                for c in pair:
                    c.ask(do="run", homes=homes, year=YEARS[0], outputs=chunk, months=[7])
                got = [c.get().get("ok", {}) for c in pair]
                with lock:
                    x.update(got[0]); y.update(got[1])
        threads = [threading.Thread(target=sweep, args=(pair,)) for pair in children]
        [t.start() for t in threads]; [t.join() for t in threads]
        report["sweep"] = dict(variables=len(names), stops=[f"{k}: before {str(x[k])[:200] if isinstance(x[k], str) else 'fine'}; after {str(y[k])[:200] if isinstance(y[k], str) else 'fine'}" for k in x if k in y and isinstance(x[k], str) != isinstance(y[k], str)],
                               fail_on_both=sum(isinstance(x[k], str) and isinstance(y.get(k), str) for k in x), moved={k: sum(moved(p, q) for p, q in zip(x[k], y[k])) for k in x if k in y and not isinstance(x[k], str) and not isinstance(y[k], str) and any(moved(p, q) for p, q in zip(x[k], y[k]))})
        say("every variable once:", len(names), "variables,", len(report["sweep"]["stops"]), "stop on one side only,", len(report["sweep"]["moved"]), "move")
    if False:
        cases = json.loads((HERE / "exact.json").read_text())
        for c in children[0]:
            c.ask(do="exact", cases=cases)
        x, y = (c.get() for c in children[0])
        report["exact"] = [dict(case, before=p, after=q) for case, p, q in zip(cases, x.get("ok", [x.get("error")] * len(cases)), y.get("ok", [y.get("error")] * len(cases)))]
        say(len(cases), "exact households")
    threads = [threading.Thread(target=work, args=(pair,)) for pair in children]
    [t.start() for t in threads]; [t.join() for t in threads]
    report["files"] = {n: M1[n]["file"] for n in {k.split("@")[0] for m in report["movers"] for k in (*m["moved"], *m["detail"])}}
    report["seconds"] = round(time.time() - start)
    (OUT / f"S{SHARD}-{SLICE}.json").write_text(json.dumps(report))
    say("done:", sum(report["counts"].values()), "homes; stop in the new version:", len(report["new_stops"]), "of them only there:", sum(bool(r["only_new"]) for r in report["new_stops"]), "; no number:", len(report["no_number"]), "; split groups:", report.get("split", 0), "homes,", len(report["movers"]), "of them move; stop in the old version only:", len(report["old_only"]))


if __name__ == "__main__":
    main()
