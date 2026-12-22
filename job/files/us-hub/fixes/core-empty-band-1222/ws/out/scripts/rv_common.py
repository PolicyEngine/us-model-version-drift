"""Load the pre-change scale class beside the changed one, or in place of it."""
import importlib.abc, importlib.util, sys
BASE = "/w/us-hub/fixes/core-empty-band-1222/ws/out/scripts/base_parameter_scale.py"
NAME = "policyengine_core.parameters.parameter_scale"
class UseBase(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path, target=None):
        if name == NAME:
            return importlib.util.spec_from_file_location(name, BASE)
def replace():
    sys.meta_path.insert(0, UseBase())
def beside():
    spec = importlib.util.spec_from_file_location("base_scale", BASE)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.ParameterScale
def as_base(Base, scale):
    b = object.__new__(Base); b.__dict__ = dict(scale.__dict__); return b
