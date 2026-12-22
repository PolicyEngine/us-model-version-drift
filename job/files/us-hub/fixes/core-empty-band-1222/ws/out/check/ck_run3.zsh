#!/bin/zsh -f
# Closed bands through country code that reads bands by position; repeated changes with uprating. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/check; O=$D/run3.txt; : > $O
PY=/w/core-venv/bin/python
cd $W/tmp || { mkdir -p $W/tmp; cd $W/tmp; }
print "== changed, uprated, copied, pickled" >> $O
PYTHONPATH=$W/repo $PY $D/ck_updates.py >> $O 2>&1; print "rc $?" >> $O
for c in uk us; do
  git init -q $W/tmp/$c && git -C $W/tmp/$c fetch -q --depth 1 https://github.com/PolicyEngine/policyengine-$c main && git -C $W/tmp/$c checkout -q FETCH_HEAD; print "$c main $(git -C $W/tmp/$c rev-parse HEAD)" >> $O
  V=$W/tmp/venv-$c; uv venv -q --python 3.13 $V && uv export -q --frozen --extra dev --no-emit-project --project $W/tmp/$c > $W/tmp/$c.req && uv pip install -q --python $V/bin/python -r $W/tmp/$c.req && uv pip install -q --python $V/bin/python --no-deps -e $W/tmp/$c || print "no $c environment" >> $O
  print "== $c helper functions" >> $O
  PYTHONPATH=$W/repo:$W/tmp/$c $V/bin/python -B $D/ck_helpers.py $c >> $O 2>&1; print "rc $?" >> $O
done
print "== US reforms" >> $O
PYTHONPATH=$W/repo:$W/tmp/us timeout 4500 $W/tmp/venv-us/bin/python -B $D/ck_reforms.py us 40 >> $O 2>&1; print "rc $?" >> $O
print "== UK reforms" >> $O
PYTHONPATH=$W/repo:$W/tmp/uk timeout 4500 $W/tmp/venv-uk/bin/python -B $D/ck_reforms.py uk 40 >> $O 2>&1; print "rc $?" >> $O
print done >> $O
