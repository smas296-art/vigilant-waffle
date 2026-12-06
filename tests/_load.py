"""Load the node package the way ComfyUI's load_custom_node does: register the package in
sys.modules before running __init__.py, so relative imports inside it work."""
import importlib
import importlib.util
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = "h3pb_pkg"


def load_package(fresh=False):
    """Returns the package module. fresh=True drops cached copies first (for tests that fake ComfyUI modules)."""
    if fresh:
        for name in [n for n in sys.modules if n == PKG or n.startswith(PKG + ".")]:
            del sys.modules[name]
    if PKG in sys.modules:
        return sys.modules[PKG]
    spec = importlib.util.spec_from_file_location(PKG, os.path.join(ROOT, "__init__.py"),
                                                  submodule_search_locations=[ROOT])
    pkg = importlib.util.module_from_spec(spec)
    sys.modules[PKG] = pkg
    spec.loader.exec_module(pkg)
    return pkg


def load_core():
    """The module that holds the classic node and its helpers."""
    load_package()
    return importlib.import_module(PKG + ".h3_core")
