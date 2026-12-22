#!/bin/zsh -f
# review of policyengine-core#864: Core tests, probes, load timings; one process at a time
source /w/us-hub/scripts/one_run.zsh
W=/w/us-hub/fixes/core-empty-band-1222/ws; one_run || exit 1
S=/w/fleet-ops/queue/STATE.md; PY=/w/core-venv/bin/python; D=$W/out/scripts; O=$W/out/rv_core.txt; : > $O
export PYTHONPATH=$W/repo:$D PYTHONDONTWRITEBYTECODE=1 TMPDIR=$W/tmp OMP_NUM_THREADS=1
print -r -- "- $(date -u +%FT%TZ) START (test run) core-864-review: tests, probes and load timings on policyengine-core#864, one process, 6 GB cap, nothing kept." >> $S
cd $W/repo
run() { nice -n 10 /usr/bin/python3 -I /w/uk-hub/tools/run_capped.py --rss-gb 6 --timeout ${T:-1500} -- $PY "$@" >> $O 2>&1; print "rc $? : ${@[1,3]}" >> $O; }
run -m pytest -q -p no:cacheprovider tests/core/parameters
run $D/rv_pickle_old.py $W/tmp/old.pkl
run $D/rv_probe.py $W/tmp/old.pkl
for i in 1 2 3; do for w in before after; do run $D/rv_load_time.py $w country_template; done; done
for i in 1 2 3; do for w in before after; do run $D/rv_load_time.py $w us; done; done
run $D/rv_us_tree.py
rm -f $W/tmp/old.pkl
export PYTHONPATH=$W/repo:/w/uk HF_HUB_OFFLINE=1; PY=/w/uk-venv/bin/python; cd /w/home
run -B $D/rv_uk.py
run -B /w/uk-hub/jobs/core-766-repro/repro.py
print -r -- "- $(date -u +%FT%TZ) END (test run) core-864-review: done." >> $S
print done
