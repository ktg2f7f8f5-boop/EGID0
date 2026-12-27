from egid_core.egid_governance.doctype.egid_governance_log.egid_governance_log import EGIDGovernanceLog


class EGIDLogSeal(EGIDGovernanceLog):
    """Written by the daily job and never changed, like the log it protects."""
