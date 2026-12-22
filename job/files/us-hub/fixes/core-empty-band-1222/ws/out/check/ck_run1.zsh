#!/bin/zsh -f
# A second look at scales with closed bands. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/check; O=$D/run1.txt; : > $O
PY=/w/core-venv/bin/python
cd $W/repo
mkdir -p $W/tmp/main $W/tmp/flat
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
cp -r policyengine_core tests pyproject.toml $W/tmp/flat/; $PY $D/ck_flat.py $W/tmp/flat >> $O 2>&1
cd $W/tmp
for c in us uk; do git init -q $W/tmp/$c && git -C $W/tmp/$c fetch -q --depth 1 https://github.com/PolicyEngine/policyengine-$c main && git -C $W/tmp/$c checkout -q FETCH_HEAD; print "$c main $(git -C $W/tmp/$c rev-parse HEAD)" >> $O; done
print "== methods" >> $O
for seed in 1 2; do PYTHONPATH=$W/repo $PY $D/ck_methods.py $seed >> $O 2>&1; print "rc $?" >> $O; done
print "== states" >> $O
PYTHONPATH=$W/repo $PY $D/ck_states.py >> $O 2>&1; print "rc $?" >> $O
print "== tests with the flat record" >> $O
(cd $W/tmp/flat && PYTHONPATH=$W/tmp/flat $PY -m pytest -q -p no:cacheprovider --no-header --tb=short tests/core/parameters tests/core/tax_scales) > $W/tmp/flat.txt 2>&1; tail -5 $W/tmp/flat.txt >> $O
(cd $W/repo && PYTHONPATH=$W/repo $PY -m pytest -q -p no:cacheprovider --no-header --tb=short tests/core/parameters tests/core/tax_scales) > $W/tmp/new.txt 2>&1; tail -3 $W/tmp/new.txt >> $O
print "== load times" >> $O
at() { [[ $1 == change ]] && print $W/repo || print $W/tmp/$1; }
for i in 1 2 3 4 5 6 7 8 9; do
  case $((i % 3)) in 0) order=(main change flat);; 1) order=(change flat main);; 2) order=(flat main change);; esac
  for v in $order; do PYTHONPATH=$(at $v) $PY $D/ck_time.py $v $W/tmp/us/policyengine_us/parameters >> $O 2>&1; done
done
$PY $D/ck_table.py $O > $W/tmp/table.txt 2>&1; cat $W/tmp/table.txt >> $O
print "== where the models use scales" >> $O
for c in us uk; do
  (cd $W/tmp/$c && grep -rnE '\.(thresholds|rates|amounts|brackets)\b|bracket_indices|threshold_from_tax_base|rate_from_|\.marginal_rates\(|\.inverse\(|to_average|to_marginal|combine_bracket|combine_tax_scales|add_tax_scale|add_bracket|multiply_rates|multiply_thresholds|ParameterScale|TaxScale|np\.interp|searchsorted|digitize|deepcopy|_get_at_instant' --include=*.py policyengine_$c | grep -v '/tests/') > $D/use_$c.txt
  wc -l $D/use_$c.txt >> $O
done
print "== built systems of the newest US and UK models, against main" >> $O
for c in uk us; do
  V=$W/tmp/venv-$c; uv venv -q --python 3.13 $V && uv export -q --frozen --extra dev --no-emit-project --project $W/tmp/$c > $W/tmp/$c.req && uv pip install -q --python $V/bin/python -r $W/tmp/$c.req && uv pip install -q --python $V/bin/python --no-deps -e $W/tmp/$c || print "no $c environment" >> $O
  $V/bin/python -c "import importlib.metadata as m; print('$c installed Core', m.version('policyengine-core'))" >> $O 2>&1
  for v in main change; do PYTHONPATH=$(at $v):$W/tmp/$c:$D $V/bin/python -B $D/ck_systems.py $c $W/tmp/$c.$v.lines >> $O 2>&1; print "rc $?" >> $O; done
  $V/bin/python $D/rp_compare.py $W/tmp/$c.main.lines $W/tmp/$c.change.lines >> $O 2>&1
done
print done >> $O
