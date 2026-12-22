#!/bin/bash
B=$GITHUB_WORKSPACE; mkdir -p $B/out/t1 $B/out/m; cd $B/src
export PYTHONDONTWRITEBYTECODE=1
uv venv -q --python 3.13 $B/venv; uv pip install -q --python $B/venv/bin/python pytest "hypothesis<6.177" numpy pyyaml "microdf-python==1.3.10"
PY=$B/venv/bin/python
echo "== BASE"; TMPDIR=$B/out/t1 $PY -m pytest -q -p no:cacheprovider tests/test_bundle.py --basetemp=$B/out/t1/b | tail -3
echo "== ALL TESTS"; uv pip install -q --python $PY pandas==3.0.2 tables==3.11.1 h5py==3.16.0 spm-calculator==1.0.0; PYTHONWARNINGS= TMPDIR=$B/out/t1 $PY -m pytest -q -p no:cacheprovider tests --basetemp=$B/out/t1/c | tail -15
echo "== REAL WEIGHTED SERIES"; $PY $B/job/real.py $B/src
echo "== MUTANTS"; $PY $B/job/mutate.py $B/src $B/out/m > $B/out/mut.txt 2>&1; tail -5 $B/out/mut.txt
echo DONE
