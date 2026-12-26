"""make_file_patch_wa.py SETTINGS.json FOLDER: writes FOLDER/units.json, main.patch and repair.patch for by_state/publish_keep.zsh.

SETTINGS.json: state (fips), year, months, main (a commit on GitHub), base and repair (commits in the local store; the change is
base..repair and is put on main), edits (optional: path, old and new text, for both versions), grant, unit_year, unit_month, person_year, person_month, movers (entries that make a unit worth keeping)."""
import difflib, json, pathlib, subprocess, sys

STORE = "/w/us-hub/fixes/cloud-1129/runs/lane-rev/pe-us.git"
s = json.load(open(sys.argv[1])); out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
git = lambda *a: subprocess.run(["git", f"--git-dir={STORE}", *a], check=True, capture_output=True, text=True).stdout
code = (pathlib.Path(__file__).parent / "rows_variable_wa.py").read_text().replace("SETTINGS = {}", "SETTINGS = " + repr({k: s[k] for k in ("grant", "also", "months", "unit_year", "unit_month", "person_year", "person_month", "movers")} | {"every_state": s["state"] == "all"}))
name = "policyengine_us/variables/household/count_rows.py"; lines = code.splitlines()
added = f"diff --git a/{name} b/{name}\nnew file mode 100644\n--- /dev/null\n+++ b/{name}\n@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{x}\n" for x in lines)
change = git("diff", "--binary", s["base"], s["repair"], "--", "policyengine_us/variables", "policyengine_us/parameters")
moved = [f for f in git("diff", "--name-only", s["base"], s["main"]).split() if f in set(git("diff", "--name-only", s["base"], s["repair"]).split())]
assert not moved, f"main has changed the same files since: {moved}"
for e in s.get("edits", []):  # a line that both versions get, for example every home in one state
    old = git("show", f"{s['main']}:{e['path']}"); assert old.count(e["old"]) == 1, e
    added += f"diff --git a/{e['path']} b/{e['path']}\n" + "".join(difflib.unified_diff(old.splitlines(True), old.replace(e["old"], e["new"]).splitlines(True), f"a/{e['path']}", f"b/{e['path']}"))
L = s.get("label", "")  # a second set of jobs in the same run
(out / f"main{L}.patch").write_text(added); (out / f"repair{L}.patch").write_text(change + added)
old_units = json.loads((out / "units.json").read_text()) if (out / "units.json").exists() else []
units = [dict(label=k + L, sha=s["main"], states=str(s["state"]), year=s["year"], variables=["count_rows"] if s["state"] == "all" else [s["grant"], "count_rows"], patch=f"{k}{L}.patch") for k in ("main", "repair")]
(out / "units.json").write_text(json.dumps([u for u in old_units if u["label"] not in [x["label"] for x in units]] + units, indent=1)); print("written:", *(f"{p.name} {p.stat().st_size}" for p in sorted(out.iterdir())))
