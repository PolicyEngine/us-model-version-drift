"""Run one Python test file of the repository."""
import os
import sys

import pytest

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
os.chdir(root)
sys.exit(
    pytest.main(
        [
            "-q",
            "-p",
            "no:cacheprovider",
            "policyengine_us/tests/code_health/test_reference_urls.py",
        ]
    )
)
