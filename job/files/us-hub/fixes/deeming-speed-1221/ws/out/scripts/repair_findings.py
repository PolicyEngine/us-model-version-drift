"""Bring findings.md and body.md up to date with the repaired code. Starts from the copies in before-repair, so it can run again. Fails if a sentence it replaces is missing."""
import json, os
O = "/w/us-hub/fixes/deeming-speed-1221/ws/out/"
s = open(O + "before-repair/findings.md").read()


def sub(old, new):
    global s
    assert s.count(old) == 1, (s.count(old), old[:80])
    s = s.replace(old, new)


breaks = json.load(open(O + "breaks.json"))
unbroken = breaks.pop("unbroken")
assert len(breaks) == 21 and all(b["result"] == "caught" for b in breaks.values()), {n: b["result"] for n, b in breaks.items()}
assert unbroken[0].startswith("14 passed")
light, heavy = (json.load(open(O + f"regress-repair-{n}.json")) for n in ("light", "heavy"))
assert not any(d["code"] for d in {**light, **heavy}.values()) and len(light) == 80 and len(heavy) == 6
passed = [sum(int(d["summary"][0].split(" passed")[0]) for d in group.values()) for group in (light, heavy)]
timing = {}
for line in open(O + "perf-repair.jsonl"):
    d = json.loads(line)
    timing[d["case"], d["label"]] = d
print(sorted(timing), list(timing.values())[0])
YAML = os.environ["YAML"]  # the two totals, read from the run's log
TIMING = os.environ["TIMING"]

sub("No value changed in any comparison.\n", """No value changed in any comparison.

**A later review found three gaps, now closed.** The code change is one addition to `system.py`: when an input is set or deleted on the main simulation, the shared lookups are worked out again. See "Review findings".
""")
sub("4. **Child allocations are resolved only for recipients' rows**, and not at all when there is no recipient.\n", """4. **Child allocations are resolved only for recipients' rows**, and not at all when there is no recipient.
5. **A changed input drops the shared lookups.** Core drops the values that depend on a changed input on a branch, but not on the main simulation. There, `_drop_shared_person_lookups` in `system.py` drops the seven new variables each time an input is set or deleted. Supplied values stay. It uses `Holder._drop_computed`, a private method of Core that both 3.49.37 and 3.49.38 have.
""")
sub("Outside tests the patch adds 288 lines and removes 106, in 16 changed and 7 new files. The brief asked for about 200. The seven new variable files hold 162 of the added lines. The new test is 222 lines, and an existing test gained five.",
    "Outside tests the patch adds 321 lines and removes 106, in 17 changed and 7 new files, plus a one-line changelog entry. The brief asked for about 200. The seven new variable files hold 162 of the added lines and `system.py` 33. The new test is 287 lines, and an existing test gained five.")
sub("## Equality\n", """## Review findings

**1. The test missed the parent's student earnings (P2). Real, fixed.** Undoing the cached read in `_ssi_parental_deemed_income.py` or in the Medicaid parent file raised `ssi_student_earnings` from 12 calls to 24, under the limit of 36. A household with a working student mother and a blind child raises it to 102, so `test_formulas_share_the_relationship_rows` now has one. The Medicaid file has a third such line, used only in Virginia, that no household in the test reached. `test_virginia_shares_a_student_parents_earnings` covers it (60 calls when undone). All three are in the break table.

**2. Old parent rows after a change of ids (P2). Real, wider than reported, fixed.** 899 variables, not only `eitc` and `ctc`, leave the parents' rows stored on the main simulation when calculated first. Adjusted gross income is one. Of those, 16 also leave the spouse's row, two leave `is_ssi_married` and one leaves `is_ssi_married_and_co_resident`. I tried 46 of these first calculations. Changing the parent ids afterwards gave a result unlike a fresh simulation's every time, and so did changing the person ids. On the unedited code that happened after 4 and 2 of 42. So the fix covers all seven lookups and every input, not only the parent ids (step 5 above).

With the fix, 50 first calculations and eight kinds of later change (parent ids set or deleted, person ids, dependents, wages, SSI wages, students, ages) give the same six outputs on both checkouts in all 400 cases. Three tests cover it: SSI after adjusted gross income with the ids set or deleted, the lookups themselves on the main simulation, and a supplied value that must survive.

**3. The note on changed inputs was too broad (P3). Real, rewritten.** See the first point under "What I could not check".

## Equality
""")
sub("over 48 simulations.\n", "over 48 simulations. This was run again on the final code, with the same result.\n")
sub("### Counts\n", TIMING + "\n\n### Counts\n")
sub("| New `tests/core/test_ssi_deeming_calculation_counts.py` | 10 passed |\n| The same on policyengine-core 3.49.38 | 10 passed |\n",
    f"""| **On the final code** | |
| New `tests/core/test_ssi_deeming_calculation_counts.py` | 14 passed |
| The same on policyengine-core 3.49.38, with `test_ssi_annual_income_inputs.py` | 14 and 29 passed |
| Python: 80 files that set or delete inputs, or cover SSI, parents, spouses and branches | {passed[0]:,} passed |
| Python: six slow long-term-care files | {passed[1]:,} passed |
| {YAML} |
| **Before the drop in `system.py` was added** | |
| The new test, ten tests then, on 3.49.37 and 3.49.38 | 10 passed each |
""")
sub("| `ruff format --check`, `ruff check` | clean |\n", "| `ruff format --check`, `ruff check` (final code) | clean |\n")
sub("**One test could not run.**", """**Not rerun on the final code:** the YAML folders for Medicaid, New Hampshire, Oklahoma and California. A YAML test sets its inputs before it calculates, so the drop finds nothing to do. Files that use `Microsimulation` were left out, because this build may not use it.

**One test could not run.**""")
sub("    RUNS=\"$(cat", "    scripts/ws_py.zsh <ws> script <ws>/out/scripts/repair_run.py and repair_rest.py   (the final code's checks)\n    RUNS=\"$(cat")
sub("All 13 breaks were caught, each by the new test file. Each one ran in its own process with the rule replaced in memory, so no file needed restoring. The unbroken code passes the same ten tests.",
    "All 21 breaks were caught on the final code, each by the new test file. Each one ran in its own process with the rule replaced in memory, so no file needed restoring. The unbroken code passes the same 14 tests.")
sub("| Spouse's student earnings recalculated | 114 calls | 60 |\n", """| Spouse's student earnings recalculated | 114 calls | 60 |
| Parent's student earnings recalculated, SSI | 102 calls | 36 |
| Parent's student earnings recalculated, Medicaid | 102 calls | 36 |
| Parent's student earnings recalculated, Medicaid in Virginia | 60 calls | 36 |
| Main simulation keeps the lookups after any change | old rows, wrong SSI | equal |
| Only a deleted input keeps the lookups | wrong SSI | equal |
| Only the parent rows are dropped | the old spouse row | equal |
| Core's second cache keeps the lookups | old rows, wrong SSI | equal |
| Supplied lookups are dropped too | 0 for a supplied 123 | equal |
""")
sub("- **A change of inputs after a calculation.** Core drops dependent values when an input changes on a branch, and a test covers that. On the main simulation it doesn't, so rows already cached stay as they were. That was already so for every cached variable, but these lookups used to be recomputed each time.\n",
    """- **A change of inputs after a calculation.** On the main simulation Core keeps other calculated values when an input changes, as it did before this change. In 46 of the 400 cases above, both checkouts differ from a fresh simulation for that reason: 36 change wages after a tax calculation, and 10 change ids. In most orders this doesn't arise, because once a `medicaid_ltss` value has been calculated (as SSI, Medicaid, SNAP and net income all do), an existing hook drops everything calculated when an input is set. The shared lookups are now dropped in every order. Not covered: code that calls `Holder.set_input` on a holder directly, past the simulation.
""")
open(O + "findings.md", "w").write(s)

b = open(O + "before-repair/body.md").read()
old = "- Spouse, parent, marriage and student-earnings lookups are now variables, so they are calculated once.\n"
assert b.count(old) == 1
b = b.replace(old, "- Spouse, parent, marriage and student-earnings lookups are now variables, so they are calculated once. Setting or deleting an input makes the main simulation work them out again.\n")
for old, new in [("A new test counts calculations and fails if the growth returns. An existing test with a hand-made variable list gained five names.",
                  "New tests fail if the growth returns or a lookup goes stale. An existing test's hand-made variable list gained five names."),
                 ("Colorado with a Missouri non-parent caretaker also stays slow.", "Colorado with a Missouri caretaker also stays slow.")]:
    assert b.count(old) == 1, old
    b = b.replace(old, new)
open(O + "body.md", "w").write(b)
print("body words", len(b.split()), "| findings words", len(s.split()))
