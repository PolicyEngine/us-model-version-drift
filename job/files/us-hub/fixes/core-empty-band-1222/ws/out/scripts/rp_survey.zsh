#!/bin/zsh -f
# What the US and UK parameter files hold, how their code uses tax scales, and where the load time goes.
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/survey.txt; : > $O
PY=/w/core-venv/bin/python
US=/w/us-hub/fixes/ctc-related-1221/ws/repo; UK=/w/uk
cd $W/repo
mkdir -p $W/tmp/main $W/tmp/head
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
git archive $(git rev-parse --verify 68c392cfb84463f5e21f1a3aebccdfdd20078fe0) | tar -x -C $W/tmp/head
print "== uses in the US and UK code" >> $O
for T in $US/policyengine_us $UK/policyengine_uk; do
  grep -rnE "\.inverse\(|to_average|to_marginal|combine_tax_scales|combine_bracket|add_tax_scale|multiply_rates|multiply_thresholds|scale_tax_scales|\.to_dict\(|bracket_indices|rate_from_|ParameterScale|\.brackets|backdate|add_bracket|TaxScale" --include='*.py' $T | cut -c1-220 | head -80 >> $O 2>&1
done
export PYTHONPATH=$W/repo:$D
$PY $D/rp_survey.py >> $O 2>&1
print "== load time, one process each, interleaved" >> $O
for i in 1 2 3 4 5; do for v in main head; do PYTHONPATH=$W/tmp/$v:$D $PY $D/rp_time.py $v us >> $O 2>&1; done; done
for v in main head main head; do PYTHONPATH=$W/tmp/$v:$D $PY $D/rp_time.py $v us nogc >> $O 2>&1; done
print done >> $O
