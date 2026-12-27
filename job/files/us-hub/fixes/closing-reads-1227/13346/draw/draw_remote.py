"""On a GitHub runner: draw families, calculate them at two commits, compare there, print counts and at most 60 rows."""
import json, os, pathlib, subprocess, sys, time
import numpy as np

HEAD, BASE = "95339b3a3bdf1494f8c01743c139746ab1f85743", "2da47235409721651cc6bdd3bf6c3c46d9f05461"
MONTHS = [f"{y}-{m:02d}" for y in (2026, 2027, 2028) for m in range(1, 13)]
YEARS = ["2026", "2027", "2028"]


def draw(seed, n):
    r = np.random.default_rng(seed)
    fams = []
    for i in range(n):
        plain = r.random() < 0.6
        adults = 1 if r.random() < 0.55 else 2
        kids = int(r.choice([1, 2, 3, 4, 6], p=[0.45, 0.3, 0.15, 0.06, 0.04]))
        ages = [int(a) for a in r.integers(0, 7, kids)]
        days = [[int(d) for d in r.choice([0, 10, 16, 20, 22], 3 if r.random() < 0.2 else 1, p=[0.1, 0.1, 0.3, 0.3, 0.2])] for _ in range(kids)]
        days = [d if len(d) == 3 else d * 3 for d in days]
        stars = [str(s) for s in r.choice(["STAR_1", "STAR_3", "STAR_5"], kids)]
        size = adults + kids
        factor = {2: .68, 3: .84, 4: 1., 5: 1.16, 6: 1.32, 7: 1.35, 8: 1.38}[size]
        base = 96528 * factor / 12
        shares = r.uniform(0.45, 0.9, 3) if r.random() < 0.4 else [r.uniform(0.5, 0.75)] * 3
        income = [round(float(base * s) * 12, 2) for s in shares]
        over = {}
        if r.random() < 0.25:
            for m in r.choice(36, int(r.integers(1, 4)), replace=False):
                over[int(m)] = float(np.floor(base * r.uniform(0.5, 0.95)))
        first = int(r.integers(0, 20))
        rec = [first]
        while r.random() < 0.8 and rec[-1] < 35:
            rec.append(rec[-1] + (12 if r.random() < 0.6 else int(r.integers(1, 25))))
        rec = [m for m in rec if m < 36] if r.random() < 0.93 else []
        ex = [["NONE"] * 36 for _ in range(kids)]; foster = [[False] * 36 for _ in range(kids)]; tanf = [False] * 36
        if not plain:
            for k in range(kids):
                if r.random() < 0.6:
                    end = int(r.integers(1, 36)); kind = str(r.choice(["ADOPTED_FROM_FOSTER_CARE", "NONPARENT_CARETAKER", "foster"]))
                    for m in range(end):
                        if kind == "foster": foster[k][m] = True
                        else: ex[k][m] = kind
            if r.random() < 0.25:
                end = int(r.integers(1, 36)); tanf = [m < end for m in range(36)]
        fams.append(dict(plain=bool(plain), adults=adults, ages=ages, days=days, stars=stars, size=size, income=income, over=over, rec=rec, ex=ex, foster=foster, tanf=tanf))
    return fams


def half_up(x):
    return np.floor(x + 0.5)


def follow(f, inc, smi, chart):
    """My own reading of the rule for plain families: who is income eligible in each month, and which months are renewals."""
    ok, renewal = [], []
    last, passed = None, False
    for m in range(36):
        year = m // 12
        child = any(a + year < 13 for a in f["ages"])
        dollars = chart[m]
        shares = m >= 13
        due = m in f["rec"] and last is not None and m - last == 12 and passed and not closed
        ren = bool(due and shares)
        lim_new = half_up(round(smi[m] * 0.55, 6)) if shares else dollars
        lim_ren = half_up(round(smi[m] * 0.70, 6)) if shares else dollars
        within = last is not None and m not in f["rec"] and m - last < 12 and passed
        limit = dollars if within else lim_ren if ren else lim_new
        e = inc[m] <= limit
        if m in f["rec"]:
            last, passed, closed = m, bool(e and child), False
        elif within and inc[m] > dollars:
            closed = True
        ok.append(bool(e)); renewal.append(ren)
    return ok, renewal


def child(tree, which, out):
    core = next(p for p in sys.path if "/runtime/core-" in p)
    from policyengine_us import Simulation
    import policyengine_us
    print(which, policyengine_us.__file__, flush=True)
    result = {}
    for seed in range(4):
        fams = draw(1300 + seed, 700)
        people, spm, tax, hh = {}, {}, {}, {}
        for i, f in enumerate(fams):
            m = [f"a{i}_{k}" for k in range(f["adults"])] + [f"c{i}_{k}" for k in range(len(f["ages"]))]
            for p in m: people[p] = {}
            spm[f"s{i}"] = dict(members=m); tax[f"t{i}"] = dict(members=m); hh[f"h{i}"] = dict(members=m, state_code={y: "OK" for y in YEARS})
        sim = Simulation(situation=dict(people=people, spm_units=spm, tax_units=tax, households=hh))
        def rows(adult, kid):
            v = []
            for f in fams: v += [adult(f, k) for k in range(f["adults"])] + [kid(f, k) for k in range(len(f["ages"]))]
            return np.array(v)
        for y, year in enumerate(YEARS):
            sim.set_input("age", year, rows(lambda f, k: 34 - k + y, lambda f, k: f["ages"][k] + y))
            sim.set_input("weekly_hours_worked_before_lsr", year, rows(lambda f, k: 40, lambda f, k: 0))
            sim.set_input("employment_income", year, rows(lambda f, k: f["income"][y] / f["adults"], lambda f, k: 0.0))
            sim.set_input("childcare_hours_per_day", year, rows(lambda f, k: 0, lambda f, k: 8))
            sim.set_input("childcare_attending_days_per_month", year, rows(lambda f, k: 0, lambda f, k: f["days"][k][y]))
            sim.set_input("spm_unit_pre_subsidy_childcare_expenses", year, np.array([90000.0] * len(fams)))
        for t, m in enumerate(MONTHS):
            sim.set_input("ok_ccs_star_level", m, rows(lambda f, k: "STAR_1", lambda f, k: f["stars"][k]))
            sim.set_input("ok_ccs_financial_exemption", m, rows(lambda f, k: "NONE", lambda f, k: f["ex"][k][t]))
            sim.set_input("is_in_foster_care", m, rows(lambda f, k: False, lambda f, k: f["foster"][k][t]))
            sim.set_input("is_tanf_enrolled", m, np.array([f["tanf"][t] for f in fams]))
            sim.set_input("ok_ccs_certified_assets", m, np.array([0.0 if t in f["rec"] else -1.0 for f in fams]))
        # incomes: the model's own, with the drawn months replaced
        plain_sim = sim.clone()
        inc = np.array([plain_sim.calculate("ok_ccs_countable_income", m) for m in MONTHS], dtype=float).T
        for i, f in enumerate(fams):
            for m, v in f["over"].items(): inc[i, m] = v
        for t, m in enumerate(MONTHS):
            sim.set_input("ok_ccs_countable_income", m, inc[:, t])
        if which == "main-enrolled":
            flags = np.array(json.load(open(f"/w/ren-{seed}.json")))
            for t, m in enumerate(MONTHS): sim.set_input("ok_ccs_enrolled", m, flags[:, t].astype(bool))
        par = sim.tax_benefit_system.parameters
        smi = np.array([[par.gov.hhs.smi.amount.OK(m + "-01") * {2: .68, 3: .84, 4: 1., 5: 1.16, 6: 1.32, 7: 1.35, 8: 1.38}[f["size"]] / 12 for m in MONTHS] for f in fams])
        chart = np.array([[par(m + "-01").gov.states.ok.dhs.ccs.income.limit.calc(np.array([f["size"]]))[0] for m in MONTHS] for f in fams[:0]] or [[0.0] * 36] * len(fams))
        for t, m in enumerate(MONTHS):
            chart[:, t] = par(m + "-01").gov.states.ok.dhs.ccs.income.limit.calc(np.array([f["size"] for f in fams]))
        t0 = time.time()
        pay = np.array([sim.calculate("ok_ccs", m) for m in MONTHS], dtype=float).T
        elig = np.array([sim.calculate("ok_ccs_income_eligible", m) for m in MONTHS]).T
        print(which, seed, "seconds", round(time.time() - t0, 1), flush=True)
        np.savez(f"{out}-{seed}.npz", pay=pay, elig=elig, inc=inc, smi=smi, chart=chart)
    if which != "main-enrolled":
        situation = dict(people=dict(p={"age": {"2036": 36}, "employment_income": {"2036": 42000}, "weekly_hours_worked_before_lsr": {"2036": 40}}, c={"age": {"2036": 4}}),
                         spm_units=dict(s=dict(members=["p", "c"])), tax_units=dict(t=dict(members=["p", "c"])), households=dict(h=dict(members=["p", "c"], state_code={"2036": "OK"})))
        t0 = time.time(); Simulation(situation=situation).calculate("ok_child_care_subsidies", "2036"); print(which, "one family, 2036, seconds", round(time.time() - t0, 2), flush=True)
        # an entry of zero assets for 2015 to 2025 must not matter
        for y in (2015, 2019, 2024, 2025):
            s = dict(people=dict(p={"age": {str(y): 36}, "employment_income": {str(y): 20000}, "weekly_hours_worked_before_lsr": {str(y): 40}}, c={"age": {str(y): 4}, "childcare_attending_days_per_month": {str(y): 16}, "childcare_hours_per_day": {str(y): 8}}),
                     spm_units=dict(s=dict(members=["p", "c"], ok_ccs_certified_assets={f"{y}-03": 0}, spm_unit_pre_subsidy_childcare_expenses={str(y): 12000})), tax_units=dict(t=dict(members=["p", "c"])), households=dict(h=dict(members=["p", "c"], state_code={str(y): "OK"})))
            print(which, y, [round(float(Simulation(situation=s).calculate("ok_ccs", f"{y}-{m:02d}")[0]), 2) for m in (2, 3, 12)], flush=True)


def compare():
    tot = dict(families=0, moved=0, lower=0, before_feb_2027=0, moved_without_12=0, plain=0, plain_wrong_now=0, plain_wrong_main_with_entry=0, moved_plain=0, moved_other=0)
    shown = 0; kinds = {}
    for seed in range(4):
        fams = draw(1300 + seed, 700)
        now, main = np.load(f"/w/now-{seed}.npz"), np.load(f"/w/main-{seed}.npz")
        flags = []
        for i, f in enumerate(fams):
            tot["families"] += 1
            ok, ren = follow(f, main["inc"][i], main["smi"][i], main["chart"][i]); flags.append(ren)
            d = now["pay"][i] - main["pay"][i]; de = now["elig"][i].astype(int) - main["elig"][i].astype(int)
            moved = bool((abs(d) > 0.005).any() or de.any())
            tot["moved"] += moved; tot["moved_plain" if f["plain"] else "moved_other"] += moved
            if (d < -0.005).any() or (de < 0).any(): tot["lower"] += 1; print("LOWER", seed, i, f["rec"])
            if (abs(d[:13]) > 0.005).any() or de[:13].any(): tot["before_feb_2027"] += 1
            pairs = [m for m in f["rec"] if m - 12 in f["rec"] and m >= 13]
            if moved and not pairs: tot["moved_without_12"] += 1; print("NO PAIR", seed, i, f["rec"])
            if f["plain"]:
                tot["plain"] += 1
                bad = [MONTHS[t] for t in range(36) if ok[t] != bool(now["elig"][i][t])]
                if bad:
                    tot["plain_wrong_now"] += 1
                    if shown < 40: shown += 1; print("PLAIN", seed, i, f["rec"], f["size"], f["ages"], [float(x) for x in main["inc"][i][[int(b[:4]) * 12 - 24312 + int(b[5:]) - 1 for b in bad][:3]]], bad[:4])
        json.dump(flags, open(f"/w/ren-{seed}.json", "w"))
    return tot


if __name__ == "__main__":
    if len(sys.argv) > 2:
        child(sys.argv[1], sys.argv[2], sys.argv[3]); sys.exit()
    core = next(p for p in sys.path if "/runtime/core-" in p)
    for name, sha in (("now", HEAD), ("main", BASE)):
        t = f"/w/tree-{name}"
        subprocess.run(["git", "init", "-q", t], check=True)
        for k in range(3):
            if not subprocess.run(["git", "-C", t, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        subprocess.run(["git", "-C", t, "checkout", "-q", "FETCH_HEAD"], check=True)
        print(name, subprocess.run(["git", "-C", t, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(), flush=True)
    def run(which, tree, out):
        code = f"import sys\nsys.path[:0] = [{core!r}, {tree!r}]\nsys.argv = ['x', {tree!r}, {which!r}, {out!r}]\nimport runpy\nrunpy.run_path({os.path.abspath(__file__)!r}, run_name='__main__')"
        return subprocess.run([sys.executable, "-I", "-B", "-c", code]).returncode
    bad = run("now", "/w/tree-now", "/w/now") or run("main", "/w/tree-main", "/w/main")
    if bad: sys.exit("a calculation stopped")
    tot = compare()
    if run("main-enrolled", "/w/tree-main", "/w/enr"): sys.exit("a calculation stopped")
    off = 0; largest = 0
    for seed in range(4):
        fams = draw(1300 + seed, 700); a, b, c = np.load(f"/w/now-{seed}.npz"), np.load(f"/w/enr-{seed}.npz"), np.load(f"/w/main-{seed}.npz")
        for i, f in enumerate(fams):
            year = max((a["pay"][i] - c["pay"][i])[12 * y:12 * y + 12].sum() for y in (1, 2)); largest = max(largest, year)
            if f["plain"] and (abs(a["pay"][i] - b["pay"][i]) > 0.005).any(): off += 1; print("AMOUNT", seed, i, f["rec"]) if off < 20 else None
    tot["plain_amount_differs_from_main_with_the_entry"] = off
    print("RESULT", json.dumps(tot), "largest yearly gain", round(float(largest), 2))

    here = pathlib.Path(__file__).resolve().parent
    for name in ("now", "main"):
        t = f"/w/tree-{name}"; print("#### seven more cases at", name, flush=True)
        (pathlib.Path(t) / "policyengine_us/tests/policy/probe2.yaml").write_text((here / f"probe2-{name}.yaml").read_text())
        code = f"""import sys
sys.path[:0] = [{core!r}, {t!r}]
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{t!r} + '/policyengine_us/tests/policy/probe2.yaml'], {{'verbose': False}}))"""
        subprocess.run([sys.executable, "-I", "-B", "-c", code])
