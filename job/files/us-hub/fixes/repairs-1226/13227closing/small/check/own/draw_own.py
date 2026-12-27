"""On a GitHub runner: made-up Kentucky couples, the reader's own calculation of the lawful payment, main against the new commit.
Prints counts and at most 60 rows."""
import json, pathlib, random, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent
KINDS = ["PCH", "FCH", "CIS", "CARETAKER", "NONE"]
STANDARD = {"PCH": 1610, "FCH": 1166, "CIS": 1514}


# ------------------------------------------------ the rules, written from the texts
def ssi_countable(unearned, wages):  # 20 CFR 416.1112, 416.1124
    general_left = 20 - min(20, unearned)
    return unearned - min(20, unearned) + max(0, wages - general_left - 65) / 2


def ky_countable(unearned, wages):  # 921 KAR 2:015 section 8(8); MS 2000 C
    return unearned + max(0, wages - 65) / 2


def same_household(first_day):  # 20 CFR 416.1801(c), 416.1132(a), 416.201
    a, b = first_day
    if a == "PCH" or b == "PCH":
        return False
    return (a == "FCH") == (b == "FCH")


def ssi(home):
    u, w, gets = home["u"], home["w"], home["gets"]
    own = [max(0, 994 - ssi_countable(u[i], w[i])) for i in (0, 1)]
    if not same_household(home["first_day"]):
        return [own[i] if gets[i] else 0 for i in (0, 1)]
    if all(gets):
        return [max(0, 1491 - ssi_countable(sum(u), sum(w))) / 2] * 2
    amounts = [0, 0]
    for i in (0, 1):
        if gets[i]:
            j = 1 - i
            amounts[i] = own[i]
            if u[j] + w[j] > 497:  # 20 CFR 416.1163(d)(2), (e)(2)
                amounts[i] = min(own[i], max(0, 1491 - ssi_countable(sum(u), sum(w))))
    return amounts


def payment(home, s):
    now, was, u, w = home["now"], home["first_day"], home["u"], home["w"]
    couple = ky_countable(sum(u), sum(w)) + sum(s)
    single = [ky_countable(u[i], w[i]) + s[i] for i in (0, 1)]
    if now == ["CARETAKER", "CARETAKER"]:
        return [max(0, 1606 - couple) / 2] * 2
    pay = [0, 0]
    for i in (0, 1):
        j, k = 1 - i, now[i]
        if k == "CARETAKER":
            pay[i] = 1552 - couple
        elif k != "NONE":
            if now[i] == now[j]:  # C.2
                start = "NONE" in was or "CARETAKER" in was
            elif k in ("PCH", "FCH"):  # D.1, E
                start = not ({"PCH", "FCH"} & set(was))
            else:  # G.1
                start = was[i] != "CIS"
            pay[i] = STANDARD[k] - (couple / 2 if start else single[i])
    if now[0] == now[1] and min(pay) <= 0:  # C.5
        pay = [STANDARD[now[0]] - couple / 2] * 2
    return [max(0, x) for x in pay]


# ------------------------------------------------ households
R = random.Random(20261227)


def yearly():
    """Social Security and wages a year, in cents."""
    ss = 0 if R.random() < 0.25 else R.choice([R.randrange(100000, 1200000), R.randrange(800000, 2100000), R.randrange(1900000, 3900000)])
    wages = 0 if R.random() < 0.7 else R.choice([R.randrange(5000, 100000), R.randrange(100000, 4500000)])
    return ss, wages


def home(now, first_day, gets=(True, True), entered=None):
    (sa, wa), (sb, wb) = yearly(), yearly()
    return dict(now=list(now), first_day=list(first_day), ss=[sa, sb], wages=[wa, wb], u=[sa / 1200, sb / 1200], w=[wa / 1200, wb / 1200], gets=list(gets), entered=entered)


def pick_pair():
    while True:
        p = [R.choice(KINDS), R.choice(KINDS)]
        if p != ["NONE", "NONE"]:
            return p


def take():
    return [R.random() > 0.1, R.random() > 0.1]


def could_have_ssi(n, gets, entered):
    out = []
    while len(out) < n:
        h = home(["FCH", "FCH"], ["FCH", "FCH"])
        if min(ssi(h)) > 0:
            h.update(gets=list(gets), entered=entered)
            out.append(h)
    return out


GROUPS = {
    "A January, December entered for everyone": ("january", [home(pick_pair(), R.choice([["NONE", "NONE"], ["NONE", "NONE"], [R.choice(KINDS), R.choice(KINDS)]]), take()) for _ in range(1500)]),
    "B the same couples' February": ("february", None),
    "C family care home, SSI entered for one, the other gets none and nothing says so": ("year", could_have_ssi(500, (True, False), "first")),
    "D family care home, SSI entered for one, the other's left out": ("year", could_have_ssi(500, (True, True), "first")),
    "E family care home, SSI entered for one, the other's take-up entered as false": ("year", could_have_ssi(500, (True, False), "first and take-up")),
    "F whole year in one arrangement each, nothing entered for SSI": ("year", [(lambda p: home(p, p, take()))(pick_pair()) for _ in range(1500)]),
}
later = []
for h in GROUPS["A January, December entered for everyone"][1]:
    h = dict(h, first_day=list(h["now"]))
    later.append(h)
GROUPS["B the same couples' February"] = ("february", later)


def situation(mode, homes, before):
    s = {k: {} for k in ("people", "households", "marital_units", "tax_units", "spm_units", "families")}
    for n, h in enumerate(homes):
        s_law, names = ssi(h), []
        for i in (0, 1):
            p = {"age": {"2025": 72, "2026": 72}, "social_security_retirement": {"2026": h["ss"][i] / 100}, "employment_income": {"2026": h["wages"][i] / 100}}
            said = h["entered"] != "first"
            if not h["gets"][i] and said:
                p["takes_up_ssi_if_eligible"] = {"2026": False}
            if h["entered"] and i == 0:
                p["ssi"] = {"2026-06": round(s_law[0], 2)}
            if mode == "year":
                p["ky_ssp_category"] = {f"2026-{m:02d}": h["now"][i] for m in range(1, 13)}
            else:
                p["ky_ssp_category"] = {"2025-12": before[n][i], "2026-01": h["now"][i], "2026-02": h["now"][i]}
            names.append(f"p{n}_{i}")
            s["people"][names[-1]] = p
        for k in s:
            if k != "people":
                s[k][f"{k}{n}"] = {"members": names}
        s["households"][f"households{n}"]["state_code"] = {"2025": "KY", "2026": "KY"}
    return s


MONTH = {"year": "2026-06", "january": "2026-01", "february": "2026-02"}
if len(sys.argv) > 1 and sys.argv[1] == "work":
    from policyengine_us import Simulation
    december = [h["first_day"] for h in GROUPS["A January, December entered for everyone"][1]]
    out = {}
    for name, (mode, homes) in GROUPS.items():
        began = time.time()
        sim = Simulation(situation=situation(mode, homes, december))
        out[name] = {v: [float(x) for x in sim.calculate(v, MONTH[mode])] for v in ("ky_ssp", "ssi")}
        print("  ", name, round(time.time() - began), "s", flush=True)
    pathlib.Path(sys.argv[2]).write_text(json.dumps(out))
    sys.exit(0)

for now, first_day, u, gets, hand in (
    (["CIS", "NONE"], ["NONE", "NONE"], [800, 2200], [True, True], [14, 0]),
    (["CIS", "NONE"], ["CIS", "NONE"], [800, 2200], [True, True], [714, 0]),
    (["PCH", "FCH"], ["NONE", "NONE"], [1900, 700], [True, True], [310, 0]),
    (["PCH", "FCH"], ["PCH", "FCH"], [1900, 700], [True, True], [0, 152]),
    (["PCH", "PCH"], ["PCH", "PCH"], [1300, 500], [True, True], [310, 596]),
    (["FCH", "FCH"], ["FCH", "FCH"], [0, 700], [True, True], [760.5, 60.5]),
    (["FCH", "FCH"], ["FCH", "FCH"], [0, 700], [True, False], [355, 466]),
    (["CARETAKER", "NONE"], ["CARETAKER", "NONE"], [600, 300], [True, True], [41, 0]),
):
    h = dict(now=now, first_day=first_day, u=u, w=[0, 0], gets=gets)
    assert payment(h, ssi(h)) == hand, (now, first_day, u, payment(h, ssi(h)), hand)
print("the calculation matches the 8 couples worked out by hand", flush=True)
BASE = (HERE / "base").read_text().split()[0]


def sh(*a):
    return subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True).stdout.strip()


ANSWERS = {}
for label in ("main", "now"):
    tree = f"/w/own-{label}"
    sh("git", "init", "-q", tree)
    for _ in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", BASE]).returncode:
            break
        time.sleep(20)
    sh("git", "-C", tree, "checkout", "-q", "FETCH_HEAD")
    if label == "now":
        sh("git", "-C", tree, "apply", "--index", HERE / "change.patch")
        have = sh("git", "-C", tree, "write-tree")
        assert have == (HERE / "tree.txt").read_text().split()[0], "another tree"
        print("now = main plus the change, tree", have, flush=True)
    me = str(pathlib.Path(__file__).resolve())
    code = f"import sys\nsys.path[:0] = [{CORE!r}, {tree!r}]\nsys.argv = [{me!r}, 'work', '/w/own-{label}.json']\nexec(compile(open({me!r}).read(), {me!r}, 'exec'), {{'__name__': '__main__', '__file__': {me!r}}})"
    print("##", label, flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True)
    ANSWERS[label] = json.loads(pathlib.Path(f"/w/own-{label}.json").read_text())

gap = lambda x, y: abs(x[0] - y[0]) + abs(x[1] - y[1])
shown = 0
for name, (mode, homes) in GROUPS.items():
    c = dict.fromkeys(["right in both", "only now", "only main", "neither", "moved", "further by spouse", "further in total", "nearer by spouse", "neither, explained by the model's larger SSI", "neither, caretakers with one SSI on main's payment"], 0)
    worst, rows = 0, []
    for n, h in enumerate(homes):
        s = ssi(h)
        due = payment(h, s)
        x, y = (ANSWERS[l][name]["ky_ssp"][2 * n:2 * n + 2] for l in ("main", "now"))
        model = ANSWERS["now"][name]["ssi"][2 * n:2 * n + 2]
        a, b = gap(x, due) < 0.02, gap(y, due) < 0.02
        c[["neither", "only now", "only main", "right in both"][2 * a + b]] += 1
        c["moved"] += gap(x, y) > 0.02
        d, t = gap(y, due) - gap(x, due), abs(sum(y) - sum(due)) - abs(sum(x) - sum(due))
        c["further by spouse"] += d > 0.02
        c["nearer by spouse"] += d < -0.02
        c["further in total"] += t > 0.02
        worst = max(worst, d, t)
        if not a and not b:
            if all(h["gets"]) and gap(payment(h, [max(p, q) for p, q in zip(s, model)]), y) < 0.02:
                c["neither, explained by the model's larger SSI"] += 1
            elif h["now"] == ["CARETAKER"] * 2 and gap(x, y) < 0.02:
                c["neither, caretakers with one SSI on main's payment"] += 1
        if d > 0.02 or t > 0.02 or (a and not b):
            rows.append((d, t, n, due, x, y))
    print(f"\n## {name}: {len(homes)} couples, {MONTH[mode]}")
    print("  ", {k: v for k, v in c.items() if v}, "most further", round(worst, 2))
    for d, t, n, due, x, y in sorted(rows, reverse=True)[:8]:
        if shown < 60:
            shown += 1
            print("   ", round(d, 2), round(t, 2), {k: homes[n][k] for k in ("now", "first_day", "ss", "wages", "gets", "entered")}, "law", [round(v, 2) for v in due], "main", [round(v, 2) for v in x], "now", [round(v, 2) for v in y])
print("SUMMARY done")
