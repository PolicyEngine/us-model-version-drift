#!/bin/zsh -f
# Where the newest US and UK models read scales by position. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/check
cd $W/tmp
for c in us uk; do git init -q $c && git -C $c fetch -q --depth 1 https://github.com/PolicyEngine/policyengine-$c main && git -C $c checkout -q FETCH_HEAD
  (cd $c && grep -rnE '\.(thresholds|rates|amounts)\b|\.brackets\b|bracket_indices|threshold_from_tax_base|rate_from_|\.marginal_rates\(|\.inverse\(|to_average|to_marginal|combine_bracket|combine_tax_scales|add_tax_scale|add_bracket|multiply_rates|multiply_thresholds|ParameterScale|TaxScale|np\.interp|searchsorted|digitize|deepcopy|_get_at_instant' --include='*.py' policyengine_$c | grep -v '/tests/') > $D/first_$c.txt
done
for f in $(cd uk && grep -rlE 'ParameterScale|TaxScale|\.(thresholds|rates|amounts)\[' --include='*.py' policyengine_uk); do print "##### $f"; cat uk/$f; done > $D/uk_code.txt
for f in $(cd us && grep -rlE 'ParameterScale|TaxScale|\.thresholds\b|\.amounts\b|\.rates\[|\.brackets\[|\.brackets:|\.brackets\)' --include='*.py' policyengine_us | grep -v /tests/); do print "##### $f"; cat us/$f; done > $D/us_code.txt
wc $D/first_*.txt $D/u?_code.txt
