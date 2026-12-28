"""On a GitHub runner: the published version, main and the new commit, one after the other, then the comparison. Prints counts and at most 200 rows."""
import collections, json, os, pathlib, subprocess, sys, time

CORE = next(p for p in sys.path if "/runtime/core-" in p)
HERE = pathlib.Path(__file__).resolve().parent
F, EACH = pathlib.Path(os.environ["PROBEDIR"]), os.environ.get("EACH", "50")
word = lambda n: (F / n).read_text().split()[0]
TREES = {"published": word("published"), "main": word("base"), "before": word("before"), "now": word("base")}
HERE = HERE if (HERE / "calc.py").exists() else F / "sweep"
got = {}
for name, sha in TREES.items():
    tree = f"/w/tree-{name}"
    git = lambda *a: subprocess.run(["git", "-C", tree, *a], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", tree], check=True)
    for tried in range(3):
        if not subprocess.run(["git", "-C", tree, "fetch", "-q", "--depth", "1", "https://github.com/PolicyEngine/policyengine-us", sha]).returncode:
            break
        time.sleep(20)
    git("checkout", "-q", "FETCH_HEAD")
    if name == "now":
        git("apply", "--index", str(F / "change.patch"))
        print("tree is the commit's tree:", git("write-tree") == word("tree.txt"), word("head"), flush=True)
        assert git("write-tree") == word("tree.txt")
    out = f"/w/tmp/{name}.json"
    code = f"import sys, runpy\nsys.path[:0] = [{CORE!r}, {tree!r}, {str(HERE)!r}]\nsys.argv = ['calc.py', {out!r}, {EACH!r}]\nrunpy.run_path({str(HERE / 'calc.py')!r}, run_name='__main__')"
    print("#####", name, sha, flush=True)
    subprocess.run([sys.executable, "-I", "-B", "-c", code], check=True, cwd=tree)
    got[name] = json.load(open(out))
    assert got[name]["file"].startswith(tree), got[name]["file"]

sys.path.insert(0, str(HERE))
from families import ADDED, KINDS, MORE, NO, TWO, batches  # noqa: E402
from named import HOMES  # noqa: E402

print("\n##### NAMED: key | text | published | main | before | now | by law")
for h in HOMES:
    for label in ("as entered", "link", "count"):
        k = f"{h['key']} {label}"
        if k in got["now"]["named"]:
            print(h["key"], "|", h["text"] if label == "as entered" else "   with " + label, "|", *(f"{got[v]['named'][k]:g} |" for v in TREES), h["law"])
for v in TREES:
    print("A YEAR,", v, got[v]["snap"])

rows, at = [], 0
for b, (marital, flags, homes) in enumerate(batches(int(EACH))):
    for i, h in enumerate(homes):
        rows.append({**h, "marital": marital, **{v: got[v]["families"][b][i] for v in TREES}})
off = lambda x, v: abs(x[v] - x["law"])
right = lambda x, v: off(x, v) < 0.5
cell = lambda x, v="main": ("both" if right(x, v) else "only now") if right(x, "now") else ("only " + v if right(x, v) else "neither")
print("\n##### FAMILIES", len(rows), "| less than on main:", sum(x["now"] < x["main"] - 0.5 for x in rows), "| moved:", sum(abs(x["now"] - x["main"]) > 0.5 for x in rows))
for v in ("main", "published"):
    print(f"\nkind | right in both | only now | only {v} | in neither, of these nearer, same, further")
    for kind in [*KINDS, "the 22 kinds of before", *ADDED, *MORE, *NO, "ALL"]:
        mine = [x for x in rows if kind in (x["kind"], "ALL") or kind.startswith("the 22") and x["kind"] in KINDS]; c = collections.Counter(cell(x, v) for x in mine); n = [x for x in mine if cell(x, v) == "neither"]
        print(kind, "|", c["both"], "|", c["only now"], "|", c["only " + v], "|", c["neither"], "|", *(sum(t(x) for x in n) for t in (lambda x: off(x, "now") < off(x, v) - 0.5, lambda x: abs(off(x, "now") - off(x, v)) <= 0.5, lambda x: off(x, "now") > off(x, v) + 0.5)))
worse = [x for x in rows if off(x, "now") > off(x, "main") + 0.5]
for title, group in (("FURTHER from the law than main, child not exempt by law", [x for x in worse if not x["exempt"]]), ("FURTHER from the law than main, child exempt (family size)", [x for x in worse if x["exempt"]])):
    print(f"\n{title}: {len(group)}, largest a year {max([12 * (off(x, 'now') - off(x, 'main')) for x in group], default=0):g}")
    for (k, m, l), n in sorted(collections.Counter((x["kind"], "marital units entered" if x["marital"] else "left out", "links " + x["links"]) for x in group).items()):
        print("  ", k, "|", m, "|", l, "|", n)
claims = [x for x in rows if x["now"] > x["main"] + 0.5]
flagged = [x for x in rows if any(e.get("is_grandparent_raising_grandchild") for e in x["people"].values())]
print("\nWITH THE ENTRY FOR GRANDPARENT CARE:", len(flagged), "| more than on main:", sum(x in claims for x in flagged), "| on two returns:", sum(x["kind"].endswith(TWO) for x in flagged), "| by kind:", dict(collections.Counter(x["kind"] for x in flagged)))
print("\nMORE THAN MAIN by kind, exempt by law or not:", dict(collections.Counter((x["kind"], x["exempt"]) for x in claims)))
lost = [x for x in rows if x["exempt"] and x["law"] > 0 and x["now"] < 0.5 and x["published"] > 0.5]
print("\nEXEMPT, a grant by law, paid in the published version, $0 now:", len(lost), "| largest a year", max([12 * x["published"] for x in lost], default=0))
for (k, m, l), n in sorted(collections.Counter((x["kind"], "marital units entered" if x["marital"] else "left out", "links " + x["links"]) for x in lost).items()):
    print("  ", k, "|", m, "|", l, "|", n)
some = [x for x in worse if not x["exempt"]] + [x for x in worse if x["exempt"]]
print("\nROWS (at most 120): kind | roles | links | marital | published main now law | money size | entries of parents")
seen = collections.Counter()
for x in some:
    key = (x["kind"], x["marital"], x["exempt"]); seen[key] += 1
    if seen[key] <= 4 and sum(min(n, 4) for n in seen.values()) <= 120:
        print(x["kind"], "|", x["roles"], "|", x["links"], "|", x["marital"], "|", x["published"], x["main"], x["now"], x["law"], "|", x["money"], x["size"], "|", {w: {k: v for k, v in e.items() if k.startswith(("own_", "is_m", "is_f", "is_g", "parent"))} for w, e in x["people"].items()})

print("\n##### ZERO: kind | zero entered by who served | exempt by law | families | nearer, same, further than main | more than main")
split = collections.defaultdict(list)
for x in rows:
    split[x["kind"], x["zero"], x["exempt"]].append(x); split["ALL", x["zero"], x["exempt"]].append(x)
three = lambda xs, a, b: (sum(off(x, b) < off(x, a) - 0.5 for x in xs), sum(abs(off(x, b) - off(x, a)) <= 0.5 for x in xs), sum(off(x, b) > off(x, a) + 0.5 for x in xs))
for k in sorted(split, key=lambda k: (k[0] == "ALL", *k)):
    print(*k, "|", len(split[k]), "|", *three(split[k], "main", "now"), "|", sum(x["now"] > x["main"] + 0.5 for x in split[k]))
print("NOW AGAINST BEFORE, nearer, same, further:", three(rows, "before", "now"), "| BEFORE AGAINST MAIN", three(rows, "main", "before"), "| NOW AGAINST MAIN", three(rows, "main", "now"))
print("changed without a zero:", sum(abs(x["now"] - x["before"]) > 0.5 and not x["zero"] for x in rows), "| amounts a year, nearer and further than main:", *(round(12 * sum(abs(off(x, "now") - off(x, "main")) for x in xs)) for xs in ([x for x in rows if off(x, "now") < off(x, "main") - 0.5], [x for x in rows if off(x, "now") > off(x, "main") + 0.5])))
print("further than before, by kind:", dict(collections.Counter((x["kind"], x["marital"]) for x in rows if off(x, "now") > off(x, "before") + 0.5)))

past = [x for x in rows if off(x, "now") > off(x, "published") + 0.5]
print("\nFURTHER from the law than the published version:", len(past), "| of these, not the same as on main now:", sum(abs(x["now"] - x["main"]) > 0.5 for x in past), "| exempt by law:", sum(x["exempt"] for x in past))
test = "policyengine_us/tests/policy/baseline/gov/states/va/dss/tanf/eligibility/va_tanf_eligibility.yaml"
pathlib.Path("/w/tree-main", test).write_text(pathlib.Path("/w/tree-now", test).read_text())
for tree in ("main", "now"):
    code = f"""import os, sys
sys.path[:0] = [{CORE!r}, '/w/tree-{tree}']
os.chdir('/w/tree-{tree}')
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), [{test!r}], {{'verbose': False}}))"""
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
    print("\n##### THE NEW TEST FILE ON", tree)
    print("\n".join(l[:200] for l in done.stdout.splitlines() if " passed" in l or " failed" in l), flush=True)
code = f"""import os, sys
sys.path[:0] = [{CORE!r}, '/w/tree-now']
os.chdir('/w/tree-now')
import pytest
sys.exit(pytest.main(['-q', '-p', 'no:cacheprovider', 'policyengine_us/tests/core/test_va_tanf_entered_child_counts.py']))"""
done = subprocess.run([sys.executable, "-I", "-B", "-c", code], capture_output=True, text=True)
print("\n##### THE PYTHON TEST ON now\n", done.stdout[-1500:], done.stderr[-600:])
