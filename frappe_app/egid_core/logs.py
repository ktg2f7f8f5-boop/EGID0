"""The security logs on the server's disk."""
import logging

import frappe


def security_log(name):
    """Outside development Frappe keeps errors only and drops the rest without a word. These logs need every line."""
    logger = frappe.logger(name, max_size=5_000_000)
    logger.setLevel(logging.INFO)
    return logger
