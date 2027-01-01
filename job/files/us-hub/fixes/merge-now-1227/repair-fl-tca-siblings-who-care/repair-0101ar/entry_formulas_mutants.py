"""On a GitHub runner: compare_remote.py for the homes with a filing entry, Core's formula check at the change against main, and the file of cases with one line changed at a time."""
import concurrent.futures, os, pathlib, re, subprocess, sys
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"]); base = (F / "base").read_text().split()[0]; HERE = pathlib.Path(__file__).resolve().parent
compare = next(p for p in (pathlib.Path(__file__).resolve().parents[4] / "scripts/gh_run/compare_remote.py", pathlib.Path("/w/us-hub/scripts/gh_run/compare_remote.py")) if p.exists())
r = subprocess.run([sys.executable, "-B", str(compare)], env={**os.environ, "PYTHONPATH": CORE}); print("compare ended with", r.returncode, flush=True)
T = "/w/compare/now"; subprocess.run(["git", "-C", T, "-c", "user.name=test", "-c", "user.email=test", "commit", "-q", "-m", "change"], check=True)
ENV = {**os.environ, "PYTHONPATH": os.pathsep.join([CORE, T])}
code = f"import sys\nsys.path[:0] = [{CORE!r}, {T!r}]\nsys.argv = ['policyengine-core', 'check-formulas', '--base-ref', {base!r}]\nfrom policyengine_core.scripts.policyengine_command import main\nsys.exit(main())"
d = subprocess.run([sys.executable, "-B", "-c", code], cwd=T, env=ENV, capture_output=True, text=True)
print("##### FORMULA CHECK"); print((d.stdout + d.stderr)[-3500:]); print("formula check ended with", d.returncode, flush=True)
P = f"{T}/policyengine_us/variables/gov/states/fl/dcf/tanf/eligibility/fl_tca_eligible.py"; now = pathlib.Path(P).read_text()
C = [f"{T}/policyengine_us/tests/policy/baseline/gov/states/fl/dcf/tanf/fl_tca_{n}.yaml" for n in ("young_caretakers", "unrelated_child")]
last = '        adult_relative &= only_family | (members("age_in_month", period) >= adult_age)\n'
M = {"unchanged": ("", ""), "the commit before": None,
     "of_partner without one_of_age": ("of_partner &= ~sibling & one_of_age", "of_partner &= ~sibling"),
     "of_partner without ~sibling": ("of_partner &= ~sibling & one_of_age", "of_partner &= one_of_age"),
     "child without ~of_partner": ("~partner & ~of_partner", "~partner"),
     "child without unmarried": ("younger & unmarried & ~partner", "younger & ~partner"),
     "only_family without one_of_age": ("only_family = one_of_age & ~", "only_family = ~"),
     "only_family without others": ("only_family = one_of_age & ~members.spm_unit.any(others)", "only_family = one_of_age"),
     "others without child": ("~(child & (related | sibling))", "~(related | sibling)"),
     "others without sibling": ("child & (related | sibling)", "child & related"),
     "others without related": ("child & (related | sibling)", "child & sibling"),
     "last line without the entered age": (last, "        adult_relative &= only_family\n"),
     "no last line": (last, ""),
     "the yearly age never counts": ("each_age_in_month(members, period) >= adult_age", 'members("age_in_month", period) >= adult_age')}
def one(name):
    src = (HERE / "live_eligible.py").read_text() if M[name] is None else now if name == "unchanged" else now.replace(*M[name])
    if name != "unchanged" and (src == now or (M[name] and now.count(M[name][0]) != 1)): return name, "NOT A CHANGE", ""
    code = f"""import sys, os, importlib.machinery as m
sys.path[:0] = [{CORE!r}, {T!r}]; os.chdir({T!r}); old = m.SourceFileLoader.get_data; hit = []
def get(self, path):
    if str(path).endswith('fl_tca_eligible.py'): hit.append(1); return {src!r}.encode()
    return old(self, path)
m.SourceFileLoader.get_data = get
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
s = CountryTaxBenefitSystem(); print('HIT', len(hit)); sys.exit(run_tests(s, {C!r}, {{'verbose': False}}))"""
    q = subprocess.run([sys.executable, "-B", "-c", code], env=ENV, capture_output=True, text=True); t = q.stdout + q.stderr
    return name, q.returncode, "\n    ".join([x[:230] for x in t.splitlines() if re.search(r"^FAILED|^HIT|\d+ (passed|failed)|^E  .*(Error|differs|name)", x)][:16]) or t[-700:]
print("##### ONE LINE CHANGED AT A TIME", flush=True)
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    for name, rc, text in pool.map(one, M): print("MUTANT", name, "| ended with", rc, "\n   ", text, flush=True)
sys.exit(r.returncode or d.returncode)
