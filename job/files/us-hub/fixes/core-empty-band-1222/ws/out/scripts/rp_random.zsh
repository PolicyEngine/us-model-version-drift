#!/bin/zsh -f
# The US and UK files and 20,000 random files, with Core's main branch and with the change. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/random.txt; : > $O
UKPY=/w/uk-venv/bin/python; USPY=/w/venv/bin/python
UK=/w/uk; US=/w/us-hub/fixes/ctc-related-1221/ws/repo
cd $W/repo
mkdir -p $W/tmp/main
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
git init -q $UK && git -C $UK fetch -q --depth 1 https://github.com/PolicyEngine/policyengine-uk 5cb6a7cf72f312c205b93d71c0e1138edd1fa615 && git -C $UK checkout -q FETCH_HEAD
cd $W/tmp
PY=/w/core-venv/bin/python
print "== every scale in the US and UK files, at every date they name, and 20,000 random files, against main" >> $O
PYTHONPATH=$W/tmp/main:$D $PY $D/rp_values.py $W/tmp/main.lines >> $O 2>&1; print "rc $?" >> $O
PYTHONPATH=$W/repo:$D $PY $D/rp_values.py $W/tmp/change.lines >> $O 2>&1; print "rc $?" >> $O
$PY $D/rp_compare.py $W/tmp/main.lines $W/tmp/change.lines >> $O 2>&1; print "rc $?" >> $O
print done >> $O
