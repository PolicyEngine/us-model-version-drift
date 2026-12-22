"""Shared helpers: run policyengine-us YAML or pytest files in a fresh process."""
import pathlib, subprocess, sys

WS = pathlib.Path(__file__).resolve().parents[2]
REPO = WS / "repo"
PATHS = sys.path[:3]
TESTS = REPO / "policyengine_us/tests"


def fresh(code, *args):
    done = subprocess.run(
        [sys.executable, "-I", "-B", "-c", f"import sys; sys.path[:0]={PATHS!r}\n" + code, *map(str, args)],
        capture_output=True, text=True, cwd=WS,
    )
    return done.returncode, done.stdout + done.stderr


YAML = """
import policyengine_us
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem
sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[1:], {"verbose": False}))
"""
PYTEST = """
import pytest
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", *sys.argv[1:]]))
"""
