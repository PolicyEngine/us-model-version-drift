#!/bin/zsh -f
# The built US and UK systems with Core's main branch and with the change, and three UK reforms. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/systems.txt; : > $O
UKPY=/w/uk-venv/bin/python; USPY=/w/venv/bin/python
UK=/w/uk; US=/w/us-hub/fixes/ctc-related-1221/ws/repo
cd $W/repo
mkdir -p $W/tmp/main
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
# The public UK model at the commit the other checks used.
git init -q $UK && git -C $UK fetch -q --depth 1 https://github.com/PolicyEngine/policyengine-uk 5cb6a7cf72f312c205b93d71c0e1138edd1fa615 && git -C $UK checkout -q FETCH_HEAD
uv venv -q --python 3.13 ${UKPY:h:h} && uv export -q --frozen --extra dev --no-emit-project --project $UK > $W/tmp/uk.txt && uv pip install -q --python $UKPY -r $W/tmp/uk.txt && uv pip install -q --python $UKPY --no-deps -e $UK || { print "no UK model" >> $O; exit 1; }
cd $W/tmp
PY=/w/core-venv/bin/python
print "== every scale in the US and UK files, at every date they name, and 20,000 random files, against main" >> $O
PYTHONPATH=$W/tmp/main:$D $PY $D/rp_values.py $W/tmp/main.lines >> $O 2>&1; print "rc $?" >> $O
PYTHONPATH=$W/repo:$D $PY $D/rp_values.py $W/tmp/change.lines >> $O 2>&1; print "rc $?" >> $O
$PY $D/rp_compare.py $W/tmp/main.lines $W/tmp/change.lines >> $O 2>&1; print "rc $?" >> $O
print "== every scale in the built systems, against main" >> $O
for i in 1; do
  for c in uk us; do
    py=$UKPY; tree=$UK; [[ $c == us ]] && { py=$USPY; tree=$US; }
    PYTHONPATH=$W/tmp/main:$tree $py -B $D/rp_systems.py $c $W/tmp/$c.main.lines >> $O 2>&1; print "rc $?" >> $O
    PYTHONPATH=$W/repo:$tree $py -B $D/rp_systems.py $c $W/tmp/$c.change.lines >> $O 2>&1; print "rc $?" >> $O
  done
done
for c in uk us; do $UKPY $D/rp_compare.py $W/tmp/$c.main.lines $W/tmp/$c.change.lines >> $O 2>&1; print "rc $?" >> $O; done
print "== closed bands in the built UK system" >> $O
PYTHONPATH=$W/repo:$UK $UKPY -B $D/rp_closed.py system >> $O 2>&1; print "rc $?" >> $O
print "== three UK reforms" >> $O
PYTHONPATH=$W/repo:$UK $UKPY -B /w/uk-hub/jobs/core-766-repro/repro.py >> $O 2>&1; print "rc $?" >> $O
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
