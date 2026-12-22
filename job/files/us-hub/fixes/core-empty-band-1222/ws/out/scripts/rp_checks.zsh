#!/bin/zsh -f
# Core's tests, quality checks and one-part-at-a-time removals. For a throwaway Linux checkout only.
[[ $(uname) == Linux ]] || exit 1
W=/w/us-hub/fixes/core-empty-band-1222/ws; D=$W/out/scripts; O=$W/out/repair/checks.txt; : > $O
PY=/w/core-venv/bin/python
cd $W/repo
export PATH=${PY:h}:$PATH  # Some tests run the policyengine-core command.
mkdir -p $W/tmp/main
git archive $(git rev-parse --verify 7e3e5531a0b56b2a71e142f09d9a794aec20fc19) | tar -x -C $W/tmp/main
git add -A
print "== new tests" >> $O
$PY -m pytest -q -p no:cacheprovider --no-header --tb=short tests/core/parameters tests/core/tax_scales >> $O 2>&1; print "rc $?" >> $O
print "== parts taken out" >> $O
PYTHONPATH=$W/repo $PY $D/rp_mutants.py $W/repo $W/tmp/copy $W/tmp/main >> $O 2>&1; print "rc $?" >> $O
print "== quality checks" >> $O
git update-ref refs/remotes/origin/master 7e3e5531a0b56b2a71e142f09d9a794aec20fc19
here=(env -u PYTHONPATH -u VIRTUAL_ENV -u GITHUB_ACTIONS GITHUB_REPOSITORY=PolicyEngine/policyengine-core)
$here make quality-check > $W/tmp/quality.txt 2>&1; rc=$?; grep -vE "Download|Build|Built" $W/tmp/quality.txt | tail -c 6000 >> $O; print "rc $rc" >> $O
print "-- the guards, with baselines compared with main" >> $O
$here GITHUB_BASE_REF=master uv run --frozen --all-extras python -S scripts/run_quality_guards.py >> $O 2>&1; print "rc $?" >> $O
python3 .github/check_changelog.py >> $O 2>&1; print "changelog check rc $?" >> $O
print "== all tests" >> $O
$PY -m pytest -q -p no:cacheprovider --no-header --tb=short tests --maxfail=20 > $W/tmp/all.txt 2>&1; rc=$?; tail -c 4000 $W/tmp/all.txt >> $O; print "rc $rc" >> $O
print "== country template tests" >> $O
${PY:h}/policyengine-core test policyengine_core/country_template/tests -c policyengine_core.country_template 2>&1 | tail -5 >> $O
print done >> $O
