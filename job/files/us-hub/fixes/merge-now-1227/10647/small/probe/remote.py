"""On a GitHub runner, main only: for which years does the model work out taxable Social Security, and what is missing before?"""
import os, pathlib, subprocess, sys, time
CORE = next(p for p in sys.path if "/runtime/core-" in p)
F = pathlib.Path(os.environ["PROBEDIR"])
MAIN = "/w/main-tree"
subprocess.run(["git", "init", "-q", MAIN], check=True)
for tried in range(3):
    if not subprocess.run(["git", "-C", MAIN, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", (F / "base").read_text().split()[0]]).returncode:
        break
    time.sleep(20)
subprocess.run(["git", "-C", MAIN, "checkout", "-q", "FETCH_HEAD"], check=True)
sys.path[:0] = [CORE, MAIN]
from policyengine_us import Simulation
for year in range(2008, 2017):
    for person, entries in (({"employment_income": 33_000, "social_security_retirement": 20_000}, {}), ({"social_security_retirement": 20_000}, {"adjusted_gross_income": 50_000})):
        for v in ("tax_unit_taxable_social_security", "tax_exempt_social_security", "co_modified_agi"):
            try:
                x = Simulation(situation={"people": {"a": {"age": {year: 64}, **{k: {year: z} for k, z in person.items()}}}, "tax_units": {"t": {"members": ["a"], "filing_status": {year: "SINGLE"}, **{k: {year: z} for k, z in entries.items()}}}, "households": {"h": {"members": ["a"], "state_code": {year: "CO"}}}}).calculate(v, year)
                print(year, list(entries), v, float(x[0]), flush=True)
            except Exception as e:
                print(year, list(entries), v, "STOPS", type(e).__name__, str(e)[:160], flush=True)
print("SUMMARY: probe complete")
