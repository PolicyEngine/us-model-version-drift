"""On a GitHub runner: the household API before and after its move, on made-up households. Each side is an environment of its own, built from the household API's own uv.lock
(the merge commit API_HEAD, and its parent), so each side has its own policyengine-core and policyengine-us. The program stops if they aren't the four named versions.
SHARD of SHARDS; TAG; API_STATES, API_EACH, API_YEARS; YEARS and PER_STATE for the usual sample, SAMPLE=60 takes only 60 of its homes; SHOW="CA1 CO4" prints those homes in full; DEADLINE in seconds."""
import collections, hashlib, json, math, os, pathlib, queue, random, re, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(1, str(HERE))
import api_requests as Q  # noqa: E402
import households as H  # noqa: E402

NAMED = {"old": ("2.239.23", "3.49.28"), "new": ("2.299.4", "3.63.0")}
COMMITS = {"old": os.environ.get("BASE", ""), "new": os.environ.get("HEAD", "")}
API_HEAD = os.environ.get("API_HEAD", "")
SHARD, SHARDS = int(os.environ.get("SHARD", "0")), int(os.environ.get("SHARDS", "1"))
YEARS = [int(y) for y in os.environ.get("YEARS", "2026 2027").split()]
API_YEARS = [int(y) for y in os.environ.get("API_YEARS", "2025 2026 2027").split()]
API_STATES = os.environ.get("API_STATES", "").split() or Q.STATES
API_EACH = int(os.environ.get("API_EACH", "12"))
PER_STATE = int(os.environ.get("PER_STATE", "20"))
SAMPLE = int(os.environ.get("SAMPLE", "-1"))
SHOW = os.environ.get("SHOW", "").split()
TEST_STOP = os.environ.get("TEST_STOP", "").split()   # only to test this program: results that the new version lacks, asked of the usual sample
DEADLINE = int(os.environ.get("DEADLINE", "7400"))
PAIRS = int(os.environ.get("PAIRS", "2"))   # pairs of versions at work at once (the runner has 4 processors and 16 GB)
LAST = DEADLINE + 500   # after this no run is cut in halves any more: the runner ends everything at GH_TIMEOUT, and with it the result
MOST_GB = float(os.environ.get("MOST_GB", "2.0"))   # a version that holds more memory than this begins anew before its next homes
KINDS = os.environ.get("KINDS", "").split()
SWEEP = int(os.environ.get("SWEEP", "1"))   # 1: every result of the old version is asked once through the API, to find those that stop
OUT = pathlib.Path("out", os.environ.get("TAG", "household-api")); OUT.mkdir(parents=True, exist_ok=True)
start = time.time()
say = lambda *a: print(f"[{time.time() - start:5.0f} s]", *a, flush=True)
W = pathlib.Path(os.environ.get("API_W", "/w/api"))


def sh(*command, **kwargs):
    done = subprocess.run([str(c) for c in command], capture_output=True, text=True, **kwargs)
    if done.returncode:
        sys.exit(f"{' '.join(map(str, command))[:300]}: {done.stderr[-1500:]}")
    return done.stdout


def fetch(where, url, sha, depth=1):
    sh("git", "init", "-q", where)
    for tried in range(4):
        if not subprocess.run(["git", "-C", str(where), "fetch", "-q", "--depth", str(depth), url, sha]).returncode:
            return
        time.sleep(20)
    sys.exit(f"GitHub doesn't give {sha}")


def environments():
    """One environment for each side from the lock file that the API had then. Only the other countries' models are left out."""
    W.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "UV_CACHE_DIR": "/w/tmp/uv-cache"}
    for side in ("old", "new"):
        tree = W / f"tree-{side}"
        fetch(tree, "https://github.com/PolicyEngine/policyengine-household-api", API_HEAD, 2)
        sh("git", "-C", tree, "checkout", "-q", "--detach", API_HEAD + ("" if side == "new" else "^1"))
        commit = sh("git", "-C", tree, "rev-parse", "HEAD").strip()
        pins = re.findall(r'"policyengine[_-](?:us|core)==[\d.]+"', (tree / "libs/household-api/pyproject.toml").read_text())
        left_out = [x for n in ("uk", "canada", "ng", "il") for x in ("--no-emit-package", f"policyengine-{n}")]
        text = sh("uv", "export", "-q", "--frozen", "--no-dev", "--package", "policyengine-household-api", "--no-emit-workspace", *left_out, "--project", tree, env=env)
        (W / f"{side}.txt").write_text(text)
        sh("uv", "venv", "-q", "--python", "3.13", W / side, env=env)
        sh("uv", "pip", "install", "-q", "--python", W / side / "bin/python", "-r", W / f"{side}.txt", env=env)
        say(f"{side}: household API {commit[:10]}, its pyproject.toml names {' '.join(pins)}; {len(re.findall(r'^[a-z0-9].*==', text, re.M))} packages from its lock file")


class Child:
    def __init__(self, side):
        self.side, self.p, self.gb, self.starts, self.peak = side, None, 0, 0, 0
        self.begin()

    def begin(self):
        self.p = subprocess.Popen([str(W / self.side / "bin/python"), "-I", "-B", str(HERE / "child_api.py"), self.side, *NAMED[self.side], str(W / f"tree-{self.side}")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.starts += 1; self.gb = 0

    def ask(self, **what):
        if self.gb > MOST_GB or self.p.poll() is not None:   # memory that the model keeps from earlier homes: begin anew
            if self.p.poll() is None:
                self.p.stdin.close(); self.p.wait()
            self.begin()
        try:
            self.p.stdin.write(json.dumps(what) + "\n"); self.p.stdin.flush()
        except BrokenPipeError:
            pass

    def get(self):
        line = self.p.stdout.readline()
        if not line:
            return {"error": f"the version stopped with code {self.p.wait()}"}
        reply = json.loads(line); self.gb = reply.get("gb", 0); self.peak = max(self.peak, reply.get("peak", 0))
        return reply


SUPPLEMENTS = """ak_ssp al_ssp ca_state_supplement ca_capi co_oap co_state_supplement ct_ssp dc_ossp de_ssp fl_oss ga_ssp hi_oss ia_ssa id_aabd il_aabd in_ssp ks_sspp ky_ssp la_oss ma_state_supplement md_paa me_ssp mi_ssp mn_msa mo_ssp mt_ssp
nc_sa ne_aabd nh_ssp nj_ssp nm_ssi_state_supplement nv_oss ny_ssp oh_rss ok_ssp or_ssp pa_ssp ri_ssp sc_ssi_state_supplement sd_ssp tx_ssi_state_supplement ut_ssp va_ag vt_aabd wa_ssp wi_ssp wy_ssp""".split()
MAIN = """household_net_income household_market_income household_benefits household_state_benefits household_local_benefits household_health_benefits household_health_costs household_refundable_tax_credits
household_tax_before_refundable_credits income_tax state_income_tax employee_payroll_tax self_employment_tax eitc refundable_ctc cdcc snap_in_year ssi_in_year msp_in_year medicaid medicaid_enrolled is_medicaid_eligible medicaid_category chip is_chip_eligible aca_ptc is_aca_ptc_eligible
basic_health_program state_supplement state_unemployment_insurance tanf child_care_subsidies wic free_school_meals reduced_price_school_meals liheap total_unemployment_compensation household_head_start_benefits commodity_supplemental_food_program
housing_assistance lifeline pell_grant part_d_low_income_subsidy medicare_part_b_premiums is_snap_eligible spm_unit_net_income""".split()
SUMS = {"household_net_income", "household_market_income", "household_benefits", "household_state_benefits", "household_local_benefits", "household_health_benefits", "household_health_costs", "household_refundable_tax_credits", "household_tax_before_refundable_credits", "spm_unit_net_income"}
# a result that belongs to a program: it is counted with the program, not as a kind of its own
BELONGS = {"snap_in_year": "snap", "is_snap_eligible": "snap", "ssi_in_year": "ssi", "is_ssi_eligible": "ssi", "msp_in_year": "msp", "is_medicaid_eligible": "medicaid", "medicaid_category": "medicaid", "medicaid_enrolled": "medicaid", "is_chip_eligible": "chip",
           "is_aca_ptc_eligible": "aca_ptc", "premium_tax_credit": "aca_ptc", "eitc_eligible": "eitc", "wic_category": "wic", "is_lifeline_eligible": "lifeline", "school_meal_tier": "free_school_meals", "school_meal_daily_subsidy": "free_school_meals", "ctc": "refundable_ctc",
           "medicaid_cost": "medicaid", "tanf_if_takes_up": "tanf", "snap_if_takes_up": "snap", "ssi_if_takes_up": "ssi", "wic_if_takes_up": "wic", "household_child_care_subsidies": "child_care_subsidies", "msp_cost": "msp", "part_d_lis": "part_d_low_income_subsidy", "selected_marketplace_plan_premium_proxy": "aca_ptc",
           **{n: "income_tax" for n in ("income_tax_before_credits", "income_tax_before_refundable_credits", "income_tax_refundable_credits", "income_tax_non_refundable_credits", "income_tax_capped_non_refundable_credits")}}


def prefix_of(n):
    return n[:2].upper() if n[2:3] == "_" and n[:2].upper() in H.STATES else ""


def number(v):
    """The API writes an infinite amount as text."""
    return {"Infinity": math.inf, "-Infinity": -math.inf}.get(v, v) if isinstance(v, str) else v


def hole(v):
    """No answer: null, or something that is no number (NaN). A zero is an answer."""
    return v is None or isinstance(v, float) and v != v


def flat(values):
    """The values of all people or units one after the other; with an axis each of them is a list of its own."""
    return [z for row in values or [] for z in (row if isinstance(row, list) else [row])]


def differs(a, b):
    """More than two cents apart (or two millionths of a large amount, the last digits of a 32-bit number)."""
    a, b = number(a), number(b)
    if hole(a) or hole(b):
        return hole(a) != hole(b)
    if isinstance(a, float) or isinstance(b, float):
        try:
            a, b = float(a), float(b)
        except (TypeError, ValueError):
            return True
        return a != b if math.isinf(a) or math.isinf(b) else abs(a - b) > max(0.02, 2e-6 * abs(a))
    return a != b


def amount(values):
    return sum(number(v) or 0 for v in values if not hole(v))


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
    environments()
    versions, sites = {}, {s: next((W / s / "lib").glob("python3.*")) / "site-packages" for s in ("old", "new")}
    files = {}
    for side in ("old", "new"):  # the package from PyPI against the commit: the model's files must be the same
        hashes = {str(p.relative_to(sites[side])): hashlib.sha256(p.read_bytes()).hexdigest() for p in (sites[side] / "policyengine_us").rglob("*") if p.is_file() and p.suffix != ".pyc"}
        files[side] = hashes
        tree = W.parent / f"commit-{side}"; fetch(tree, "https://github.com/PolicyEngine/policyengine-us", COMMITS[side]); sh("git", "-C", tree, "checkout", "-q", "--detach", "FETCH_HEAD")
        own = re.search(r'^version = "(.*)"', (tree / "pyproject.toml").read_text(), re.M)[1]
        there = {str(p.relative_to(tree)): p for p in (tree / "policyengine_us").rglob("*") if p.is_file() and "/tests/" not in str(p)}
        other = [n for n, p in there.items() if n in hashes and hashlib.sha256(p.read_bytes()).hexdigest() != hashes[n]]
        lacks = [n for n in there if n not in hashes and n.endswith((".py", ".yaml"))]; extra = [n for n in hashes if n not in there and "/tests/" not in n and n.endswith((".py", ".yaml"))]
        say(f"{side}: commit {COMMITS[side][:10]} says {own}; {len(there) - len(other) - len([n for n in there if n not in hashes])} of the package's model files are the commit's own, {len(other)} differ, {len(lacks)} lack, {len(extra)} are extra", *(other + lacks + extra)[:6])
        if own != NAMED[side][0] or other or lacks or extra:
            sys.exit(f"{side}: the package isn't the commit")
    pairs = [(Child("old"), Child("new")) for _ in range(PAIRS)]; old, new = pairs[0]; lock = threading.RLock()
    old.ask(do="meta"); new.ask(do="meta")
    A, B = old.get(), new.get()
    if "error" in A or "error" in B:
        sys.exit(str(A.get("error")) + str(B.get("error")))
    say("memory after loading", A["gb"], B["gb"], "GB"); A, B = A["ok"], B["ok"]
    for side, x in (("old", A), ("new", B)):
        versions[side] = {"policyengine-us": x["found"]["policyengine-us"], "policyengine-core": x["found"]["policyengine-core"], "commit": COMMITS[side]}
        if (versions[side]["policyengine-us"], versions[side]["policyengine-core"]) != NAMED[side]:
            sys.exit(f"{side}: {versions[side]}")
        say(f"{side} runs policyengine-us {versions[side]['policyengine-us']} with policyengine-core {versions[side]['policyengine-core']}")
    M0, M1 = A["variables"], B["variables"]
    say("loaded", len(M0), len(M1), "variables")
    report = dict(versions=versions, api_head=API_HEAD, api_commits={s: sh("git", "-C", W / f"tree-{s}", "rev-parse", "HEAD").strip() for s in ("old", "new")}, shard=SHARD, shards=SHARDS, years=YEARS, api_years=API_YEARS, per_state=PER_STATE, sample=SAMPLE, not_done=[], refused=collections.Counter(), stops={}, kinds={}, examples={}, entries={}, only_in={}, odd={}, sweep=dict(names=0, requests=0, other_value=0, other_form={}, null_on_both={}),
                  api=dict(homes=0, requests=0, moved={}, asked={}, change={}, flips={}, months={}, axes={}, axes_asked={}, styles={}, null_on_both={}, refused_by_both={}), usual=dict(homes=0, moved={}, asked={}, change={}, flips={}, counts={}, lost={}, lost_homes=0, whole=None, left_out=[]))
    real = set(M0) & set(M1)   # names that the API itself takes on both sides
    for M in (M0, M1):
        for name in ("state_supplement", "snap_in_year", "ssi_in_year", "msp_in_year", "state_unemployment_insurance"):  # sums that child_api.py makes
            M.setdefault(name, dict(entity="household", type="float", period="year", unit="currency-USD", file="", adds=[], flow=True, input=False, options=None, default=0.0))
    known = lambda n: n in M0 and n in M1 and M0[n]["entity"] == M1[n]["entity"]
    if SHARD == 0:
        report["interface"] = dict(gone=sorted(set(M0) - set(M1)), new=sorted(set(M1) - set(M0)), names={n: [n in M0, n in M1] for n in Q.NAMES if not (n in M0 and n in M1)},
                                   changed=[f"{n}: {k} {str(M0[n][k])[:160]} -> {str(M1[n][k])[:160]}" for n in M0 if n in M1 for k in ("entity", "type", "period", "unit", "options", "default", "input") if M0[n][k] != M1[n][k]],
                                   options_gone={n: sorted(set(M0[n]["options"]) - set(M1[n]["options"])) for n in M0 if n in M1 and M0[n]["options"] and M1[n]["options"] and set(M0[n]["options"]) - set(M1[n]["options"])})
        say("names of the public shapes that a version lacks:", report["interface"]["names"], "| variables gone:", len(report["interface"]["gone"]), "new:", len(report["interface"]["new"]), "| changed:", len(report["interface"]["changed"]), "| options gone:", report["interface"]["options_gone"])
        print("variables gone:", " ".join(report["interface"]["gone"])[:6000])

    # which program a state's own variable belongs to
    belongs = dict(BELONGS)
    for sum_, parts in [(n, M1.get(n, {}).get("adds", [])) for n in ("state_income_tax", "tanf", "child_care_subsidies", "liheap")] + [("state_supplement", SUPPLEMENTS), ("state_unemployment_insurance", [n for n in M1 if re.fullmatch(r"[a-z]{2}_ui", n)])]:
        belongs.update({n: sum_ for n in parts})
    for n in {*M0, *M1}:   # sums that the model works out by a formula of its own
        if n not in belongs and prefix_of(n):
            for end, sum_ in (("income_tax", "state_income_tax"), ("income_tax_before_credits", "state_income_tax"), ("income_tax_before_refundable_credits", "state_income_tax"), ("refundable_credits", "state_income_tax"), ("non_refundable_credits", "state_income_tax"),
                              ("tanf", "tanf"), ("tanf_eligible", "tanf"), ("child_care_subsidies", "child_care_subsidies"), ("liheap", "liheap")):
                if n[3:] == end:
                    belongs[n] = sum_
    lists = {n for M in (A, B) for l in M["lists"].values() for n in l}
    # The model leaves the value of health coverage out of its sums unless a switch is on, so a change in a state's health program moves no main result: these are asked of every home.
    health = sorted({n for M in (A, B) for l in ("household_health_benefits", "household_health_costs") for n in M["lists"].get(l, [])})
    credits = {n for M in (A, B) for n in M["lists"]["household_refundable_state_credits"]}
    comparable = lambda n: known(n) and M1[n]["type"] in ("bool", "int", "float", "Enum") and M1[n]["period"] in ("year", "month", "eternity") and (M0[n]["period"] == M1[n]["period"] or M1[n]["type"] == "float" and all("currency" in M[n]["unit"] and M[n]["period"] in ("year", "month") for M in (M0, M1)))
    prefix = prefix_of
    changed_files = {f for f in files["old"].keys() | files["new"].keys() if files["old"].get(f) != files["new"].get(f)}
    about = lambda n: M1.get(n) or M0[n]
    money = lambda n: "currency" in about(n)["unit"] and about(n)["type"] == "float" and n != "school_meal_daily_subsidy"   # that one is dollars a day
    # Programs that only one version has: in the other they pay nothing. The new names "assigned_..." stand for programs that both versions have under their old name.
    stands_for = lambda n: n.startswith("assigned_") and n[9:] in real or n == "or_healthier_oregon_cost_outside_medicaid"
    solo = {n: "old" if n in M0 else "new" for n in sorted(lists | credits | set(belongs)) if (n in M0) != (n in M1) and not stands_for(n) and money(n) and about(n)["period"] in ("year", "month")}
    report["only_in"] = solo; say("programs that only one version has:", solo)
    parts = {n for n in lists | credits | set(belongs) if n in M1 and comparable(n)}
    # a state's tax credits, deductions and incomes whose rule changed: asked only for homes of that state that move
    pieces = {n for n in M1 if prefix(n) and comparable(n) and money(n) and M1[n]["period"] == "year" and M1[n]["file"] in changed_files and re.search(r"credit|_eitc|_ctc|cdcc|exemption|deduction|subtraction|exclusion|taxable_income|_agi$|rebate|surtax|income_tax$", n) and not (M0[n]["input"] and M1[n]["input"])}
    say(len(changed_files), "of the package's files differ;", len(parts), "parts of programs,", len(pieces), "pieces of state taxes")

    def state_results(s):
        own = [n for n in parts if prefix(n) == s]
        found = [*Q.ASK_STATE.get(s, []), *[f"{s.lower()}_{e}" for e in Q.ENDINGS], *sorted(own), *[f"{n}_eligible" for n in sorted(own)],
                 *sorted(n for n in lists if not prefix(n) and n not in SUMS and comparable(n))]   # and the smaller federal programs in the sums, or a sum moves and nobody knows why
        return [n for n in dict.fromkeys(found) if n in real and known(n) and M1[n]["type"] in ("bool", "int", "float", "Enum")]   # asked for the year, as partners do, also where one version works it out by month

    def note(sample, year, state, ident, home, both, style=""):
        """both: result -> (old values, new values) of one home, only results that move. Keeps the year's change for each result and for each kind (state, program)."""
        R, y = report[sample], str(year); programs = {}
        R["moved"][y] = R["moved"].get(y, 0) + 1
        for key, (p, q) in both.items():
            name = key.split("@")[0]
            if (name in M1 or name in M0) and money(name) and math.isfinite(amount(q)) and math.isfinite(amount(p)):
                change = round(amount(q) - amount(p), 2)
                R["change"].setdefault(y, {}).setdefault(name, []).append(change)
            else:
                yes = lambda v: v not in (0, 0.0, False, None, "NONE", "")
                a, b = sum(map(yes, p)), sum(map(yes, q)); flips = R["flips"].setdefault(y, {}).setdefault(name, [0, 0, 0]); flips[0 if b > a else 1 if b < a else 2] += 1; change = None
            if name in SUMS:
                continue
            program = belongs.get(name, name)
            if program not in belongs.values() and name.endswith("_eligible") and name[:-9] in M1:
                program = belongs.get(name[:-9], name[:-9])
            if program == name and prefix(name) and (name in credits or name in pieces):
                program = "state_income_tax"
            slot = programs.setdefault(program, dict(change=None, through=[]))
            if name == program or belongs.get(name) == program and name in ("snap_in_year", "ssi_in_year", "msp_in_year"):
                slot["change"] = change if change is not None else slot["change"]
            else:
                slot["through"].append(name)
                if change is not None and slot["change"] is None and name not in pieces:
                    slot["spare"] = change
        if not programs:   # a sum moves and no program that was asked: say so, don't drop it
            sums = {k.split("@")[0]: round(amount(q) - amount(p), 2) for k, (p, q) in both.items()}
            programs["no program named"] = dict(change=sums.get("household_net_income", next(iter(sums.values()))), through=sorted(sums))
        for program, slot in programs.items():
            change = slot["change"] if slot["change"] is not None else slot.get("spare")
            kind = report["kinds"].setdefault(f"{state}|{program}", dict(api={}, usual={}, flags=0, through={}))
            if change is None:
                kind["flags"] += 1
            else:
                kind[sample].setdefault(y, []).append(change)
            for n in slot["through"]:
                kind["through"][n] = kind["through"].get(n, 0) + 1
            best = report["examples"].get(f"{state}|{program}")
            if best is None or abs(change or 0) > abs(best["change"] or 0):
                shown = {k: v for k, v in both.items() if program == "no program named" or belongs.get(k.split("@")[0], k.split("@")[0]) == program or k.split("@")[0] in slot["through"]}
                report["examples"][f"{state}|{program}"] = dict(id=ident, sample=sample, year=year, change=change, home=home, before={k: v[0] for k, v in list(shown.items())[:8]}, after={k: v[1] for k, v in list(shown.items())[:8]})

    stopped = set(); report["stopped"] = {}

    def stop(sample, state, year, result, before, after, ident, home, sure=True):
        """An answer that one version gives and the other doesn't. sure: this home itself; otherwise one or more of the homes of one run, which couldn't be told apart."""
        side = "only the new version stops" if before == "fine" else "only the old version stopped"
        key = f"{sample}|{side}|{re.sub(r'h[0-9]+[a-z]*[0-9]*|[0-9.]+', '#', after if before == 'fine' else before)[:160]}"
        s = report["stops"].setdefault(key, dict(sample=sample, side=side, homes=0, at_most=0, results=[], states=[], years=[], before=before[:400], after=after[:400], first=ident, home=home))
        if (key, ident) not in stopped:   # a home counts once for each message, however many results it loses
            s["homes"] += sure; s["at_most"] += 1
        stopped.add((key, ident)); report["stopped"][f"{sample}|{side}"] = len({i for k, i in stopped if k.startswith(f"{sample}|{side}|")})
        s["results"] = sorted({*s["results"], *result})[:40]; s["states"] = sorted({*s["states"], state}); s["years"] = sorted({*s["years"], year})

    def entries(sample, ident, x, y):
        """Entered values read back on both sides: name -> [entered, found again]. Different counts mean that one version drops or moves an entry."""
        for name in {*x, *y}:
            u, v = x.get(name) or [0, 0], y.get(name) or [0, 0]
            if u[1] != v[1] or u[1] != u[0]:
                e = report["entries"].setdefault(name, dict(entered=0, found_old=0, found_new=0, first=f"{sample} {ident}")); e["entered"] += max(u[0], v[0]); e["found_old"] += u[1]; e["found_new"] += v[1]

    saved = [time.time()]

    def save(name, most=1_900_000):
        """At most 2 MB come back. Every five minutes what there is so far, in case the runner ends the program."""
        text, order = json.dumps(report), sorted(report["examples"], key=lambda k: -abs(report["examples"][k]["change"] or 0))
        slim = report
        while len(text) > most and order:
            order = order[:-50]; slim = {**report, "examples": {k: report["examples"][k] for k in order}}; text = json.dumps(slim)
        (OUT / name).write_text(text)
        return len(text)

    def so_far():
        if time.time() - saved[0] > 300:
            saved[0] = time.time(); report["seconds"] = round(time.time() - start); save(f"so-far{SHARD}.json")

    # 1. the requests in the API's own form, one simulation for each, through the API's own endpoint
    todo = [(style, home, year) for style, home in (Q.homes(API_STATES, API_EACH) if API_EACH >= 0 else []) for year in API_YEARS]
    todo = sorted(todo, key=lambda x: (x[1]["number"], x[1]["state"], x[2])); report["api"]["whole"] = [len(todo), hashlib.sha256(json.dumps(todo).encode()).hexdigest()[:16]]
    todo = [x for i, x in enumerate(todo) if i % SHARDS == SHARD]
    report["api"]["ids"] = sorted({f"{h['id']}|{s}" for s, h, _ in todo}); report["api"]["homes"] = len(report["api"]["ids"]); left_out, by_state = set(), {s: state_results(s) for s in API_STATES}
    say(len(todo), "requests in the API's form,", report["api"]["homes"], "homes")
    chunks = queue.Queue()
    for a in range(0, len(todo), 9):
        chunks.put((a, todo[a:a + 9]))

    def requests_of(pair):
        while time.time() - start < DEADLINE:
            try:
                a, part = chunks.get_nowait()
            except queue.Empty:
                return
            bodies = []
            for style, home, year in part:
                body, left = Q.request(style, home, year, lambda n: n in real and known(n), lambda n: M1[n]["entity"], by_state[home["state"]]); bodies.append(body)
                with lock:
                    left_out.update(left)
            pair[0].ask(do="api", requests=bodies); pair[1].ask(do="api", requests=[with_new(b, h["state"], y) for b, (_, h, y) in zip(bodies, part)])
            x, y = (c.get() for c in pair)
            if ("error" in x or "error" in y) and len(part) > 1:   # one of them ended a version: each request by itself
                for one in part:
                    chunks.put((a, [one]))
                continue
            with lock:
                requests_done(a, part, bodies, x, y, pair); so_far()

    def with_new(body, state, year):
        """The same request, with the state's programs that only the new version has asked as well."""
        body = json.loads(json.dumps(body))
        for n, side in solo.items():
            if side == "new" and prefix(n) in ("", state):
                for record in (body.get(Q.PLURAL[M1[n]["entity"]]) or {}).values():
                    record.setdefault(n, {str(year): None})
        return body

    def requests_done(a, part, bodies, x, y, pair):
        if "error" in x or "error" in y:   # one request that ends a version
            (style, home, year), texts = part[0], ["the version ended: " + str(r["error"])[-300:] if "error" in r else "fine" for r in (x, y)]
            if "fine" in texts:
                report["api"]["requests"] += 1; stop("api", home["state"], year, ["the whole request"], *texts, f"{home['id']}|{style}|{year}", {k: v for k, v in home.items() if k not in ("id", "number") and v not in (0, False)})
            else:
                report["not_done"].append(f"api: {home['id']} {style} {year}: {texts[0]} / {texts[1]}")
            say(home["id"], style, year, texts); return
        for (style, home, year), body, p, q in zip(part, bodies, x["ok"], y["ok"]):
            R = report["api"]; ident = f"{home['id']}|{style}|{year}"; R["requests"] += 1; small = {k: v for k, v in home.items() if k not in ("id", "number") and v not in (0, False)}
            R["styles"][style] = R["styles"].get(style, 0) + 1
            if home["id"] in SHOW and year == 2026 and style != "axes":
                print(f"SHOW {ident}\nREQUEST {json.dumps(body)}\n" + "\n".join(f"  {k}: old {p['values'][k]} new {q['values'].get(k)}" for k in p["values"] if p["values"][k] != q["values"].get(k) or any(v not in (0, 0.0, False, None, "NONE") for v in p["values"][k])) + f"\nstatus {p['status']} {q['status']}, seconds {p['seconds']} {q['seconds']}", flush=True)
            if p["status"] != 200 or q["status"] != 200:
                if p["status"] == q["status"]:
                    said = f"HTTP {q['status']} {q['message'][:200]} {' '.join(q['errors'])[:300]}"; R["refused_by_both"][said] = R["refused_by_both"].get(said, 0) + 1
                else:
                    stop("api", home["state"], year, ["the whole request"], "fine" if p["status"] == 200 else f"HTTP {p['status']} {p['message']} {' '.join(p['errors'])}", "fine" if q["status"] == 200 else f"HTTP {q['status']} {q['message']} {' '.join(q['errors'])}", ident, small)
                continue
            both = {}; entries("api", ident, p.get("entries") or {}, q.get("entries") or {})
            for key in dict.fromkeys([*p["values"], *q["values"]]):
                name, period = key.split("@"); u, v = (flat(r["values"].get(key)) for r in (p, q))
                if key not in p["values"]:   # a program that only the new version has: the old one pays nothing
                    if all(map(hole, v)):
                        R["null_on_both"][f"{name}: asked of the new version only"] = R["null_on_both"].get(f"{name}: asked of the new version only", 0) + 1; continue
                    u = [0.0] * len(v)
                if len(period) == 4:
                    T = R["axes_asked"] if style == "axes" else R["asked"].setdefault(str(year), {}); T[name] = T.get(name, 0) + 1
                if len(u) != len(v):   # with an axis one null stands for all points of a person or unit
                    u, v = ([None] * max(len(u), len(v)) if all(map(hole, w)) else w for w in (u, v))
                if len(u) != len(v):
                    stop("api", home["state"], year, [name], "fine", f"{len(v)} values instead of {len(u)}", ident, small); continue
                lost = [sum(hole(i) and not hole(j) for i, j in zip(u, v)), sum(hole(j) and not hole(i) for i, j in zip(u, v))]
                if any(hole(i) and hole(j) for i, j in zip(u, v)):
                    why = f"{name}: {(q['broken'].get(name) or 'no message')[:160]}"; R["null_on_both"][why] = R["null_on_both"].get(why, 0) + 1
                what = [name + (" with an axis" if style == "axes" else "")]
                if lost[0]:
                    stop("api", home["state"], year, what, "no answer: " + p["broken"].get(name, "null or NaN, no message"), "fine", ident, small)
                if lost[1]:
                    stop("api", home["state"], year, what, "fine", "no answer: " + q["broken"].get(name, "null or NaN, no message"), ident, small)
                if lost[0] or lost[1] or not moved(u, v):
                    continue
                if style == "axes":
                    T = R["axes"].setdefault(name, dict(requests=0, points=0, largest=0)); T["requests"] += 1; T["points"] += sum(differs(i, j) for i, j in zip(u, v))
                    if money(name):
                        T["largest"] = max([T["largest"], *[round(number(j) - number(i), 2) for i, j in zip(u, v) if not hole(i) and math.isfinite(number(i)) and math.isfinite(number(j))]], key=abs)
                elif len(period) == 4:
                    both[name] = (u, v)
                else:
                    R["months"][name] = R["months"].get(name, 0) + 1
            if both:
                note("api", year, home["state"], ident, small, both, style)
        if a % 90 == 0:
            say("api", a + len(part), "of", len(todo), "requests; seconds a request", round(sum(r["seconds"] for r in x["ok"]) / len(part), 1), round(sum(r["seconds"] for r in y["ok"]) / len(part), 1), "GB", pair[0].gb, pair[1].gb, "; one-sided stops so far", sum(s["homes"] for s in report["stops"].values()))

    def together(work):
        threads = [threading.Thread(target=guarded, args=(work, pair)) for pair in pairs]
        [t.start() for t in threads]; [t.join() for t in threads]
        while failed:   # what the other pair did stays; the result says that something is missing
            report["not_done"].append("a thread failed: " + failed.pop(0)[-900:]); say(report["not_done"][-1])
    failed = []

    def guarded(work, pair):
        try:
            work(pair)
        except BaseException:
            import traceback
            failed.append(traceback.format_exc()[-2500:])
    together(requests_of)
    if not chunks.empty():
        report["not_done"].append(f"api: {sum(len(chunks.get_nowait()[1]) for _ in range(chunks.qsize()))} requests")
    report["api"]["left_out"] = sorted(left_out)
    if SHARD == 0:   # a request with a name that only the old version has: what does the API say now?
        gone, bodies = report["interface"]["gone"] + sorted(n for n in real if M0[n]["entity"] != M1[n]["entity"]), []   # a name that moved to another entity is refused as well
        for n in gone:
            home = Q.draw(prefix(n) or "CA", 2); body, _ = Q.request("documentation", home, 2026, lambda k: k in real and known(k) and k not in Q.ASK, lambda k: M1[k]["entity"], [])
            next(iter(body[Q.PLURAL[M0[n]["entity"]]].values()))[n] = {"2026": None}; bodies.append(body)
        for c in pairs[0]:
            c.ask(do="api", requests=bodies)
        x, y = (c.get().get("ok", []) for c in pairs[0])
        report["names_probe"] = {n: dict(old=[p["status"], p["message"], p["broken"]], new=[q["status"], q["message"], *q["errors"][:1]]) for n, p, q in zip(gone, x, y)}
        for n, v in report["names_probe"].items():
            print("GONE", n, "old", v["old"], "new", v["new"], flush=True)
    # 1b. every result that both versions know, asked once through the API: does the new version still answer?
    tasks = []
    if SWEEP:
        askable = sorted(n for n in real if known(n) and M0[n]["type"] in ("bool", "int", "float", "Enum", "str") and M1[n]["type"] in ("bool", "int", "float", "Enum", "str") and not (M0[n]["input"] and M1[n]["input"]))
        by_prefix = collections.defaultdict(list)
        for n in askable:
            by_prefix[prefix(n)].append(n)
        for k, s in enumerate(API_STATES):   # a parent with two children and a disabled person for each state's own names; the names of no state in every fourth state
            tasks += [(s, number_, by_prefix[s][a:a + 400]) for number_ in (8, 4) for a in range(0, len(by_prefix[s]), 400)]
            if k % 4 == 0:
                tasks += [(s, (8, 4, 3)[k // 4 % 3], by_prefix[""][a:a + 700]) for a in range(0, len(by_prefix[""]), 700)]
        report["sweep"]["names"] = len(askable)
        tasks = [t for i, t in enumerate(tasks) if i % SHARDS == SHARD]; say(len(tasks), "requests that ask every name once,", len(askable), "names")
    sweeps = queue.Queue(); [sweeps.put(t) for t in tasks]

    def sweep_of(pair):
        while time.time() - start < DEADLINE:
            try:
                s, number_, names = sweeps.get_nowait()
            except queue.Empty:
                return
            home = Q.draw(s, number_); body, _ = Q.request("documentation", home, 2026, lambda k: k in real and known(k) and k not in Q.ASK, lambda k: M1[k]["entity"], [])
            for n in names:
                for record in (body.get(Q.PLURAL[M1[n]["entity"]]) or {}).values():
                    record.setdefault(n, {"2026": None})
            for c in pair:
                c.ask(do="api", requests=[body])
            x, y = (c.get() for c in pair); p, q = (r["ok"][0] if "ok" in r else dict(status=0, message="the version ended: " + str(r["error"])[-300:], errors=[], broken={}, values={}) for r in (x, y))
            with lock:
                S, ident = report["sweep"], f"{home['id']}|{len(names)} names|2026"; S["requests"] += 1
                if p["status"] != 200 or q["status"] != 200:
                    if len(names) > 1 and S["requests"] < len(tasks) + 150:   # which name is it?
                        sweeps.put((s, number_, names[:len(names) // 2])); sweeps.put((s, number_, names[len(names) // 2:]))
                    elif len(names) > 1:
                        report["not_done"].append(f"every name once: {len(names)} names in one request that was refused, {names[0]} to {names[-1]}")
                    elif p["status"] == q["status"]:
                        S["null_on_both"][names[0]] = (q["message"] + " " + " ".join(q["errors"]))[:200]
                    else:
                        stop("names", s, 2026, names, *["fine" if r["status"] == 200 else f"HTTP {r['status']} {r['message']} {' '.join(r['errors'])}" for r in (p, q)], ident, dict(state=s, shape=home["shape"]))
                    continue
                for key, u in p["values"].items():
                    name, u, v = key.split("@")[0], flat(u), flat(q["values"].get(key)); v = v + [None] * (len(u) - len(v))
                    if any(hole(i) and hole(j) for i, j in zip(u, v)):
                        S["null_on_both"][name] = (q["broken"].get(name) or p["broken"].get(name) or "no message")[:200]
                    if any(hole(i) != hole(j) for i, j in zip(u, v)):
                        old_lacks = any(hole(i) and not hole(j) for i, j in zip(u, v))
                        stop("names", s, 2026, [name], "no answer: " + p["broken"].get(name, "null or NaN, no message") if old_lacks else "fine", "fine" if old_lacks else "no answer: " + q["broken"].get(name, "null or NaN, no message"), f"{home['id']}|{name}|2026", dict(state=s, shape=home["shape"]))
                    elif moved(u, v):
                        S["other_value"] += 1
                    kind = lambda values: {("yes or no" if isinstance(z, bool) else "number" if isinstance(z, (int, float)) else "text") for z in values if not hole(z)}
                    if kind(u) and kind(v) and kind(u) != kind(v):
                        S["other_form"][name] = [str(u[:3]), str(v[:3])]
                so_far()
    together(sweep_of)
    if not sweeps.empty():
        report["not_done"].append(f"every name once: {sum(len(sweeps.get_nowait()[2]) for _ in range(sweeps.qsize()))} names")
    say("every name once:", {k: v if isinstance(v, int) else len(v) for k, v in report["sweep"].items()}, "| other form:", report["sweep"]["other_form"])
    say("API form done:", report["api"]["requests"], "requests,", report["api"]["moved"], "move; names left out because a version lacks them:", " ".join(sorted(left_out)))

    # 2. the usual sample of the release check
    read = {f: (sites["new"] / f).read_text(errors="replace") for f in {m["file"] for m in M1.values()} if f and not f.startswith("/") and (sites["new"] / f).is_file()}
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
    plain = lambda n: known(n) and M0[n]["input"] and M1[n]["input"] and M0[n]["type"] == M1[n]["type"] and M1[n]["type"] in ("bool", "int", "float", "Enum") and M1[n]["entity"] != "marital_unit" and M1[n]["period"] != "day" and not H.SKIP.match(n) and M0[n]["options"] == M1[n]["options"]
    inputs = [n for n in dict.fromkeys(inputs) if plain(n)]
    everything = sorted(n for n in M1 if plain(n))
    changed_in = sorted({x[1].upper() for f in changed_files for x in [re.search(r"/states/([a-z]{2})/", f)] if x and x[1].upper() in H.STATES})
    supplement, level = collections.defaultdict(set), {n: n[:2].upper() for n in SUPPLEMENTS if n in M1}
    done = dict(level)
    for _ in range(6):
        for n, s in level.items():
            if plain(n):
                supplement[s].add(n)
        level = {w: s for n, s in level.items() for w in re.findall(r"[\"']([a-z]\w+)[\"']", read.get(M1[n]["file"], "")) if w in M1 and w not in done and w[:3] == s.lower() + "_"}
        done.update(level)
    supplement = {s: sorted(v) for s, v in supplement.items()}
    main_outputs = [*dict.fromkeys([n for n in MAIN if known(n)] + [n for n in health if known(n) and comparable(n)])] + TEST_STOP
    entered_names = {n for _, _, g in H.KINDS.values() for _, n, c, _ in g if c} | set(H.ENTERED); report["usual"]["left_out"] = sorted(n for n in entered_names if not known(n))
    say(len(changed_in), "states with changed rules;", len(inputs), "inputs read by them,", len(everything), "plain inputs in all; main results", len(main_outputs), "not in both versions:", [n for n in MAIN if not known(n)])
    entered = lambda h: {n for p in h["people"] for n in p} | {n for d in h["given"].values() for n in d}
    batches, dealt, whole, digest = [], 0, 0, hashlib.sha256()
    for kind, year in [(k, y) for k in ["state_supplement_settings", "unemployment_claims", "changed_states", *H.KINDS, *[f"entered:{n}" for n in H.ENTERED if known(n)], "changed_inputs", "every_input"] for y in YEARS if not KINDS or k in KINDS] if SAMPLE else []:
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
        groups = collections.defaultdict(list)   # homes that enter a calculated variable run apart from the others (policyengine-core#810)
        for i, h in enumerate(settle(h, M1) for h in homes):
            groups[" ".join(sorted(n for n in entered(h) if n not in ("age", "state_code") and not (M0[n]["input"] and M1[n]["input"])))].append((f"{kind}|{year}|{i}", h))
        for key, members in groups.items():
            for a in range(0, len(members), 400):
                whole += len(members[a:a + 400]); digest.update(json.dumps(members[a:a + 400]).encode())
                if SAMPLE > 0 or dealt % SHARDS == SHARD:
                    batches.append((kind, year, key, members[a:a + 400]))
                dealt += 1
    report["usual"]["whole"] = [dealt, whole, digest.hexdigest()[:16]]   # the same in every part, or the parts don't fit together
    if SAMPLE > 0:   # a small trial: some homes of the whole sample
        every = [(k, y, g, m) for k, y, g, members in batches for m in members]
        groups = collections.defaultdict(list)
        for k, y, g, m in random.Random("trial").sample(every, SAMPLE):
            groups[y, g].append(m)
        batches = [("trial", y, g, members) for (y, g), members in groups.items()]
    say(len(batches), "runs of the usual sample on each side,", sum(len(b[3]) for b in batches), "homes")
    splits, both_lack = [240], set()

    def both(pair, homes, year, outputs):
        for c in pair:
            c.ask(do="run", homes=homes, year=year, outputs=outputs)
        return [r["ok"] if "ok" in r else {n: "ERROR " + str(r["error"])[-250:] for n in outputs} for r in (c.get() for c in pair)]

    state_of = lambda h: h["given"]["household"]["state_code"]
    base = lambda k: k.split("@")[0]

    def answers(pair, members, year, outputs, until, read_back=True):
        """For each home: what both versions worked out {result: (old values, new values)}, and what one or both didn't {result: (why the old one, why the new one, homes in that run, whether this is the first of them)}.
        A result that stops is asked again in halves, down to the home that stops it, so it hides nobody else's."""
        x, y = both(pair, [h for _, h in members], year, outputs); found, had = [({}, {}) for _ in members], [r.pop("ENTRIES", None) for r in (x, y)]
        if read_back and None not in had:   # once for each home
            with lock:
                entries("usual", members[0][0], *had)
            read_back = False
        for r, side in ((x, "old"), (y, "new")):   # a program that this version doesn't have pays nothing
            other = y if side == "old" else x
            for k, v in list(r.items()):
                if isinstance(v, str) and v.startswith("ABSENT") and solo.get(k, side) != side:
                    r[k] = [[0.0] * len(row) for row in other[k]] if isinstance(other.get(k), list) else [[0.0] for _ in members]
        bad = {base(k) for r in (x, y) for k, v in r.items() if isinstance(v, str)}
        for k in dict.fromkeys([*x, *y]):
            if base(k) in bad:
                continue
            if k not in x or k not in y:   # by month in one version, by year in the other
                with lock:
                    report["odd"][k] = report["odd"].get(k, 0) + len(members)
                continue
            for (good, _), p, q in zip(found, x[k], y[k]):
                good[k] = (p, q)
        if bad and len(members) > 1 and splits[0] > 0 and time.time() < until and time.time() - start < LAST:
            splits[0] -= 1; middle = len(members) // 2; names = [n for n in outputs if n in bad]
            rest = answers(pair, members[:middle], year, names, until, read_back) + answers(pair, members[middle:], year, names, until, read_back)
            for (good, lost), (more, gone) in zip(found, rest):
                good.update(more); lost.update(gone)
        elif bad:
            why = lambda r, n: next((v for k, v in r.items() if base(k) == n and isinstance(v, str)), "fine")
            for i, (_, lost) in enumerate(found):
                lost.update({n: (why(x, n), why(y, n), len(members), i == 0) for n in bad})
        return found

    def without(year, ident, home, good, lost):
        """Counts the results that a home doesn't get, on one side or on both, and takes them out of what is compared."""
        for k in [k for k, (p, q) in good.items() if any(map(hole, [*p, *q]))]:
            p, q = good.pop(k); one = [sum(hole(i) and not hole(j) for i, j in zip(p, q)), sum(hole(j) and not hole(i) for i, j in zip(p, q))]
            lost[base(k)] = ("no number (NaN)" if one[0] or not one[1] else "fine", "no number (NaN)" if one[1] or not one[0] else "fine", 1, True)
        for n, (a, b, size, first) in lost.items():
            if (a == "fine") != (b == "fine"):
                stop("usual", state_of(home), year, [n], a, b, ident + ("" if size == 1 else f" (one or more of {size} homes in one run)"), home, first)
            else:
                report["usual"]["lost"][n] = report["usual"]["lost"].get(n, 0) + 1
        for why in {re.sub(r"h\d+\w*|[\d.]+", "#", b)[:200] for a, b, *_ in lost.values() if a != "fine" and b != "fine"}:
            report["refused"][why] += 1
        if any(a != "fine" and b != "fine" for a, b, *_ in lost.values()):
            both_lack.add(ident); report["usual"]["lost_homes"] = len(both_lack)

    def check(pair, kind, year, key, members):
        until = time.time() + 900; got = answers(pair, members, year, main_outputs, until); found = {}
        with lock:
            U = report["usual"]; asked = U["asked"].setdefault(str(year), {}); U["homes"] += len(members)
            for i, ((ident, home), (good, lost)) in enumerate(zip(members, got)):
                without(year, ident, home, good, lost)
                for n in {base(k) for k in good}:
                    asked[n] = asked.get(n, 0) + 1
                change = {k: v for k, v in good.items() if moved(*v)}
                if change:
                    found[i] = change
        if not found:
            return
        order = sorted(found); states = {state_of(members[i][1]) for i in order}; taxes = {state_of(members[i][1]) for i in order if "state_income_tax" in found[i]}
        detail = [n for n in sorted(parts | set(solo)) if n not in main_outputs and n not in belongs.values() and (not prefix(n) or prefix(n) in states)] + [n for n in sorted(pieces - parts) if prefix(n) in taxes]
        more = answers(pair, [members[i] for i in order], year, detail, until)
        with lock:
            for i, (good, lost) in zip(order, more):
                ident, home = members[i]; s = state_of(home); mine = lambda k: not prefix(base(k)) or prefix(base(k)) == s
                good, lost = {k: v for k, v in good.items() if mine(k)}, {k: v for k, v in lost.items() if mine(k)}; without(year, ident, home, good, lost)
                merged = {}
                for k, v in {**found[i], **{k: v for k, v in good.items() if moved(*v)}}.items():   # three months of one yes or no are one result
                    merged.setdefault(base(k), v)
                note("usual", year, s, ident, home, merged)

    work = queue.Queue()
    for batch in batches:
        work.put(batch)

    def homes_of(pair):
        while time.time() - start < DEADLINE:
            try:
                kind, year, key, members = work.get_nowait()
            except queue.Empty:
                return
            began = time.time(); check(pair, kind, year, key, members); name = f"{kind}|{year}"
            with lock:
                report["usual"]["counts"][name] = report["usual"]["counts"].get(name, 0) + len(members); so_far()
            say(kind, year, key[:60], len(members), "homes,", round(time.time() - began), "s, GB", pair[0].gb, pair[1].gb, "; moved so far", sum(report["usual"]["moved"].values()))
    together(homes_of)
    if not work.empty():
        rest = [work.get_nowait() for _ in range(work.qsize())]
        report["not_done"].append(f"usual: {len(rest)} runs, {sum(len(b[3]) for b in rest)} homes: " + ", ".join(sorted({f"{k} {y}" for k, y, _, _ in rest}))[:600])
    report["starts"] = [[a.starts, b.starts] for a, b in pairs]; report["peak_gb"] = [[a.peak, b.peak] for a, b in pairs]; report["splits_left"] = splits[0]; report["seconds"] = round(time.time() - start)
    length = save(f"part{SHARD}.json"); (OUT / f"so-far{SHARD}.json").unlink(missing_ok=True)
    say("most memory of each version", report["peak_gb"], "GB; begun", report["starts"], "times; entries that a version doesn't hold as entered:", report["entries"], "| results in one version only by month:", report["odd"])
    say("results that both versions refuse, by homes:", report["usual"]["lost_homes"], dict(sorted(report["usual"]["lost"].items(), key=lambda x: -x[1])[:12]), "| whole sample", report["usual"]["whole"])
    for s in sorted(report["stops"].values(), key=lambda s: -s["homes"])[:40]:
        print("STOP", s["sample"], s["side"], s["homes"], "to", s["at_most"], "homes", s["states"][:10], s["results"][:6], "| before:", s["before"][:200], "| after:", s["after"][:200], "| first:", s["first"])
    for sample in ("api", "usual"):
        for y, names in sorted(report[sample]["change"].items()):
            rows = sorted(names.items(), key=lambda x: -len(x[1]))[:14]
            print(sample, y, "; ".join(f"{n} {len(v)} (of {report[sample]['asked'].get(y, {}).get(n, '-')}), largest {max(v, key=abs)}" for n, v in rows))
    say("done:", report["api"]["requests"], "requests,", sum(report["api"]["moved"].values()), "move;", report["usual"]["homes"], "homes of the usual sample,", sum(report["usual"]["moved"].values()), "move;", sum(s["homes"] for s in report["stops"].values()), "answers stop on one side only;", length, "characters back; not done:", report["not_done"])


if __name__ == "__main__":
    main()
