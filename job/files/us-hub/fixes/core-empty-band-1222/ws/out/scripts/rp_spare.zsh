#!/bin/zsh -f
# What one more kept object does to the time of a US load, on Python 3.13 and 3.14. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/spare.txt; : > $O
PY=/w/core-venv/bin/python
cd $W/repo
mkdir -p $W/tmp/main
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
uv venv -q --python 3.14 $W/tmp/py314 && uv export -q --frozen --extra dev --no-emit-project > $W/tmp/core.txt && uv pip install -q --python $W/tmp/py314/bin/python -r $W/tmp/core.txt || print "no Python 3.14" >> $O
cd $W/tmp
at() { [[ $1 == main ]] && print $W/tmp/main || print $W/repo; }
for i in 1 2 3 4 5 6 7 8; do
  (( i % 2 )) && order=("main none" "main scale" "main bracket" "change none") || order=("change none" "main bracket" "main scale" "main none")
  for x in $order; do PYTHONPATH=$(at ${x%% *}) $PY $D/rp_spare.py ${=x} >> $O 2>&1; done
  (( i % 2 )) && order=(main change) || order=(change main)
  for v in $order; do PYTHONPATH=$(at $v) $W/tmp/py314/bin/python $D/rp_spare.py $v none >> $O 2>&1; done
done
$PY - $O > $W/tmp/table.txt 2>&1 <<'P'
import collections, statistics, sys
got = collections.defaultdict(list)
for line in open(sys.argv[1]):
    if line.startswith("SPARE"):
        _, py, version, spare, load, n, both, m, kept = line.split(); got[py, version, spare, kept].append((float(load), int(n), float(both), int(m)))
for key, rows in sorted(got.items()):
    print(*key, f"n={len(rows)} load median {statistics.median(r[0] for r in rows):.3f} ({min(r[0] for r in rows):.3f}-{max(r[0] for r in rows):.3f}) full collections {sorted({r[1] for r in rows})}; with uprating {statistics.median(r[2] for r in rows):.3f} ({min(r[2] for r in rows):.3f}-{max(r[2] for r in rows):.3f}) {sorted({r[3] for r in rows})}")
P
cat $W/tmp/table.txt >> $O
print done >> $O
