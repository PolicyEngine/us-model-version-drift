#!/bin/zsh -f
# Values against Core's main branch, closed bands, older pickles and made-up UK people. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/values.txt; : > $O
PY=/w/core-venv/bin/python; UKPY=/w/uk-venv/bin/python
UK=/w/uk
cd $W/repo
mkdir -p $W/tmp/main $W/tmp/head
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
cd $W/tmp
print "== every US and UK scale at every file date, and random files, against main" >> $O
PYTHONPATH=$W/tmp/main $PY $D/rp_values.py $W/tmp/main.lines >> $O 2>&1; print "rc $?" >> $O
PYTHONPATH=$W/repo $PY $D/rp_values.py $W/tmp/change.lines >> $O 2>&1; print "rc $?" >> $O
$PY $D/rp_compare.py $W/tmp/main.lines $W/tmp/change.lines >> $O 2>&1; print "rc $?" >> $O
print "== closed bands against hair-wide bands" >> $O
PYTHONPATH=$W/repo $PY $D/rp_closed.py >> $O 2>&1; print "rc $?" >> $O
print "== pickles written by older Cores" >> $O
PYTHONPATH=$W/tmp/main $PY $D/rp_old_pickle.py write $W/tmp/main-core >> $O 2>&1; print "rc $?" >> $O
PYTHONPATH=$W/repo $PY $D/rp_old_pickle.py read $W/tmp/main-core >> $O 2>&1; print "rc $?" >> $O
env -u PYTHONPATH $UKPY $D/rp_old_pickle.py write $W/tmp/released-core >> $O 2>&1; print "rc $?" >> $O
PYTHONPATH=$W/repo $PY $D/rp_old_pickle.py read $W/tmp/released-core >> $O 2>&1; print "rc $?" >> $O
print "== made-up UK people" >> $O
PYTHONPATH=$W/repo:$UK $UKPY -B $D/rv_uk.py >> $O 2>&1; print "rc $?" >> $O
print done >> $O
