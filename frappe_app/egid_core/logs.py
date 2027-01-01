"""The security logs on the server's disk."""
import logging
import os

import frappe

MODE = 0o640  # the server's own account writes, its group reads, nobody else


def security_log(name):
    """Outside development Frappe keeps errors only and drops the rest without a word. These logs need every line."""
    logger = frappe.logger(name, max_size=5_000_000)
    logger.setLevel(logging.INFO)
    for handler in logger.handlers:
        path = getattr(handler, "baseFilename", None)
        if path and os.path.exists(path) and os.stat(path).st_mode & 0o777 != MODE:
            os.chmod(path, MODE)  # also after Frappe starts a new file
    return logger
