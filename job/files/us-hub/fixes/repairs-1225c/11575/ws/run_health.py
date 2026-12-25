import os, sys
import pytest
repo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "repo")
names = ["test_reference_urls", "test_parameter_yaml_keys", "test_known_dead_reference_urls", "test_no_concatenated_reference_urls", "test_parameter_folder_labels", "test_source_conflicts"]
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--rootdir=" + repo] + [os.path.join(repo, "policyengine_us/tests/code_health", n + ".py") for n in names]))
