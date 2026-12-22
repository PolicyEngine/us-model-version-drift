#!/bin/zsh -f
# Load, copy and read times against Core's main branch, one process at a time, interleaved. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/speed.txt; : > $O
PY=/w/core-venv/bin/python
cd $W/repo
mkdir -p $W/tmp/main
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
cd $W/tmp
one() { v=$1; shift; p=$W/repo; [[ $v == main ]] && p=$W/tmp/main; PYTHONPATH=$p $PY $D/rp_speed.py $v "$@" >> $O 2>&1; }
for i in 1 2 3 4 5 6 7 8; do
  if (( i % 2 )); then order=(main change); else order=(change main); fi
  for v in $order; do one $v us; done
  for v in $order; do one $v uk; done
  for v in $order; do one $v template; done
  for v in $order; do one $v us nogc; done
done
print "== medians" >> $O
$PY $D/rp_median.py $O > $W/tmp/median.txt 2>&1; cat $W/tmp/median.txt >> $O
print done >> $O
