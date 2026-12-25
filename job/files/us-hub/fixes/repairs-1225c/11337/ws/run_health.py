import os, sys
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
os.chdir(root)
import pytest
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--rootdir=" + root, "policyengine_us/tests/code_health/test_source_conflicts.py"]))
