import sys

if sys.argv[1] == "pytest":
    import pytest

    sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", *sys.argv[2:]]))
from policyengine_core.tools.test_runner import run_tests
from policyengine_us import CountryTaxBenefitSystem

sys.exit(run_tests(CountryTaxBenefitSystem(), sys.argv[2:], {"verbose": False}))
