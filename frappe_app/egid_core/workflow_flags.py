"""Composable restoration of request-local Frappe workflow flags."""
from contextlib import contextmanager

import frappe


@contextmanager
def preserve_workflow_flags(*flag_names, values=None):
    """Temporarily set workflow flags and restore their exact prior state.

    Positional names default to True. The values mapping may override the
    temporary value for individual flags, including explicit False/None.
    Nested saves, exceptions, and previously absent attributes are preserved.
    """
    values = values or {}
    unknown = set(values) - set(flag_names)
    if unknown:
        raise ValueError(
            "Temporary values supplied for flags not included in flag_names: "
            + ", ".join(sorted(unknown))
        )

    flags = frappe.flags
    previous = {
        name: (name in flags, flags.get(name))
        for name in flag_names
    }
    try:
        for name in flag_names:
            flags[name] = values[name] if name in values else True
        yield
    finally:
        for name, (was_present, value) in previous.items():
            if was_present:
                flags[name] = value
            else:
                flags.pop(name, None)
