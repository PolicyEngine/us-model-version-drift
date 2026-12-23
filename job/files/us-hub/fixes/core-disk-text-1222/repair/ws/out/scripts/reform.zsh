#!/bin/zsh -f
# The reform and parameter tests with the change, then the new tests under six deliberate breaks.
W=/w/us-hub/fixes/core-disk-text-1222/repair/ws
[[ -e /w/fleet-ops/WRITE_STOP ]] && { print WRITE_STOP; exit 1; }
source /w/us-hub/scripts/one_run.zsh; one_run || { print "no test lock"; exit 1; }
R=$W/repo; O=$W/out; S=$O/scripts; PY=/w/core-venv/bin/python
T=$W/tmp/run-$$; mkdir -p $T/{tmp,breaks}; trap 'rm -rf -- $T' EXIT
export TMPDIR=$T/tmp PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 HYPOTHESIS_STORAGE_DIRECTORY=$T/hypothesis XDG_CACHE_HOME=$T/cache MPLCONFIGDIR=$T/mpl
sum() { /usr/bin/grep -aE "^(FAILED|ERROR)|passed|failed|error" $1 | cut -c1-230; }
cd $R; export PYTHONPATH=$R
$PY -m pytest -q -p no:cacheprovider --tb=short tests/core/parameters tests/core/test_reform*.py tests/core/test_apply_reform*.py tests/core/test_clone_reform*.py tests/core/test_step_timings.py tests/core/test_tracing_parameter_isolation.py tests/core/test_read_only_simulation.py > $O/reform-tests.log 2>&1
print "== with the change, rc $?"; sum $O/reform-tests.log
for b in copy-as-before no-parent-step every-kind-replaced top-node-only no-brackets original-emptied; do
  rm -rf -- $T/breaks; mkdir $T/breaks; cp -R $R/policyengine_core $R/tests $R/pyproject.toml $T/breaks/
  [[ -e $R/pytest.ini ]] && cp $R/pytest.ini $T/breaks/
  cd $T/breaks; export PYTHONPATH=$T/breaks
  python3 -I $S/breaks_reform.py $b || continue
  $PY -m pytest -q -p no:cacheprovider --tb=line tests/core/test_reform_parameter_isolation.py > $O/reform-break-$b.log 2>&1
  print "== break $b, rc $?"; sum $O/reform-break-$b.log
done
