#!/bin/zsh -f
# review of policyengine-core#864, second part: order, infinite and positional cases, timings, one-line breaks; one process at a time
source /w/us-hub/scripts/one_run.zsh
W=/w/us-hub/fixes/core-empty-band-1222/ws; one_run || exit 1
S=/w/fleet-ops/queue/STATE.md; PY=/w/core-venv/bin/python; D=$W/out/scripts; O=$W/out/rv_core2.txt; : > $O
export PYTHONPATH=$W/repo:$D PYTHONDONTWRITEBYTECODE=1 TMPDIR=$W/tmp OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1
print -r -- "- $(date -u +%FT%TZ) START (test run) core-864-review-2: probes and load timings on policyengine-core#864, one process, 6 GB cap, nothing kept." >> $S
cd $W/repo
run() { nice -n 10 /usr/bin/python3 -I /w/uk-hub/tools/run_capped.py --rss-gb 6 --timeout 900 -- $PY "$@" >> $O 2>&1; print "rc $? : ${@[1,3]}" >> $O; }
run $D/rv_run2.py
for i in 1 2 3; do for w in after before; do run $D/rv_time2.py $w; run $D/rv_load_time.py $w us; done; done
run $D/rv_mutants.py
export PYTHONPATH=$W/repo:/w/uk; PY=/w/uk-venv/bin/python
run -B $D/rv_uk_keep.py
print -r -- "- $(date -u +%FT%TZ) END (test run) core-864-review-2: done." >> $S
print done
