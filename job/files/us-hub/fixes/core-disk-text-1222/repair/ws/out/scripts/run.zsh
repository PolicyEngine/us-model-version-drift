#!/bin/zsh -f
# One local run: the storage tests, the new tests without the fix, four deliberate breaks, older files, Pyright.
W=/w/us-hub/fixes/core-disk-text-1222/repair/ws
[[ -e /w/fleet-ops/WRITE_STOP ]] && { print WRITE_STOP; exit 1; }
source /w/us-hub/scripts/one_run.zsh; one_run || { print "no test lock"; exit 1; }
R=$W/repo; O=$W/out; S=$O/scripts; PY=/w/core-venv/bin/python
T=$W/tmp/run-$$; mkdir -p $T/{tmp,old,base,breaks,compat}; trap 'rm -rf -- $T' EXIT
export TMPDIR=$T/tmp PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 HYPOTHESIS_STORAGE_DIRECTORY=$T/hypothesis XDG_CACHE_HOME=$T/cache MPLCONFIGDIR=$T/mpl
capped() { nice -n 10 /usr/bin/python3 -I /w/uk-hub/tools/run_capped.py --rss-gb $1 --timeout $2 -- ${@:3}; }
say() { print -r -- "== $(date -u +%FT%TZ) $*"; }
sum() { /usr/bin/grep -aE "^(FAILED|ERROR)|passed|failed|error|run_capped" $1 | cut -c1-230; }
say "start, load $(sysctl -n vm.loadavg), commit $(git -C $R rev-parse --short HEAD)"

cd $R; export PYTHONPATH=$R
capped 6 1500 $PY -m pytest -q -p no:cacheprovider --tb=short tests/core/test_dump_restore.py tests/core/test_dump_restore_property.py tests/core/test_disk_*.py tests/core/test_on_disk_storage_clones.py tests/core/test_data_storage_dir*.py tests/core/test_storage_*.py tests/core/test_holder*.py tests/core/test_apply_reform_*.py tests/core/test_read_only_simulation.py tests/core/test_branch_shared_arrays.py tests/core/enums > $O/tests.log 2>&1
say "storage tests rc $?"; sum $O/tests.log

parts=(policyengine_core tests pytest.ini pyproject.toml)
git archive 4f652846 $parts | tar -x -C $T/old; git archive 7e3e5531 $parts | tar -x -C $T/base
cp $R/tests/core/test_dump_restore.py $T/old/tests/core/
cd $T/old; export PYTHONPATH=$T/old
$PY -c "import policyengine_core; print(policyengine_core.__file__)"
capped 4 60 $PY -m pytest -q -p no:cacheprovider --tb=line tests/core/test_dump_restore.py > $O/old.log 2>&1
say "new tests on 4f652846 rc $?"; sum $O/old.log

for b in decode-ignores-content put-records-text-as-enum numpy-text-item enum-never-attached; do
  rm -rf -- $T/breaks; mkdir $T/breaks; git -C $R archive HEAD $parts | tar -x -C $T/breaks
  cd $T/breaks; export PYTHONPATH=$T/breaks
  /usr/bin/python3 -I $S/mutate.py policyengine_core/data_storage/on_disk_storage.py $b || continue
  capped 4 60 $PY -m pytest -q -p no:cacheprovider --tb=line tests/core/test_dump_restore.py tests/core/test_disk_storage_ownership.py::test_a_plain_array_stored_over_an_enum_reads_back_plain tests/core/test_holders.py::test_cache_enum_on_disk > $O/break-$b.log 2>&1
  say "break $b rc $?"; sum $O/break-$b.log
done

cd $T/compat
export PYTHONPATH=$T/base; capped 4 300 $PY $S/compat.py base $T/compat > $O/compat.log 2>&1; print "rc $?" >> $O/compat.log
export PYTHONPATH=$R; capped 4 300 $PY $S/compat.py fixed $T/compat base >> $O/compat.log 2>&1; print "rc $?" >> $O/compat.log
say "older files"; tail -25 $O/compat.log

changed=(policyengine_core/data_storage/on_disk_storage.py policyengine_core/tools/simulation_dumper.py tests/core/test_dump_restore.py)
export PYRIGHT_PYTHON_FORCE_VERSION=1.1.414 PYRIGHT_PYTHON_IGNORE_WARNINGS=1 PYRIGHT_PYTHON_CACHE_DIR=$T/pyright npm_config_cache=$T/npm UV_CACHE_DIR=$HOME/.cache/uv
unset PYTHONPATH; cd $R
capped 6 900 uvx pyright@1.1.414 --pythonpath $PY --outputjson $changed > $O/pyright.json 2> $O/pyright.err; say "pyright rc $?"
$PY $S/pyright_diff.py $O/pyright.json $R $R/rules/baselines/pyright-policyengine-core.txt
say end; git -C $R status --short
