"""On a GitHub runner: the 400 Oklahoma homes with a pension under $12,000 again, with the state supplement in the lawful amount, and one home with two dependents, traced. Main, the commit before and the new commit."""
import json, os, pathlib, runpy, subprocess, sys, time
from collections import Counter
W = pathlib.Path("/w/count-run"); COMMITS = ("main", "before", "new")
MINE = ["ok_gross_income", "ok_stc_gross_income", "ok_stc", "ssi", "ok_ssp", "dependent_traditional_ira_deduction", "dependent_adjusted_gross_income", "dependent_taxable_income", "dependent_net_unearned_income", "dependent_income_tax", "taxable_income", "filing_status"]

def one_side(homes, target):
    from policyengine_us import CountryTaxBenefitSystem
    from policyengine_core.simulations import SimulationBuilder
    system = CountryTaxBenefitSystem(); out = {}
    for year in (2025, 2023):
        g = [h for h in json.load(open(homes)) if h["year"] == year]; S = {k: {} for k in ("people", "households", "families", "spm_units", "tax_units", "marital_units")}
        for h in g:
            i = h["id"]
            for p, v in h["people"].items():
                v = dict(v)
                for k in ("person_id", "parent_1_id", "parent_2_id"):
                    if v.get(k): v[k] = i * 10 + v[k]
                S["people"][f"h{i}_{p}"] = v
            everybody = [f"h{i}_{p}" for p in h["people"]]
            S["households"][f"h{i}"] = {"members": everybody, "state_code": h["state"]}; S["families"][f"h{i}"] = {"members": everybody}; S["spm_units"][f"h{i}"] = {"members": everybody}
            for j, u in enumerate(h["units"]): S["tax_units"][f"h{i}u{j}"] = {"members": [f"h{i}_{p}" for p in u]}
            for j, u in enumerate(h["couples"]): S["marital_units"][f"h{i}m{j}"] = {"members": [f"h{i}_{p}" for p in u]}
        b = SimulationBuilder(); b.set_default_period(year); sim = b.build_from_dict(system, S)
        for name in MINE:
            v = system.get_variable(name); a = sim.calculate(name, year); a = a.decode_to_str() if hasattr(a, "decode_to_str") else a; at = 0
            for h in g:
                size = len(h["units"]) if v.entity.key == "tax_unit" else len(h["people"]); out.setdefault(h["id"], {})[name] = [str(q) if a.dtype.kind in "SUO" else float(q) for q in a[at:at + size]]; at += size
            assert at == len(a), name
    json.dump(out, open(target, "w"))

def lawful(h):
    """Form 538-S income and credit in cents. SSI: $967 a month less the pension above $20. State supplement: up to $40 a month, $967 + $40 less SSI and the pension above $20, rounded to a dollar."""
    q = lambda v: round(v * 100); c, s = h["people"]["claimant"], h["people"]["student"]; pension = q(c["taxable_private_pension_income"]); month = pension / 12
    ssi = max(1160400 - max(pension - 24000, 0), 0); rounded = (month + 50) // 100 * 100; state = 12 * min(4000, max(100700 - ssi / 12 - max(rounded - 2000, 0), 0))
    work = q(s["employment_income"]); own = q(s["traditional_ira_contributions_desired"]); income = pension + ssi + state + work + q(s["taxable_interest_income"]) - min(own, work, 700000)
    return income / 100, 80.0 if income <= 5000000 else 0.0, state / 100

def main_():
    core = next(p for p in sys.path if "/runtime/core-" in p); root = pathlib.Path(os.environ["COUNTDIR"]); W.mkdir(parents=True, exist_ok=True); word = lambda n: (root / n).read_text().split()[0]
    git = lambda t, *a: subprocess.run(["git", "-C", str(t), *a], check=True, capture_output=True, text=True).stdout.strip()
    for t, sha in (("main", word("main")), ("before", word("base")), ("new", word("base"))):
        subprocess.run(["git", "init", "-q", str(W / t)], check=True)
        for _ in range(3):
            if not subprocess.run(["git", "-C", str(W / t), "fetch", "-q", "--depth", "8", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode: break
            time.sleep(20)
        git(W / t, "checkout", "-q", "FETCH_HEAD")
    git(W / "new", "apply", "--index", str(root / "change.patch")); print("new commit's tree:", git(W / "new", "write-tree") == word("tree.txt"), word("head"), "| before", word("base"), "| main", word("main"), flush=True)
    here = str(pathlib.Path(__file__).resolve()); old = str(root / "count_open.py")
    def start(t, code): return subprocess.Popen([sys.executable, "-I", "-B", "-c", f"import sys, os\nsys.path[:0] = [{core!r}, {str(W / t)!r}]\nos.chdir({str(W / t)!r})\nimport runpy\n" + code], env={**os.environ, "OPENBLAS_NUM_THREADS": "1"})
    if start("main", f"runpy.run_path({old!r}, run_name='count')['limits']({str(W / 'limits.tmp')!r})").wait(): sys.exit("no limits")
    every = runpy.run_path(old, run_name="count")["draw"](); H = [h for h in every if h["group"] == "low pension"] + [h for h in every if h["id"] == 5211]; json.dump(H, open(W / "mine.tmp", "w")); print(len(every), "homes drawn,", len(H), "used", flush=True)
    jobs = [start(t, f"runpy.run_path({here!r}, run_name='count')['one_side']({str(W / 'mine.tmp')!r}, {str(W / (t + '.tmp'))!r})") for t in COMMITS]; codes = [j.wait() for j in jobs]; print("codes", codes, flush=True)
    if any(codes): sys.exit(1)
    R = {t: json.load(open(W / (t + ".tmp"))) for t in COMMITS}; t = Counter(); off = []; moves = Counter(); cents = Counter()
    for h in H:
        if h["group"] != "low pension": continue
        i = str(h["id"]); income, credit, state = lawful(h); x, y, z = (R[c][i]["ok_stc"][0] for c in COMMITS); a, b = abs(x - credit) < .02, abs(z - credit) < .02
        t["homes"] += 1; t["right in both" if a and b else "right only now" if b else "right only on main" if a else "right in neither"] += 1; moves[(x, z)] += 1; t["new equals before"] += y == z
        for c in ("main", "new"):
            gap = R[c][i]["ok_stc_gross_income"][0] - income; t[f"income right, {c}"] += abs(gap) < .02; cents[(c, "largest gap")] = max(cents[(c, "largest gap")], round(abs(gap), 4))
        t["supplement right"] += abs(R["new"][i]["ok_ssp"][0] - state) < .02
        if not b or abs(R["new"][i]["ok_stc_gross_income"][0] - income) >= .02: off.append((h["id"], income, credit, state, {c: [R[c][i][n][0] for n in ("ok_stc_gross_income", "ok_stc", "ssi", "ok_ssp")] for c in COMMITS}, h["people"]))
    print("\n## Oklahoma, pension under $12,000:", json.dumps(dict(t))); print("credit on main, now:", {str(k): n for k, n in sorted(moves.items())}); print("gaps of the income:", {str(k): v for k, v in cents.items()})
    print("not right or income off:", len(off)); [print(json.dumps(o)) for o in off[:25]]
    print("\n## home 5211, 2023"); print(json.dumps(H[-1]["people"]))
    for n in MINE:
        if not n.startswith("ok_"): print(n, "|", *[R[c]["5211"][n] for c in COMMITS])
    print("SUMMARY: done")

if __name__ == "__main__": main_()
