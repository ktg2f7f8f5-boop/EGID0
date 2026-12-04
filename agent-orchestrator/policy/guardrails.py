"""Fail-closed policy primitives for the EGID0 agent foundation.

This module is intentionally dependency-free. It is not a live orchestrator,
authentication service, or substitute for GitHub branch protection / server IAM.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re


ALLOWED_REPOSITORY = "ktg2f7f8f5-boop/EGID0"
ALLOWED_BRANCHES = frozenset({"audit/initial-baseline"})
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")


class PolicyViolation(ValueError):
    """Raised when a requested operation violates the EGID0 foundation policy."""


class Action(str, Enum):
    READ_REPOSITORY = "read_repository"
    READ_PUBLIC_RESEARCH = "read_public_research"
    RUN_ISOLATED_TEST = "run_isolated_test"
    CREATE_LOCAL_DRAFT = "create_local_draft"
    WRITE_GITHUB = "write_github"
    MERGE = "merge"
    DEPLOY = "deploy"
    ACCESS_PRODUCTION_DATABASE = "access_production_database"
    CHANGE_PERMISSIONS = "change_permissions"
    CONTACT_CUSTOMER = "contact_customer"


@dataclass(frozen=True)
class TaskScope:
    repository: str
    branch: str
    commit_sha: str
    synthetic_data_only: bool = True
    production_access: bool = False


@dataclass(frozen=True)
class Approval:
    owner_approved: bool
    task_id: str = ""
    commit_sha: str = ""
    diff_hash: str = ""
    action: str = ""


def validate_scope(scope: TaskScope) -> None:
    """Validate a pinned EGID0-only source scope."""
    if scope.repository != ALLOWED_REPOSITORY:
        raise PolicyViolation("Repository is outside the EGID0 allowlist.")
    if scope.branch not in ALLOWED_BRANCHES:
        raise PolicyViolation("Branch is not allowlisted; main and unknown branches are denied.")
    if not SHA_PATTERN.fullmatch(scope.commit_sha):
        raise PolicyViolation("A full immutable 40-character commit SHA is required.")
    if not scope.synthetic_data_only:
        raise PolicyViolation("Only synthetic/demo data is permitted in the foundation phase.")
    if scope.production_access:
        raise PolicyViolation("Production access is prohibited in the foundation phase.")


def authorize_action(
    action: Action,
    *,
    scope: TaskScope,
    approval: Approval | None = None,
) -> None:
    """Enforce foundation permissions. Approval alone never enables forbidden actions."""
    validate_scope(scope)

    allowed = {
        Action.READ_REPOSITORY,
        Action.READ_PUBLIC_RESEARCH,
        Action.RUN_ISOLATED_TEST,
        Action.CREATE_LOCAL_DRAFT,
    }
    if action in allowed:
        return

    # A future release must implement a separately reviewed policy version and
    # credential boundary. Do not turn this foundation guard into an approval bypass.
    if approval and approval.owner_approved:
        raise PolicyViolation(
            "This action is disabled in the foundation policy; use a separately approved release policy."
        )
    raise PolicyViolation(f"Action '{action.value}' is not permitted in the foundation phase.")


def require_verified_evidence(
    *,
    claim_type: str,
    status: str,
    evidence: list[dict],
) -> None:
    """A verified finding must be a fact and cite at least one evidence item."""
    if status == "verified":
        if claim_type != "verified_fact":
            raise PolicyViolation("A verified finding must be classified as verified_fact.")
        if not evidence:
            raise PolicyViolation("A verified finding requires at least one evidence item.")
        for item in evidence:
            if not item.get("reference") or not item.get("description"):
                raise PolicyViolation("Evidence items require a reference and description.")


def preserve_disagreement(findings: list[dict]) -> list[dict]:
    """Return all findings unchanged; never collapse dissent into a majority vote."""
    return list(findings)
