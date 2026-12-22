"""One breakage at a time in a fresh copy; run tests/test_bundle.py on each."""
import os, shutil, subprocess, sys, pathlib, re
src, base = map(pathlib.Path, sys.argv[1:3])
M, C, Y, TB = "scripts/measure_bundle.py", "scripts/compare_bundle.py", ".github/workflows/measure-bundle.yml", "tests/test_bundle.py"
WD = '{"usd": series.sum, "count": (series > 0).sum, "rate": series.mean}[kind]'
NE = []
muts = [
 ("0 no change", []),
 ("1a swap before/after in the change", [(C, "new - old if both", "old - new if both")]),
 ("1b swap before/after in the percentage", [(C, "relative_difference(old, new)", "relative_difference(new, old)")]),
 ("1c load after as before", [(C, 'load(root / "before"), load(root / "after")', 'load(root / "after"), load(root / "before")')]),
 ("2 add a tax instead of subtracting", [(M, "visit(child, -times)", "visit(child, times)")]),
 ("3a count nonzero, stand-in without !=", [(M, "(series > 0).sum", "(series != 0).sum")]),
 ("3b count nonzero, stand-in given != as MicroSeries has", [(M, "(series > 0).sum", "(series != 0).sum")] + NE),
 ("3c Records of a dollar row counts positive only", [(M, "np.count_nonzero(values > 0 if kind == \"count\" else values)", "np.count_nonzero(values > 0)")]),
 ("3d Records of a count includes negatives", [(M, "np.count_nonzero(values > 0 if kind == \"count\" else values)", "np.count_nonzero(values)")]),
 ("3e no check for weights", [(M, "        series.weights  # A series without weights would give a sample figure.\n", "")]),
 ("3f a rate may be any number", [(M, 'if kind == "rate" and not 0 <= value <= 1:', "if False:")]),
 ("3g a rate may be negative", [(M, "not 0 <= value <= 1", "not value <= 1")]),
 ("3h a rate may pass 1", [(M, "not 0 <= value <= 1", "not 0 <= value")]),
 ("3i one missing value passes in a count", [(M, "if not (np.isfinite(values).all() and math.isfinite(value)):", "if not math.isfinite(value):")]),
 ("4a unweighted dollar total", [(M, WD, WD.replace("series.sum,", "(lambda skipna: np.asarray(series).sum()),", 1))]),
 ("4b unweighted count", [(M, WD, WD.replace("(series > 0).sum", "(lambda skipna: (np.asarray(series) > 0).sum())"))]),
 ("4c unweighted rate", [(M, WD, WD.replace("series.mean", "(lambda skipna: np.asarray(series).mean())"))]),
 ("4d total = plain sum x average weight", [(M, WD, WD.replace("series.sum,", "(lambda skipna: np.asarray(series).sum() * (series > -np.inf).sum(skipna=False) / np.asarray(series).size),", 1))]),
 ("5a absent row measured as zero", [(M, 'return {"value": None, "note": ABSENT}', 'return {"value": 0.0, "note": None}')]),
 ("5b change treats an empty side as zero", [(C, "new - old if both else None", "(new or 0) - (old or 0)")]),
 ("6 SNAP error on one side passes", [(C, 'and any((side["note"] or "")', 'and all((side["note"] or "")')]),
 ("6b errors in terms never fail the run", [(C, "*((name, parts[0][name], parts[1][name]) for name in parts[0].keys() & parts[1].keys()),", "")]),
 ("7a limit 50m to 60m", [(C, "SHOWN_MOVE = 50e6", "SHOWN_MOVE = 60e6")]),
 ("7b limit 50m to 60m, text still says 50", [(C, 'abs(term["change"] or 0) >= SHOWN_MOVE', 'abs(term["change"] or 0) >= 60e6')]),
 ("7c limit 50m to 5bn, text still says 50", [(C, 'abs(term["change"] or 0) >= SHOWN_MOVE', 'abs(term["change"] or 0) >= 5e9')]),
 ("7d >= becomes >", [(C, 'abs(term["change"] or 0) >= SHOWN_MOVE', 'abs(term["change"] or 0) > SHOWN_MOVE')]),
 ("8 mark no input as new", [(C, '"new": name not in left_on[0]', '"new": False')]),
 ("9a measure every row for 2026", [(M, "**measured(sim, variable, kind, period)}", "**measured(sim, variable, kind, 2026)}")]),
 ("9b measure the terms for 2024", [(M, 'net_income_parts(sim, period)\n', 'net_income_parts(sim, 2024)\n')]),
 ("9c read the lists of terms for 2024", [(M, 'f"{period}-01-01"', '"2024-01-01"')]),
 ("10a drop the date from each year's file", [(M, '    payload["computed_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")\n', "")]),
 ("10b drop the date from comparison.json", [(C, "    mb.measure.write(root / \"comparison.json\", result)", "    [result[s].pop('computed_utc') for s in ('before', 'after')]\n    mb.measure.write(root / \"comparison.json\", result)")]),
 ("10c drop policyengine-us from comparison.json", [(C, "    mb.measure.write(root / \"comparison.json\", result)", "    [result[s]['packages'].pop('policyengine-us') for s in ('before', 'after')]\n    mb.measure.write(root / \"comparison.json\", result)")]),
 ("11 'none' where the change is empty", [(C, '"" if change is None else "none"', '"none"')]),
 ("12a version check gone", [(M, 'if packages["policyengine"] != version:', "if False:")]),
 ("12b hash check gone", [(M, '!= {actual}:', "== 0:")]),
 ("12c sha recorded is the certificate's", [(M, '"sha256": actual,', '"sha256": bundle["certified_data_artifact_sha256"],')]),
 ("13 a term listed twice counts once", [(M, "terms[name] = terms.get(name, 0) + times", "terms[name] = times")]),
 ("14 infinite or missing value kept", [(M, "if not (np.isfinite(values).all() and math.isfinite(value)):", "if False:")]),
 ("15a change in a rate printed as % not pp", [(C, ":.4f} pp", ":.4f}%")]),
 ("15b change in a rate not multiplied by 100", [(C, "{size * 100:.4f}", "{size:.4f}")]),
 ("15c every rate change printed as none", [(C, 'return abs(value) < 5e-7 if kind == "rate" else abs(value) <= 0.5', "return abs(value) <= 0.5")]),
 ("15d two decimals on a rate change", [(C, ":.4f} pp", ":.2f} pp")]),
 ("15e float noise in a rate shown as a change", [(C, "abs(value) < 5e-7", "abs(value) < 0")]),
 ("15f 50 cents shown as a change", [(C, "abs(value) <= 0.5", "abs(value) < 0.5")]),
 ("15g just under a billion shown in millions", [(C, "size >= 0.999995 * s", "size >= s")]),
 ("15h Records blank at 0 to 0", [(C, "if any(count is not None for count in records)", "if any(records)")]),
 ("15i net income block without its year", [(C, '{"period": total["period"], **break_down(*parts, total)}', "break_down(*parts, total)")]),
 ("16 legacy renames not left out", [(M, '        stored |= set(bundle.get("legacy_input_renames", {}).values())\n', "")]),
 ("17 same-data sentence reversed", [(C, "        if same\n", "        if not same\n")]),
 ("18 one-release terms swapped in the text", [(C, "term['after_note'] == NOT_A_TERM)}", "term['before_note'] == NOT_A_TERM)}")]),
 ("19 folded line leaves out its count", [(C, "{len(rest)} other terms", "Other terms")]),
 ("20 runs mixed without a check", [(C, '    stamped_by_one_run([before, after], run["github_repository"], run["github_run_id"])\n', "")]),
 ("21 years mixed without a check", [(C, 'if any(part["stamp"] != stamp for part in parts.values()):', "if False:")]),
 ("22 household benefits not opened", [(M, 'FORMULA_LISTS = {"household_benefits": "gov.household.household_benefits"}', "FORMULA_LISTS = {}")]),
 ("23a a row's variable swapped: SSI reads SNAP", [(M, '("Programs", "SSI", "ssi", "usd")', '("Programs", "SSI", "snap", "usd")')]),
 ("23b CTC row back to the credit before the limit", [(M, '("Tax credits", "Child Tax Credit", "ctc_value", "usd")', '("Tax credits", "Child Tax Credit", "ctc", "usd")')]),
 ("24a comparison step loses pipefail", [(Y, '      - name: Compare\n        shell: bash\n', '      - name: Compare\n')]),
 ("24b compare runs even if a side failed", [(Y, "    needs: measure\n", "    needs: measure\n    if: always()\n")]),
 ("24c a failed measure step is ignored", [(Y, "      - name: National figures, 2026\n", "      - name: National figures, 2026\n        continue-on-error: true\n")]),
]
env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
for name, edits in muts:
    dst = base / "copy"
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".git", "results", "test_try.py"))
    for f, old, new in edits:
        p = dst / f; t = p.read_text()
        if t.count(old) != 1: print(f"BAD EDIT {name}: {old!r} x{t.count(old)}"); break
        p.write_text(t.replace(old, new))
    else:
        tmp = base / "tmp"; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=no", "tests/test_bundle.py", f"--basetemp={tmp}/b"], cwd=dst, env={**env, "TMPDIR": str(tmp)}, capture_output=True, text=True, timeout=300)
        out = r.stdout.strip().splitlines()
        fails = [re.sub(r"FAILED tests/test_bundle.py::", "", l).split(" - ")[0] for l in out if l.startswith("FAILED")]
        print(f"{'caught    ' if r.returncode == 1 else 'NOT CAUGHT' if r.returncode == 0 else 'rc=' + str(r.returncode)} | {name} | {out[-1] if out else r.stderr[-300:]} | {', '.join(fails)[:160]}", flush=True)
