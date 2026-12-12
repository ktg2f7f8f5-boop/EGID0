__version__ = "0.1.0"

# The DocType module is kept at the app package root for compatibility with
# the existing EGID Core layout. Frappe resolves the module listed in
# modules.txt as egid_core.egid_core; expose this package under that import
# path so module discovery and DocType synchronization use the existing
# egid_core/doctype directory.
import sys

sys.modules.setdefault(f"{__name__}.egid_core", sys.modules[__name__])
