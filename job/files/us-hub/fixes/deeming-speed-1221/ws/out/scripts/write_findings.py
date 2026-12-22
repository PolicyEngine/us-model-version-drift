"""Fill the report draft from the saved results. Tables come from tables.py, so no figure in them is typed by hand."""
import subprocess
O = "/w/us-hub/fixes/deeming-speed-1221/ws/out/"
perf, counts = subprocess.run(["/usr/bin/python3", "-I", O + "scripts/tables.py"], capture_output=True, text=True, check=True).stdout.replace("->", "→").strip().split("\n\n")
perf = perf.replace("| **Batch: all states, full size** | 12,666 | not run → 358.4 | not run → 352.3 | not run → 11,009 |", "| **Batch: all states, full size** | 12,666 | stopped → 358.4 | stopped → 352.3 | over 14,000 → 11,009 |")
s = open(O + "scripts/findings.draft.md").read()
fill = {
"SUMMARY": """**The change makes the slow case about three times faster. It is not a full fix.** The growth in the issue is real and I reproduced it with made-up households. In a batch of 500 random households from all states:

- Unedited code: 4,943,303 `_calculate` calls, 440 s and a peak of 7,245 MB. The same households without Colorado and Virginia take 166,323 calls and 19 s.
- With the change: 1,978,081 calls, 149 s and 4,011 MB. Without Colorado and Virginia, 117,905 calls and 11 s.
- So a batch that holds both states still takes 13 times as long as one that holds neither. It was 23 times.

In a batch that runs in state order (UT, VT, VA, WA, WV; 12,596 people) the gain is larger: 207 s to 22 s, and 5,819 MB to 2,528 MB. I don't know which kind the real batches are. On the old version the issue's slow batch made about 176,000 calls, and ten household types in one state make 26,000 to 34,000, so it probably holds many states, like the first kind.

No value changed in any comparison.""",
"COVA": "Ten household types in each of the two states take 38.3 s before the change and 28.9 s after, with 63 branches both times.",
"PERFNOTES": """- **The full-size batch of all states has no "before".** The unedited code went over the runner's 14 GB limit and was stopped about 12 minutes in. After the change it finishes in 358 s, but still peaks at 11,009 MB.
- "All states but CO" at full size was not timed on either checkout, because that stop ended the run.
- **One Utah facility resident undoes most of the gain** on UT + VA (27.5 s, against 5.8 s without one), because someone could then receive the supplement and its branch opens again.
- Benefit totals are equal in every pair.
- Only the first two batches ran twice on each checkout. Their repeats differ by 0.2 s at most.""",
"DEPTH": "The count of `_ssi_is_married` after the change is mostly reads of a cached variable; the marriage test itself runs 13 times on UT + VA and 40 times on CO + VA. These counts come from separate runs with counters on.\n\nThe Python stack is as deep as before: 824 frames for Texas, 1,737 for Virginia and 2,366 for CO + VA.",
"TRACED": "Peak memory by `tracemalloc`, which counts Python and numpy allocations only: 246.9 MB → 88.9 MB for UT + VA with ten types, and 146.6 MB → 69.4 MB for one blind child's household in each of the two states.",
"NOTREPRODUCED": """**What I couldn't reproduce.** I have no dataset, so I can't show which households are in the slow batch.

| | Issue, slow batch | All states, 2,560 people | All states but CO | All states but CO and VA |
|---|---:|---:|---:|---:|
| `_calculate` | 2,504,093 | 4,943,303 | 2,050,898 | 166,323 |
| `_ssi_established_spouse_indices` | 65,851 | 25,799 | 10,565 | 2,800 |
| `ssi_parental_child_allocation_total` | 8,112 | 2,928 | 1,176 | 180 |
| `value_nth_person` | 2,045,811 | 1,700,337 | 684,377 | 101,260 |

- The total is the same size as the issue's, but the 8,112 allocation calls are not reached by any case I made, so the real batch may hold a cause that mine don't.
- That neighbouring batches differ by whether they hold a Virginia child whose parents' income is deemed is an inference. Virginia's branch opens only for such a child, and that one state accounts for most of the growth here.""",
"LINES": "Outside tests the patch adds 288 lines and removes 106, in 16 changed and 7 new files. The brief asked for about 200. The seven new variable files hold 162 of the added lines. The new test is 222 lines, and an existing test gained five.",
"EQUALITY": """Compared exactly, byte for byte, between the two checkouts on one Linux runner: **0 differences and 0 errors** in 7,440 output arrays (774,420 values) and 360,037 stored arrays, over 48 simulations.

- **Households:** 492 random ones (seeds 12738 to 12747 and 20000 to 20029; 2026 and 2027, every state) and 184 made by hand, each run for both years. They vary relationships, parent ids, disability, age, immigration status, earnings, tax units and month.
- **No parent ids:** 30 households (seed 12744) and 6 single ones. **Marital units left out:** 45 households (seeds 12745 and 12746) and 15 single ones.
- **Outputs:** the five annual outputs and four deeming variables in the brief, plus the spouse, parent, student and supplement variables around them, by year and month. Each has true or nonzero values somewhere in the comparison, so none passed by being all zero.
- **Stored arrays:** everything the main simulation had cached at the end. Stored only before the change: 12 arrays of `medicaid_enrolled_for_ssi_state_supplement`. Stored only after: the seven new variables.

The timed batches above were compared only by their benefit total.""",
"TESTS": """All on GitHub Linux runners, Python 3.13, policyengine-core 3.49.37 unless stated. The logs are `out/gh-*.log`, and each names its run.

| What | Result |
|---|---|
| New `tests/core/test_ssi_deeming_calculation_counts.py` | 10 passed |
| The same on policyengine-core 3.49.38 | 10 passed |
| YAML: `gov/ssa/ssi` | 460 passed |
| YAML: `gov/hhs/medicaid` | 2,126 passed |
| YAML: `gov/states/nh` | 572 passed |
| YAML: `gov/states/ok` | 750 passed |
| YAML: `gov/states/ca/cdss/capi` | 89 passed |
| YAML: supplements of KS, UT, IN, OH, CO and MO | 577 passed |
| Python: the 44 files in `tests/core/` whose names have `ssi`, `deem`, `medicaid`, `parent` or `spouse` | 891 passed, 1 test not run |
| Python: 9 more files that check every variable, branches or Medicaid parent links | 70 passed |
| `ruff format --check`, `ruff check` | clean |

The sparse checkout leaves out the supplement tests of KS, UT, IN and OH, whose formulas changed. I copied those 40 files, with Colorado's and Missouri's, from the same commit into `out/state-tests`.

**One existing test had to change.** `test_ssi_annual_income_inputs.py` builds a small system from a hand-picked list of variables. The formulas now read five new ones, so 2 of its 29 tests failed with "variable not found". I added the five names to the list and changed no assertion. It now passes on both Core versions, and the unedited code passes with the original list. No other hand-picked list in the checkout's tests covers SSI. One in a test folder the sparse checkout leaves out would fail the same way.

**One test could not run.** `test_batch9_round10_regressions` in `test_medicaid_ltss_batch9_invariants.py` uses more than 14 GB even alone in a process, on the unedited code as well. The other nine tests in that file pass.

The first regression run held everything in one process and was stopped by the same limit after 106 minutes, with nothing failed. The Python files it had not reached then ran in a fresh process each.

Commands, from the hub's folder, where `<ws>` is this build folder:

    scripts/ws_py.zsh <ws> pytest policyengine_us/tests/core/test_ssi_deeming_calculation_counts.py   (COREV=3.49.38 for the newer one)
    scripts/ws_py.zsh <ws> script <ws>/out/scripts/regress.py
    ONLY_FILES="$(cat <ws>/out/scripts/regress_rest.txt)" SLICE=0/4 scripts/ws_py.zsh <ws> script <ws>/out/scripts/regress_rest.py   (0 to 3)
    STEPS=values|counts|breaks|traces|mixed scripts/ws_py.zsh <ws> script <ws>/out/scripts/steps.py
    RUNS="$(cat <ws>/out/scripts/perf_runs.txt)" scripts/ws_py.zsh <ws> script <ws>/out/scripts/perf.py   (PERF_NAME=perf-mixed and mixed_runs.txt for all states)""",
"BREAKS": """All 13 breaks were caught, each by the new test file. Each one ran in its own process with the rule replaced in memory, so no file needed restoring. The unbroken code passes the same ten tests.

| Break | What the test saw | Limit |
|---|---:|---:|
| Spouse rows found again by each caller | 272 calls | 3 |
| Marriage tested again by each caller | 62 calls | 6 |
| Parent rows found again by each caller | 248 calls | 12 |
| Sibling's student earnings recalculated | 102 calls | 36 |
| Spouse's student earnings recalculated | 114 calls | 60 |
| Supplement Medicaid read with no candidate | 42 branches | 13 |
| KS, UT, IN SAPN, IN RCAP or OH reads Medicaid directly (5 breaks) | the branch opens | none |
| Allocations resolved for everyone | 3 of 4 rows differ | equal |
| Allocations calculated with no recipient | a stored month | none |

The breaks ran with a 4 GB memory limit and a 300 s time limit, not the 60 s in the brief: three took 55 to 77 s, about 30 s of it loading the model.""",
"REMAINS": """**Which files.** `va_medicaid_parent_eligible.py` and `co_adult_financial_medicaid_enrolled.py` each settle a few people in one state by calculating Medicaid again, in a branch, for everyone in the simulation. The branches of `meets_medicaid_adult_group_child_coverage_requirement.py` and `tax_unit_itemizes.py` also recalculate for everyone, and most of these open inside one another.

**How much.** In the all-state batch without Colorado, after the change, the main simulation makes 116,287 calls. Eleven branch paths then make 58,000 to 61,500 each. They are the two itemization choices, child coverage and Virginia's parents, inside one another. Virginia's branch runs six times to settle one state's few parents, and 43% of all formula runs happen inside it. Going by the first letters of the variables' names, about four fifths of those are for other states' programs.

**Colorado with a Missouri caretaker** stays slow too (204 branches before and after). `mo_tanf_if_non_parent_caretaker_included.py` and `mo_tanf_if_non_parent_caretaker_excluded.py` open 24 monthly branches, and each opens Colorado's again.

**A fix I tried, which isn't enough.** Inside Colorado's branch, set Virginia's variable to false, and the other way round, since each is read only for its own state's people. In memory, with no file changed:

| | Calls | Branches | Time |
|---|---:|---:|---:|
| CO + VA, ten types | 450,810 → 249,216 | 63 → 37 | 24.7 → 14.3 s, wall |
| All states, 500 households | 1,978,081 → 1,934,413 | 57 → 45 | 148 → 143 s, CPU |

The nine outputs I compared were identical both times. It nearly halves the small case and does almost nothing for the all-state batch. I haven't found out why.

**What I'd try next, not tested.** Virginia's and Colorado's branches need Medicaid only for a few people in one state, but calculate it for everyone. Calculating it for those people's households alone would remove the cost instead of the nesting.""",
"UNCHECKED": """- **The real slow batch.** No dataset was used, so the gain on it isn't measured. Its time and memory should be checked before #12738 is closed.
- **Which kind of batch it is** (state order or mixed states). The gain is 9 times for one and 3 times for the other.
- **Whether KS and IN datasets fill the facility inputs.** If any dataset does, the supplement branch opens again for that batch.
- **A change of inputs after a calculation.** Core drops dependent values when an input changes on a branch, and a test covers that. On the main simulation it doesn't, so rows already cached stay as they were. That was already so for every cached variable, but these lookups used to be recomputed each time.
- **The full test suite.** Only the folders and files above ran, and `test_batch9_round10_regressions` did not.""",
}
for key, text in fill.items():
    s = s.replace(f"@@{key}@@", text)
s = s.replace("@@PERF@@", perf).replace("@@COUNTS@@", counts)
s = s.replace(s[s.index("Each figure comes from a fresh process"):s.index("| Situation | People | Wall time")],
"""Each figure comes from a fresh process that only loads the model, builds the households and calculates, with nothing counted or wrapped. Runs went one at a time on otherwise idle GitHub Linux runners. In each row both checkouts used the same runner, except the full-size five-state row, whose two runs used different ones. "Peak memory" is the process's highest resident memory, and "of which loading" is what it held before the calculation. Arrows run from the unedited code to the change.

""")
s = s.replace(s[s.index("The first two batches are 500 random"):s.index("- **The full-size batch of all states has no")],
"""Each batch is 500 random households (ages, marriages, tax units, parent ids, disability, earnings, immigration status), or 2,500 at full size, with no one in a facility. UT to WV stands in for a slow batch in state order, and SC to TX, which open no extra branch, for its neighbour. "All states" draws each household's state at random; the rows without CO or VA use the same draw with those households left out.

""")
s = s.replace("- **NH, NY and IL don't multiply on their own.**", "- **NH, NY and IL don't multiply on their own.**")
s = s.replace("- **One slow state isn't enough.** No single household type and no single state gives a large growth. It takes two or more branch-opening states in the same simulation, which would explain why one batch is slow and its neighbour isn't.",
"- **One slow state isn't enough.** No single household type or state takes more than about four times the calls of an ordinary one. It takes two or more branch-opening states in the same simulation, which would explain why one batch is slow and its neighbour isn't.")
open(O + "findings.md", "w").write(s)
import re
print("left:", re.findall(r"@@\w+@@", s), len(s.split()), "words")
