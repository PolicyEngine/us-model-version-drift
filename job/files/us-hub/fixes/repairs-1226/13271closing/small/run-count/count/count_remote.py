"""On a GitHub runner: the amounts at main, in the published version and with the change, one after the other, then the counts."""
import os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
F, TREE = pathlib.Path(os.environ["PROBEDIR"]), "/w/change-tree"
word = lambda n: (F / n).read_text().split()[0]
git = lambda *a: subprocess.run(["git", "-C", TREE, *a], check=True, capture_output=True, text=True).stdout.strip()
subprocess.run(["git", "init", "-q", TREE], check=True)


def get(commit):
    for tried in range(3):
        if not subprocess.run(["git", "-C", TREE, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", commit]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "-f", "FETCH_HEAD"); git("clean", "-fdq")


def run(*argv, limit=3000):
    return subprocess.run([sys.executable, "-I", "-B", *map(str, argv)], timeout=limit).returncode


bad = 0
for label, commit in (("published", word("published")), ("main", word("base")), ("now", word("base"))):
    get(commit)
    if label == "now":
        git("apply", "--index", str(F / "change.patch"))
        print("tree is the commit's:", git("write-tree") == word("tree.txt"), word("head"), flush=True)
    print("#####", label, commit, flush=True)
    bad |= run(F / "count/amounts.py", CORE, TREE, F / "count", label)
bad |= run(F / "count/compare.py", F / "count")
if (F / "bills").exists():
    d = pathlib.Path("/w/bills"); d.mkdir(exist_ok=True)
    for name, url in (("csv_hva.zip", "https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_hva.zip"), ("csv_pva.zip", "https://www2.census.gov/programs-surveys/acs/data/pums/2024/1-Year/csv_pva.zip"),
                      ("sales_revenue.xlsx", "https://www.eia.gov/electricity/data/eia861m/xls/sales_revenue.xlsx")):
        r = subprocess.run(["curl", "-sSL", "--max-time", "300", "-A", "Mozilla/5.0", "-o", str(d / name), "-w", "%{http_code} %{size_download}", url], capture_output=True, text=True); print("#####", name, url, r.stdout, r.stderr[-200:], flush=True)
    for script, args in (("acs.py", [d]), ("eia.py", [d / "sales_revenue.xlsx"]), ("sim.py", [d]), ("sim2.py", [d, "2025"]), ("sim2.py", [d, "2024"])):
        print("#####", script, *args[1:], flush=True); run(F / "bills" / script, *args, limit=900)
sys.exit(bad)
