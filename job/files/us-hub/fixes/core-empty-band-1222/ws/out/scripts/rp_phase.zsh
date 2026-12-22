#!/bin/zsh -f
# US load times with different numbers of spare objects, and US system builds, against Core's main branch, interleaved. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/phase.txt; : > $O
PY=/w/core-venv/bin/python; USPY=/w/venv/bin/python
US=/w/us-hub/fixes/ctc-related-1221/ws/repo
cd $W/repo
mkdir -p $W/tmp/main
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
cd $W/tmp
at() { [[ $1 == main ]] && print $W/tmp/main || print $W/repo; }
i=0
for n in 0 3000 6000 9000 12000 15000 18000 21000 24000 27000 30000 33000 36000 39000 42000 45000 48000 51000 54000 57000; do
  (( i++ % 2 )) && order=(change main) || order=(main change)
  for v in $order; do PYTHONPATH=$(at $v) $PY $D/rp_phase.py $v $n >> $O 2>&1; done
done
for i in 1 2 3 4 5 6 7 8; do
  (( i % 2 )) && order=(change main) || order=(main change)
  for v in $order; do PYTHONPATH=$(at $v):$US $USPY -B $D/rp_phase.py $v system >> $O 2>&1; done
done
$PY $D/rp_phase_table.py $O > $W/tmp/table.txt 2>&1; cat $W/tmp/table.txt >> $O
print done >> $O
