#!/bin/zsh -f
W=/w/sc/core858-check/ws; R=$W/repo; O=$W/out; PY=/w/core-venv/bin/python
source /w/us-hub/scripts/one_run.zsh; one_run || exit 1
T=$W/tmp/run; mkdir -p $T
OLD=4f652846f7fe7205f24bf94a184f8135ea5efdaa
capped() { nice -n 10 /usr/bin/python3 -I /w/uk-hub/tools/run_capped.py --rss-gb 4 --timeout $1 -- ${@:2}; }
sum() { grep -aE "^(FAILED|ERROR)|passed|failed" $1 | cut -c1-200; }
export PYTHONDONTWRITEBYTECODE=1
cd $R; print "== head $(git rev-parse --short HEAD)"; git log --oneline -3
export PYTHONPATH=$R
capped 300 $PY -m pytest -q -p no:cacheprovider --tb=short tests/core/test_dump_restore.py > $O/head.log 2>&1; print "== new tests with the fix rc $?"; sum $O/head.log
capped 300 $PY $O/probe.py > $O/probe-fixed.log 2>&1; print "== probe fixed rc $?"
parts=(policyengine_core tests pytest.ini pyproject.toml)
mkdir $T/old; git archive $OLD $parts | tar -x -C $T/old
( cd $T/old; export PYTHONPATH=$T/old; capped 300 $PY $O/probe.py > $O/probe-old.log 2>&1; print "== probe old rc $?"
  cp $R/tests/core/test_dump_restore.py tests/core/; capped 300 $PY -m pytest -q -p no:cacheprovider --tb=short tests/core/test_dump_restore.py > $O/old.log 2>&1; print "== new tests on the old commit rc $?"; sum $O/old.log )
for b in both-checks-off codes-may-be-bool codes-may-be-float codes-may-be-fixed-text codes-may-be-encoded put-excludes-only-encoded str-of-numpy-text shape-lost text-comes-back-fixed-width; do
  rm -rf -- $T/b; mkdir $T/b; git -C $R archive HEAD $parts | tar -x -C $T/b
  ( cd $T/b; export PYTHONPATH=$T/b; /usr/bin/python3 -I $O/breaks.py policyengine_core/data_storage/on_disk_storage.py $b || exit
    capped 60 $PY -m pytest -q -p no:cacheprovider --tb=line tests/core/test_dump_restore.py > $O/break-$b.log 2>&1; print "== break $b rc $?"; sum $O/break-$b.log )
done
cd $R; unset PYTHONPATH
env -u GITHUB_ACTIONS -u GITHUB_BASE_REF make quality-check > $O/quality.log 2>&1; print "== make quality-check rc $?"; tail -30 $O/quality.log
git status --short
print "== end"
