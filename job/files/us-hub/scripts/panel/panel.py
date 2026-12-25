"""Before and after on households that weren't written for the change.

Runs on a GitHub runner. BASE is main's commit, the checkout is the change. Random households with a fixed seed are worked out by both.
Every household that moves is then cut down to the inputs that make it move, so the report says which kinds of households, years and
options move. Environment: BASE, YEARS (default 2022 2024 2025 2026 2027), COUNT (households a year, default 600), STATES, EXTRA (more outputs)."""
import collections, json, os, pathlib, random, re, subprocess, sys, time

REPO = next(p for p in sys.path if (pathlib.Path(p) / "policyengine_us").is_dir())
CORE = next(p for p in sys.path if "/runtime/core-" in p)
OUT = pathlib.Path("out", os.environ.get("PANEL", "trial")); OUT.mkdir(parents=True, exist_ok=True)
BASE = os.environ.get("BASE", "")
YEARS = [int(y) for y in os.environ.get("YEARS", "2022 2024 2025 2026 2027").split()]
COUNT = int(os.environ.get("COUNT", "600"))
STATES = os.environ.get("STATES", "").split()
EXTRA = os.environ.get("EXTRA", "").split()
HERE = pathlib.Path(__file__).resolve().parent
OLD = "/w/base-tree"
start = time.time()
say = lambda *a: print(f"[{time.time() - start:5.0f} s]", *a, flush=True)


def fetch(where, sha):
    """A version in a store of its own: a second shallow fetch into the checkout sometimes fails."""
    subprocess.run(["git", "init", "-q", where], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", where, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    subprocess.run(["git", "-C", where, "checkout", "-q", "FETCH_HEAD"], check=True)


fetch(OLD, BASE)
if os.environ.get("CHANGE"):  # the change is on GitHub, so one checkout here can carry the run for any pull request
    REPO = "/w/change-tree"
    fetch(REPO, os.environ["CHANGE"])


def tree(where):
    lines = subprocess.run(["git", "-C", where, "ls-tree", "-r", "HEAD"], check=True, capture_output=True, text=True).stdout.splitlines()
    return {x.split("\t")[1]: x.split()[2] for x in lines}


T0, T1 = tree(OLD), tree(REPO)


class Child:
    def __init__(self, repo):
        code = f"import sys,runpy; sys.path[:0]=[{CORE!r},{repo!r}]; sys.argv=['child',{repo!r}]; runpy.run_path({str(HERE / 'panel_child.py')!r}, run_name='__main__')"
        self.p = subprocess.Popen([sys.executable, "-I", "-B", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ))

    def ask(self, **what):
        self.p.stdin.write(json.dumps(what) + "\n"); self.p.stdin.flush()

    def get(self):
        line = self.p.stdout.readline()
        if not line:
            sys.exit(f"a version stopped with code {self.p.wait()}")
        reply = json.loads(line)
        if "error" in reply:
            sys.exit(reply["error"])
        return reply["ok"]


old, new = Child(OLD), Child(REPO)
old.ask(do="meta"); new.ask(do="meta")
M0, M1 = old.get(), new.get()
say("both versions loaded:", len(M0), "and", len(M1), "variables")

# Which variables does the change touch, and which inputs do they read?
changed = [f for f in sorted({f for f in T0.keys() | T1.keys() if T0.get(f) != T1.get(f)}) if f.startswith("policyengine_us/") and "/tests/" not in f]
by_file = collections.defaultdict(list)
read = lambda f, root=REPO: (pathlib.Path(root) / f).read_text(errors="replace") if (pathlib.Path(root) / f).is_file() else ""
sources = {str(p.relative_to(REPO)): p.read_text(errors="replace") for p in sorted(pathlib.Path(REPO, "policyengine_us/variables").rglob("*.py"))}
for f, text in sources.items():
    for name in re.findall(r"^class (\w+)\(", text, re.M):
        if name in M1:
            by_file[f].append(name)
            M1[name]["file"] = f
touched = {n for f in changed for n in by_file.get(f, [])}
lists = set()
for f in [f for f in changed if "/parameters/" in f and f.endswith(".yaml")]:
    parts = pathlib.PurePosixPath(f.replace("policyengine_us/parameters/", "")).with_suffix("").parts
    leaf = parts[-1] if parts[-1] != "index" else parts[-2]
    lists |= set(re.findall(r"^\s*- ([a-z]\w+)\s*$", read(f) + read(f, OLD), re.M)) & set(M1)
    for g, text in sources.items():
        for depth in range(len(parts), min(5 if parts[1] == "states" else 3, len(parts)) - 1, -1):
            if ".".join(parts[:depth]) in text:  # the formula may take the rest of the path in later steps
                if all(re.search(rf"\b{re.escape(x)}\b", text) for x in {*parts[depth:], leaf} - {"index"}):
                    touched |= set(by_file[g])
                break


def names_in(text):
    found = {w for w in re.findall(r"[\"']([a-z]\w+)[\"']", text) if w in M1}
    for path in re.findall(r"gov(?:\.\w+){2,}", text):
        found |= set(re.findall(r"^\s*- ([a-z]\w+)\s*$", read("policyengine_us/parameters/" + path.replace(".", "/") + ".yaml"), re.M)) & set(M1)
    return found


level, seen, order = set(touched) | lists, set(touched) | lists, []
for depth in range(4):
    order += sorted(n for n in level if M1[n]["input"])
    level = {w for n in level if not M1[n]["input"] for w in names_in(sources.get(M1[n]["file"], ""))} - seen
    seen |= level
strict = lambda n: n in M0 and n in M1 and M0[n]["input"] and M1[n]["input"] and M1[n]["type"] in ("bool", "int", "float", "Enum") and M1[n]["entity"] in ("person", "tax_unit", "spm_unit", "household", "family")
SKIP = re.compile(r"^(age|state_\w+|.*_id|person_\w+|.*weight.*|.*_fips|in_\w+|snap_\w*unrounded|.*reported.*|ss_calculator_.*|.*_is_\w*input.*|county\w*|birth_year)$")
target = [n for n in dict.fromkeys(order) if strict(n) and not SKIP.match(n)][:220]
CORE_INPUTS = [n for n in """employment_income_before_lsr self_employment_income_before_lsr social_security_retirement social_security_disability social_security_survivors
taxable_private_pension_income taxable_interest_income tax_exempt_interest_income qualified_dividend_income non_qualified_dividend_income long_term_capital_gains_before_response short_term_capital_gains
rental_income unemployment_compensation child_support_received child_support_expense alimony_income is_disabled is_blind is_pregnant is_full_time_student is_veteran
weekly_hours_worked_before_lsr pre_subsidy_rent pre_subsidy_childcare_expenses real_estate_taxes home_mortgage_interest charitable_cash_donations
other_medical_expenses health_insurance_premiums_without_medicare_part_b spm_unit_cash_assets immigration_status has_esi meets_ssi_disability_criteria""".split() if n in M1 and strict(n)]
if not STATES:
    found = {m[1].upper() for f in changed for m in [re.search(r"/states/([a-z]{2})/", f)] if m}
    federal = [f for f in changed if not re.search(r"/states/[a-z]{2}/", f)]
    STATES = sorted(found) if found and not federal else [s for s in M1["state_code"]["options"] if s not in ("AA", "AE", "AP", "GU", "PR", "VI", "MP", "PW", "FM", "MH", "AS")]
    if found and not federal:
        STATES = STATES * 9 + ["TX", "NY", "CA"][: max(1, len(found))]
    elif found:
        STATES += sorted(found) * 6
say(len(changed), "changed files,", len(touched), "variables touched,", len(target), "inputs read by them, states:", " ".join(sorted(set(STATES)))[:200])

seed = random.Random(20261225)
AGES = [0, 1, 3, 5, 6, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 24]


def value(name):
    m = M1[name]; r = seed.random()
    if m["type"] == "bool":
        return not m["default"]
    if m["type"] == "Enum":
        return seed.choice([o for o in m["options"] if o != m["default"]] or m["options"])
    if m["type"] == "int" and "currency" not in m["unit"]:
        return seed.choice([1, 1, 2, 3, 4, 6, 12])
    if "currency" in m["unit"]:
        amount = seed.lognormvariate(8.6, 1.3) if "asset" in name or "value" in name else seed.lognormvariate(8.9, 1.2)
        amount = round(amount, 2) if r < 0.15 else float(round(amount, -2) if r < 0.6 else round(amount))
        return -amount if r > 0.93 and re.search("self_employment|capital_gain|rental|partnership|farm", name) else amount
    if "hour" in m["unit"] or "hours" in name:
        return float(seed.choice([5, 10, 19, 20, 30, 35, 40]))
    if "years" in name:
        return float(seed.choice([0, 1, 4, 5, 10]))
    if m["unit"] == "/1" or re.search("share|rate|fraction|percent", name):
        return round(seed.random(), 2)
    return float(seed.choice([1, 2, 3, 6, 12]))


def home():
    adults = seed.choice([1, 1, 2, 2, 2, 3]); children = seed.choice([0, 0, 1, 1, 2, 3])
    ages = [seed.choice([18, 19, 20, 21, 25, 30, 35, 40, 45, 50, 55, 59, 60, 62, 64, 65, 66, 67, 70, 75, 80]) for _ in range(adults)]
    ages += [seed.choice(AGES) for _ in range(children)]
    married = adults >= 2 and seed.random() < 0.6
    people = [{"age": a} for a in ages]
    units = [[0, 1] + list(range(adults, len(ages)))] if married else [[0] + list(range(adults, len(ages)))]
    units += [[i] for i in range(2 if married else 1, adults)]
    marital = [[0, 1]] if married else [[0]]
    marital += [[i] for i in range(2 if married else 1, len(ages))]
    given = {"household": {"state_code": seed.choice(STATES)}}
    chance = min(0.4, 9 / max(1, len(target)))
    for names, p in ((CORE_INPUTS, 0.13), (target, chance)):
        for n in names:
            entity = M1[n]["entity"]
            if entity == "person":
                for i, person in enumerate(people):
                    money = "currency" in M1[n]["unit"]
                    q = 0.55 if n == "employment_income_before_lsr" and i < adults else p * (0.25 if money and ages[i] < 15 else 1)
                    if n == "is_pregnant" and not 14 <= ages[i] <= 50:
                        continue
                    if seed.random() < q:
                        person[n] = value(n)
            elif seed.random() < p:
                given.setdefault(entity, {})[n] = value(n)
    return {"people": people, "tax_unit": units, "marital_unit": marital, "given": given}


FINAL = """household_net_income income_tax state_income_tax employee_payroll_tax self_employment_tax snap tanf ssi state_supplement wic medicaid medicaid_enrolled chip aca_ptc
free_school_meals child_care_subsidies spm_unit_benefits spm_unit_taxes household_benefits household_tax""".split()
readers = {n for f, text in sources.items() if "/variables/" in f and any(f"\"{t}\"" in text for t in list(touched)[:60]) for n in by_file[f]}
fits = lambda n: n in M0 and n in M1 and not (M0[n]["input"] and M1[n]["input"]) and M1[n]["type"] in ("bool", "int", "float", "Enum") and M0[n]["entity"] == M1[n]["entity"] and M0[n]["period"] == M1[n]["period"]
outputs = [n for n in dict.fromkeys([*FINAL, *EXTRA, *sorted(touched), *sorted(readers)[:40]]) if fits(n)][:130]
say(len(outputs), "results compared, of them", len([n for n in touched if n in M1 and n not in M0]), "new variables only in the change")


def both(homes, year, names):
    old.ask(do="run", households=homes, year=year, outputs=names); new.ask(do="run", households=homes, year=year, outputs=names)
    return old.get(), new.get()


def differs(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) > max(0.011, 1e-6 * abs(float(a)))
        except (TypeError, ValueError):
            return True
    return a != b


def moves(a, b, keys=None):
    """household -> list of results that moved"""
    found = collections.defaultdict(list)
    for key in keys or a:
        x, y = a[key], b[key]
        if isinstance(x, str) or isinstance(y, str):
            if x != y:
                found[-1].append(f"{key}: before {x if isinstance(x, str) else 'fine'}; after {y if isinstance(y, str) else 'fine'}")
            continue
        for h, (p, q) in enumerate(zip(x, y)):
            if any(differs(i, j) for i, j in zip(p, q)):
                found[h].append(key)
    return found


def parts(homestead):
    """every input that can be left out, as (place, name)"""
    out = [(("person", i), n) for i, p in enumerate(homestead["people"]) for n in p if n != "age"]
    return out + [((e, 0), n) for e, d in homestead["given"].items() for n in d if n != "state_code"]


def without(homestead, gone):
    copy = json.loads(json.dumps(homestead))
    for (entity, i), n in gone:
        (copy["people"][i] if entity == "person" else copy["given"][entity]).pop(n, None)
    return copy


report, tables, errors, examples, dead, alive = [], collections.defaultdict(dict), [], [], collections.Counter(), collections.defaultdict(int)
final_only = [n for n in FINAL if n in outputs]
for year in YEARS:
    homes = [home() for _ in range(COUNT)]
    a, b = both(homes, year, outputs)
    for key, rows in a.items():
        if isinstance(rows, str):
            dead[f"{key.split('@')[0]}: {rows[:200]}"] += 1
        else:
            alive[key.split("@")[0]] += sum(any(x not in (0, 0.0, False, "NONE", "") for x in row) for row in rows)
    say(year, "results with an error on main:", sum(isinstance(x, str) for x in a.values()), "of", len(a))
    if sum(isinstance(x, str) for x in a.values()) > len(a) / 4:
        print("\n".join(k for k, _ in dead.most_common(8)))
        sys.exit("too many results fail on main, so the panel says nothing")
    found = moves(a, b)
    errors += [f"{year}: {e}" for e in found.pop(-1, [])]
    for keys in found.values():
        for key in keys:
            tables[key.split("@")[0]][year] = tables[key.split("@")[0]].get(year, set())
    for h, keys in found.items():
        for key in keys:
            tables[key.split("@")[0]][year].add(h)
    say(year, len(found), "of", COUNT, "households move")
    # Cut the movers down. Those that move a final result first.
    movers = sorted(found, key=lambda h: (not any(k.split("@")[0] in final_only for k in found[h]), len(parts(homes[h]))))[:45]
    if not movers:
        continue
    keyof = {h: next((k for k in found[h] if k.split("@")[0] in final_only and not k.startswith(("household_", "spm_unit_"))), found[h][0]) for h in movers}
    names = sorted({k.split("@")[0] for k in keyof.values()})
    variants, tag = [], []
    for h in movers:
        for part in parts(homes[h]):
            variants.append(without(homes[h], [part])); tag.append((h, part))
    need = {h: [] for h in movers}
    if variants:
        x, y = both(variants, year, names)
        for i, (h, part) in enumerate(tag):
            if not moves({"k": [x[keyof[h]][i]]}, {"k": [y[keyof[h]][i]]}):
                need[h].append(part)
    small = {h: without(homes[h], [p for p in parts(homes[h]) if p not in need[h]]) for h in movers}
    x, y = both([small[h] for h in movers], year, names)
    # Two inputs can each make a household move, and then none looks needed alone. Those are cut in halves instead.
    hard = [h for i, h in enumerate(movers) if not moves({"k": [x[keyof[h]][i]]}, {"k": [y[keyof[h]][i]]})]
    gone, left, size = {h: [] for h in hard}, {h: parts(homes[h]) for h in hard}, {}
    for h in hard:
        size[h] = max(1, len(left[h]) // 2)
    for _ in range(40):
        active = [h for h in hard if left[h]]
        if not active:
            break
        tried = {h: left[h][: size[h]] for h in active}
        p, q = both([without(homes[h], gone[h] + tried[h]) for h in active], year, names)
        for i, h in enumerate(active):
            if moves({"k": [p[keyof[h]][i]]}, {"k": [q[keyof[h]][i]]}):
                gone[h] += tried[h]; left[h] = left[h][size[h]:]
            elif size[h] == 1:
                need[h].append(tried[h][0]); left[h] = left[h][1:]
            else:
                size[h] = max(1, size[h] // 2)
    for h in hard:
        if not left[h]:
            need[h] = [t for t in parts(homes[h]) if t not in gone[h]]; small[h] = without(homes[h], gone[h])
    if hard:
        x, y = both([small[h] for h in movers], year, names)
    for i, h in enumerate(movers):
        k = keyof[h]; whole = bool(moves({"k": [x[k][i]]}, {"k": [y[k][i]]}))
        shown = small[h] if whole else homes[h]
        before, after = (x[k][i], y[k][i]) if whole else (a[k][h], b[k][h])
        examples.append(dict(year=year, result=k, before=before, after=after, cut=whole, household=shown, needed=sorted({n for _, n in need[h]}), all=found[h][:12]))
kinds = collections.defaultdict(list)
for e in examples:
    ages = sorted((p["age"] for p in e["household"]["people"]), reverse=True)
    e["state"] = e["household"]["given"]["household"]["state_code"]
    kinds[(e["result"].split("@")[0], e["state"], ", ".join(e["needed"]) or "nothing but ages and family", e["cut"])].append(e)


def show(e):
    people = "; ".join(f"{p['age']}" + ("" if len(p) == 1 else " (" + ", ".join(f"{k}: {v}" for k, v in p.items() if k != "age") + ")") for p in e["household"]["people"])
    rest = "; ".join(f"{n}: {v}" for d in e["household"]["given"].values() for n, v in d.items() if n != "state_code")
    couple = "married" if len(e["household"]["marital_unit"][0]) == 2 else "not married"
    return f"{e['year']}, {e['state']}, {couple}, ages {people}" + (f"; {rest}" if rest else "")


lines = [f"# Before and after on {COUNT} random households a year", "",
         f"Main {BASE[:12]} against the change {os.environ.get('CHANGE', '')[:12]}, policyengine-core {pathlib.Path(CORE).name[5:]}. Years {', '.join(map(str, YEARS))}. States: {' '.join(sorted(set(STATES)))}. Fixed seed; the households aren't written for this change. {len(target)} inputs that the changed variables read are switched on at random.", ""]
lines += ["## Which results move", "", "| Result | " + " | ".join(map(str, YEARS)) + " |", "|---|" + "---:|" * len(YEARS)]
for name in [n for n in outputs if n in tables]:
    lines.append(f"| {name} | " + " | ".join(str(len(tables[name].get(y, []))) for y in YEARS) + " |")
if not tables:
    lines.append("| none | " + " | ".join("0" for _ in YEARS) + " |")
lines += ["", "Compared and never moved, with the number of households and months where main gives something: " + (", ".join(f"{n} ({alive[n]})" for n in outputs if n not in tables) or "none"), ""]
if dead:
    lines += ["Couldn't be worked out on main in some year: " + "; ".join(k[:160] for k, _ in dead.most_common(10)), ""]
if errors:
    lines += ["## Errors on one side only", "", *[f"- {e[:400]}" for e in errors[:20]], ""]
lines += ["## Kinds of households that move", "", "Each household was cut down to the inputs without which it doesn't move. \"Not cut\" means that the cutting didn't end, so the whole household is shown.", ""]
for (result, state, needed, whole), group in sorted(kinds.items(), key=lambda kv: (-len(kv[1]), kv[0][0]))[:60]:
    e = min(group, key=lambda e: len(json.dumps(e["household"])))
    lines.append(f"- **{result}, {state}** ({len(group)} of {len(examples)} looked at, years {', '.join(map(str, sorted({g['year'] for g in group})))}): moves because of **{needed}**{'' if whole else ' (not cut)'}. {show(e)[:900]}. Before {e['before']}, after {e['after']}.")
(OUT / "panel.md").write_text("\n".join(lines) + "\n")
(OUT / "panel.json").write_text(json.dumps(dict(base=BASE, years=YEARS, count=COUNT, target=target, touched=sorted(touched), outputs=outputs, errors=errors, examples=examples)))
say("done")
print("\n".join(lines)[:9000])
